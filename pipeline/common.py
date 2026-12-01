"""Shared helpers for Baseline Abundance data ingestion pipelines.

Provides:
  - Repository path constants (ROOT, CONFIG_DIR, CACHE_DIR, PROCESSED_DIR)
  - Polite HTTP GET helpers with User-Agent, retry/backoff, and redacted URL errors
  - Local file cache helpers with optional TTL
  - Australian electorate name normalization (`norm_name`)
  - Crash-safe atomic file / JSON writes
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
PROCESSED_DIR = DATA_DIR / "processed"

USER_AGENT = "baseline-abundance/0.1 (open-source Australian civic transparency explorer)"


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def _redact_url(url: str) -> str:
    """Strip query parameters from a URL before logging or raising errors."""
    return url.split("?", 1)[0]


def norm_name(name: str) -> str:
    """Normalize Australian electorate names for reliable joining.

    Handles diacritics, apostrophes, hyphens, and trailing state suffixes such as
    'O'Connor', 'Eden-Monaro', 'McEwen', or 'Longman (QLD)'.
    """
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode("ascii")
    s = s.lower().strip()
    s = re.sub(r"\s*\([a-z]+\)\s*$", "", s)
    s = re.sub(r"[^a-z0-9]+", "", s)
    return s


def norm_entity(name: str) -> str:
    """Normalize organisation/donor/supplier names for exact factual matching."""
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode("ascii")
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def http_get_bytes(
    url: str,
    timeout: int = 30,
    retries: int = 3,
    headers: Optional[Dict[str, str]] = None,
    backoff: float = 1.0,
) -> bytes:
    """Perform an HTTP GET with retry, polite User-Agent, and exponential backoff."""
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)

    last_err: Optional[Exception] = None
    for attempt in range(max(1, retries)):
        try:
            req = urllib.request.Request(url, headers=req_headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            last_err = exc
            # Do not retry permanent 4xx errors other than 408 / 429
            if 400 <= exc.code < 500 and exc.code not in (408, 429):
                break
            if attempt < retries - 1:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                try:
                    sleep_s = float(retry_after) if retry_after else backoff * (2**attempt)
                except ValueError:
                    sleep_s = backoff * (2**attempt)
                time.sleep(min(sleep_s, 30.0))
        except Exception as exc:
            last_err = exc
            if attempt < retries - 1:
                time.sleep(backoff * (2**attempt))

    raise RuntimeError(f"Failed GET {_redact_url(url)}: {last_err}")


def http_get_text(
    url: str,
    timeout: int = 30,
    retries: int = 3,
    headers: Optional[Dict[str, str]] = None,
    encoding: str = "utf-8",
    backoff: float = 1.0,
) -> str:
    """Perform an HTTP GET and decode the response as text."""
    return http_get_bytes(url, timeout=timeout, retries=retries, headers=headers, backoff=backoff).decode(
        encoding, errors="replace"
    )


def http_get_json(
    url: str,
    timeout: int = 30,
    retries: int = 3,
    headers: Optional[Dict[str, str]] = None,
    backoff: float = 1.0,
) -> Any:
    """Perform an HTTP GET and parse the response as JSON."""
    raw = http_get_bytes(url, timeout=timeout, retries=retries, headers=headers, backoff=backoff)
    return json.loads(raw.decode("utf-8"))


def atomic_write_bytes(path: Path | str, data: bytes) -> Path:
    """Atomically write raw bytes to `path` via a sibling temp file and os.replace."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return target


def atomic_write_text(path: Path | str, text: str, encoding: str = "utf-8") -> Path:
    """Atomically write UTF-8 text to `path`."""
    return atomic_write_bytes(path, text.encode(encoding))


def atomic_write_json(
    path: Path | str,
    data: Any,
    indent: Optional[int] = None,
    ensure_ascii: bool = False,
) -> Path:
    """Atomically serialize `data` as JSON to `path`."""
    payload = json.dumps(data, indent=indent, ensure_ascii=ensure_ascii)
    return atomic_write_text(path, payload, encoding="utf-8")


def get_cache_path(*parts: str) -> Path:
    """Return a path inside `data/cache/` and ensure its parent directory exists."""
    path = CACHE_DIR.joinpath(*parts)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def is_cache_fresh(path: Path, max_age_seconds: Optional[float] = None) -> bool:
    """Return True if `path` exists and (when `max_age_seconds` is set) is newer than the TTL."""
    if not path.exists():
        return False
    if max_age_seconds is None:
        return True
    age = time.time() - path.stat().st_mtime
    return age <= max_age_seconds


def fetch_cached_bytes(
    url: str,
    cache_path: Path | str,
    force: bool = False,
    max_age_seconds: Optional[float] = None,
    timeout: int = 30,
    retries: int = 3,
    headers: Optional[Dict[str, str]] = None,
) -> bytes:
    """Return cached bytes if fresh, otherwise download from `url` and save atomically."""
    cpath = Path(cache_path)
    if not force and is_cache_fresh(cpath, max_age_seconds=max_age_seconds):
        return cpath.read_bytes()
    raw = http_get_bytes(url, timeout=timeout, retries=retries, headers=headers)
    atomic_write_bytes(cpath, raw)
    return raw


def fetch_cached_json(
    url: str,
    cache_path: Path | str,
    force: bool = False,
    max_age_seconds: Optional[float] = None,
    timeout: int = 30,
    retries: int = 3,
    headers: Optional[Dict[str, str]] = None,
    indent: Optional[int] = None,
) -> Any:
    """Return cached JSON if fresh, otherwise download from `url` and save atomically."""
    cpath = Path(cache_path)
    if not force and is_cache_fresh(cpath, max_age_seconds=max_age_seconds):
        return json.loads(cpath.read_text(encoding="utf-8"))
    data = http_get_json(url, timeout=timeout, retries=retries, headers=headers)
    atomic_write_json(cpath, data, indent=indent)
    return data
