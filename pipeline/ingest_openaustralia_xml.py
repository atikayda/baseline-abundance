#!/usr/bin/env python3
"""Direct ingestion of OpenAustralia House of Representatives Hansard XML into SQLite FTS5.

Fetches:
  - Directory listing of https://data.openaustralia.org/scrapedxml/representatives_debates/
  - Latest N sitting-day XML files (default: 20), cached under data/cache/parliament/debates_xml/
  - OpenAustralia members/people.xml (for exact member_id -> person_id resolution)

Outputs:
  - data/processed/hansard_fts.sqlite
    Tables:
      - speeches(gid TEXT PRIMARY KEY, date TEXT, person_id TEXT, speaker_name TEXT,
                 heading TEXT, body TEXT, openaustralia_url TEXT)
      - speeches_fts (FTS5 virtual table over heading, body, speaker_name, person_id, date)
      - divisions(gid TEXT PRIMARY KEY, date TEXT, heading TEXT, aye_count INT, no_count INT,
                  openaustralia_url TEXT)
      - division_votes(division_gid TEXT, person_id TEXT, speaker_name TEXT, vote TEXT)
      - meta(key TEXT PRIMARY KEY, value TEXT)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.common import (
    PROCESSED_DIR,
    fetch_cached_bytes,
    get_cache_path,
    http_get_text,
    utc_now_iso,
)

DEBATES_INDEX_URL = "https://data.openaustralia.org/scrapedxml/representatives_debates/"
OPENAUST_PEOPLE_XML = "https://data.openaustralia.org/members/people.xml"
OPENAUST_DEBATE_WEB = "https://www.openaustralia.org.au/debates/?id="
OUTPUT_DB_PATH = PROCESSED_DIR / "hansard_fts.sqlite"
DIVISIONS_DATASET_PATH = PROCESSED_DIR / "divisions_dataset.json"

DATE_XML_RE = re.compile(r'href="(\d{4}-\d{2}-\d{2}\.xml)"')
WHITESPACE_RE = re.compile(r"\s+")


def _clean_text(text: str) -> str:
    return WHITESPACE_RE.sub(" ", text or "").strip()


def _extract_numeric_id(publicwhip_id: str) -> str:
    if not publicwhip_id:
        return ""
    return publicwhip_id.rstrip("/").rsplit("/", 1)[-1].strip()


def _short_debate_id(gid: str) -> str:
    """Convert 'uk.org.publicwhip/debate/2026-11-26.3.3' -> '2026-11-26.3.3'."""
    if "/debate/" in gid:
        return gid.split("/debate/", 1)[1]
    return gid.rsplit("/", 1)[-1]


def _load_member_to_person_map(force: bool = False) -> Dict[str, str]:
    """Load authoritative member_id -> person_id mapping from OpenAustralia people.xml."""
    mapping: Dict[str, str] = {}

    people_bytes = fetch_cached_bytes(
        OPENAUST_PEOPLE_XML,
        get_cache_path("parliament", "people.xml"),
        force=force,
        max_age_seconds=24 * 3600,
    )
    root = ET.fromstring(people_bytes)
    for person in root.findall("person"):
        pid = _extract_numeric_id(person.attrib.get("id", ""))
        if not pid:
            continue
        for office in person.findall("office"):
            oid = office.attrib.get("id", "")
            if "/member/" in oid:
                mid = _extract_numeric_id(oid)
                if mid:
                    mapping[mid] = pid

    # Supplement from divisions_dataset.json if present
    if DIVISIONS_DATASET_PATH.exists():
        try:
            ds = json.loads(DIVISIONS_DATASET_PATH.read_text(encoding="utf-8"))
            for div in (ds.get("divisions") or {}).values():
                rep = div.get("representative") or {}
                mid = str(rep.get("member_id") or "").strip()
                pid = str(rep.get("person_id") or "").strip()
                if mid and pid and mid not in mapping:
                    mapping[mid] = pid
        except Exception:
            pass

    return mapping


def _resolve_person_id(speakerid: str, member_to_person: Dict[str, str]) -> str:
    """Resolve OpenAustralia speakerid attribute to canonical numeric person_id."""
    if not speakerid or speakerid == "unknown":
        return ""
    if "/person/" in speakerid:
        return _extract_numeric_id(speakerid)
    if "/member/" in speakerid:
        mid = _extract_numeric_id(speakerid)
        return member_to_person.get(mid, "")
    return ""


def _extract_speech_body(speech_el: ET.Element) -> str:
    """Extract readable speech paragraphs from a <speech> element."""
    paragraphs: List[str] = []
    p_nodes = speech_el.findall("p")
    if p_nodes:
        for p in p_nodes:
            txt = _clean_text("".join(p.itertext()))
            if txt:
                paragraphs.append(txt)
    if not paragraphs:
        txt = _clean_text("".join(speech_el.itertext()))
        if txt:
            paragraphs.append(txt)
    return "\n\n".join(paragraphs)


def _combine_heading(major: str, minor: str) -> str:
    if major and minor and major.lower() != minor.lower():
        return f"{major} — {minor}"
    return minor or major or "House of Representatives Debate"


def _parse_debate_xml(
    xml_bytes: bytes,
    sitting_date: str,
    member_to_person: Dict[str, str],
) -> Tuple[List[Tuple[Any, ...]], List[Tuple[Any, ...]], List[Tuple[Any, ...]]]:
    """Parse one sitting-day Hansard XML into (speeches, divisions, division_votes)."""
    speeches: List[Tuple[Any, ...]] = []
    divisions: List[Tuple[Any, ...]] = []
    division_votes: List[Tuple[Any, ...]] = []

    root = ET.fromstring(xml_bytes)
    current_major = ""
    current_minor = ""

    for el in root:
        tag = el.tag
        if tag == "major-heading":
            current_major = _clean_text("".join(el.itertext()))
            current_minor = ""
        elif tag == "minor-heading":
            current_minor = _clean_text("".join(el.itertext()))
        elif tag == "speech":
            gid = (el.attrib.get("id") or "").strip()
            if not gid:
                continue
            speakerid = (el.attrib.get("speakerid") or "").strip()
            person_id = _resolve_person_id(speakerid, member_to_person)
            speaker_name = _clean_text(el.attrib.get("speakername") or "")
            body = _extract_speech_body(el)
            if not body:
                continue
            heading = _combine_heading(current_major, current_minor)
            oa_url = f"{OPENAUST_DEBATE_WEB}{_short_debate_id(gid)}"
            speeches.append((gid, sitting_date, person_id, speaker_name, heading, body, oa_url))
        elif tag == "division":
            gid = (el.attrib.get("id") or "").strip()
            if not gid:
                continue
            div_date = (el.attrib.get("divdate") or sitting_date).strip()
            heading = _combine_heading(current_major, current_minor)

            # Include bill ID & bill names if present inside <division><bills><bill>
            bill_id = ""
            bill_titles: List[str] = []
            for bill_el in el.findall(".//bill"):
                if not bill_id:
                    bid_cand = (bill_el.attrib.get("id") or "").strip()
                    if bid_cand:
                        bill_id = bid_cand
                bt = _clean_text("".join(bill_el.itertext()))
                if bt and bt not in bill_titles:
                    bill_titles.append(bt)
            if bill_titles:
                joined_bills = "; ".join(bill_titles)
                if joined_bills.lower() not in heading.lower():
                    heading = f"{heading} ({joined_bills})" if heading else joined_bills

            divnumber = (el.attrib.get("divnumber") or "").strip()
            raw_hansard_url = (el.attrib.get("url") or "").strip()
            if raw_hansard_url.startswith("http://"):
                hansard_url = "https://" + raw_hansard_url[len("http://"):]
            elif raw_hansard_url.startswith("https://"):
                hansard_url = raw_hansard_url
            else:
                parts = div_date.split("-")
                if len(parts) == 3:
                    hansard_url = (
                        "https://parlinfo.aph.gov.au/parlInfo/search/display/display.w3p;"
                        "adv=yes;orderBy=_fragment_number,doc_date-rev;page=0;"
                        f"query=Dataset%3Ahansardr,hansardr80%20Date%3A{parts[2]}%2F{parts[1]}%2F{parts[0]};"
                        "rec=0;resCount=Default"
                    )
                else:
                    hansard_url = "https://parlinfo.aph.gov.au/"

            aph_bill_url = (
                f"https://www.aph.gov.au/Parliamentary_Business/Bills_Legislation/Bills_Search_Results/Result?bId={bill_id}"
                if bill_id
                else ""
            )

            count_el = el.find("divisioncount")
            aye_count = 0
            no_count = 0
            if count_el is not None:
                try:
                    aye_count = int(count_el.attrib.get("ayes") or 0)
                except ValueError:
                    aye_count = 0
                try:
                    no_count = int(count_el.attrib.get("noes") or 0)
                except ValueError:
                    no_count = 0

            # Extract MP-level votes if present
            seen_vote_pids = set()
            for mlist in el.findall("memberlist"):
                list_vote = (mlist.attrib.get("vote") or "").strip().lower()
                for m_el in mlist.findall("member"):
                    m_id_attr = (m_el.attrib.get("id") or "").strip()
                    pid = _resolve_person_id(m_id_attr, member_to_person)
                    if not pid:
                        pid = _extract_numeric_id(m_id_attr)
                    if not pid or pid in seen_vote_pids:
                        continue
                    seen_vote_pids.add(pid)
                    vote = (m_el.attrib.get("vote") or list_vote).strip().lower()
                    sname = _clean_text("".join(m_el.itertext()))
                    division_votes.append((gid, pid, sname, vote))

            # Use verified HTTP 200 APH Bill Homepage (when bill_id exists) or official ParlInfo Hansard URL
            # (never broken www.openaustralia.org.au/debates/?id=<division_gid>)
            primary_div_url = aph_bill_url or hansard_url
            divisions.append(
                (gid, div_date, heading, aye_count, no_count, primary_div_url, divnumber, bill_id, aph_bill_url, hansard_url)
            )

    return speeches, divisions, division_votes


def _list_latest_debate_files(days: int) -> List[str]:
    """Fetch directory index from OpenAustralia and return the latest `days` XML filenames."""
    html = http_get_text(DEBATES_INDEX_URL, timeout=30)
    all_files = sorted(set(DATE_XML_RE.findall(html)))
    if not all_files:
        raise RuntimeError(f"No YYYY-MM-DD.xml files found at {DEBATES_INDEX_URL}")
    return all_files[-days:]


def _write_sqlite_atomic(
    output_path: Path,
    speeches: List[Tuple[Any, ...]],
    divisions: List[Tuple[Any, ...]],
    division_votes: List[Tuple[Any, ...]],
    meta_items: Dict[str, str],
) -> None:
    """Build SQLite FTS5 DB in a sibling temp file and atomically replace output_path."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{output_path.name}.", suffix=".tmp", dir=str(output_path.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)

    try:
        conn = sqlite3.connect(str(tmp_path))
        try:
            conn.execute("PRAGMA journal_mode=OFF")
            conn.execute("PRAGMA synchronous=OFF")
            conn.execute("PRAGMA temp_store=MEMORY")

            conn.executescript(
                """
                CREATE TABLE speeches (
                    gid TEXT PRIMARY KEY,
                    date TEXT,
                    person_id TEXT,
                    speaker_name TEXT,
                    heading TEXT,
                    body TEXT,
                    openaustralia_url TEXT
                );

                CREATE VIRTUAL TABLE speeches_fts USING fts5(
                    heading,
                    body,
                    speaker_name,
                    person_id,
                    date,
                    content='speeches',
                    content_rowid='rowid',
                    tokenize='porter unicode61'
                );

                CREATE TABLE divisions (
                    gid TEXT PRIMARY KEY,
                    date TEXT,
                    heading TEXT,
                    aye_count INT,
                    no_count INT,
                    openaustralia_url TEXT,
                    divnumber TEXT,
                    bill_id TEXT,
                    aph_bill_url TEXT,
                    hansard_url TEXT
                );

                CREATE TABLE division_votes (
                    division_gid TEXT,
                    person_id TEXT,
                    speaker_name TEXT,
                    vote TEXT,
                    PRIMARY KEY (division_gid, person_id)
                );

                CREATE TABLE meta (
                    key TEXT PRIMARY KEY,
                    value TEXT
                );

                CREATE INDEX idx_speeches_person_date ON speeches(person_id, date DESC);
                CREATE INDEX idx_speeches_date ON speeches(date DESC);
                CREATE INDEX idx_divisions_date ON divisions(date DESC);
                CREATE INDEX idx_division_votes_person ON division_votes(person_id);
                """
            )

            conn.executemany(
                """
                INSERT OR REPLACE INTO speeches
                    (gid, date, person_id, speaker_name, heading, body, openaustralia_url)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                speeches,
            )
            conn.executemany(
                """
                INSERT OR REPLACE INTO divisions
                    (gid, date, heading, aye_count, no_count, openaustralia_url, divnumber, bill_id, aph_bill_url, hansard_url)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                divisions,
            )
            conn.executemany(
                """
                INSERT OR REPLACE INTO division_votes
                    (division_gid, person_id, speaker_name, vote)
                VALUES (?, ?, ?, ?)
                """,
                division_votes,
            )
            conn.executemany(
                "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                list(meta_items.items()),
            )

            # Populate and optimize external-content FTS5 index
            conn.execute("INSERT INTO speeches_fts(speeches_fts) VALUES('rebuild')")
            conn.execute("INSERT INTO speeches_fts(speeches_fts) VALUES('optimize')")
            conn.commit()
            conn.execute("PRAGMA journal_mode=DELETE")
            conn.execute("VACUUM")
        finally:
            conn.close()

        os.replace(tmp_path, output_path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _list_cached_debate_files(days: int) -> List[str]:
    """List already-cached YYYY-MM-DD.xml files under data/cache/parliament/debates_xml/."""
    cache_dir = get_cache_path("parliament", "debates_xml", "_placeholder").parent
    cached = sorted(p.name for p in cache_dir.glob("*.xml") if re.match(r"^\d{4}-\d{2}-\d{2}\.xml$", p.name))
    if not cached:
        raise RuntimeError(f"No cached debate XML files found in {cache_dir}")
    return cached[-days:] if days > 0 else cached


def build_hansard_fts(days: int = 20, force: bool = False, from_cache: bool = False) -> Dict[str, Any]:
    """Download latest `days` Hansard debate XMLs (or rebuild from local cache) into SQLite FTS5."""
    print(f"[hansard] Loading member_id -> person_id mapping from OpenAustralia XML...")
    if from_cache:
        people_cache = get_cache_path("parliament", "people.xml")
        member_to_person = {}
        root = ET.fromstring(people_cache.read_bytes())
        for person in root.findall("person"):
            pid = _extract_numeric_id(person.attrib.get("id", ""))
            if not pid:
                continue
            for office in person.findall("office"):
                oid = office.attrib.get("id", "")
                if "/member/" in oid:
                    mid = _extract_numeric_id(oid)
                    if mid:
                        member_to_person[mid] = pid
    else:
        member_to_person = _load_member_to_person_map(force=force)
    print(f"[hansard] Loaded {len(member_to_person)} member_id -> person_id mappings.")

    if from_cache:
        target_files = _list_cached_debate_files(days)
        print(f"[hansard] Rebuilding offline from {len(target_files)} cached XMLs: {target_files[0]} .. {target_files[-1]}")
    else:
        print(f"[hansard] Listing {DEBATES_INDEX_URL} for latest {days} sitting days...")
        target_files = _list_latest_debate_files(days)
        print(f"[hansard] Selected {len(target_files)} sitting days: {target_files[0]} .. {target_files[-1]}")

    all_speeches: List[Tuple[Any, ...]] = []
    all_divisions: List[Tuple[Any, ...]] = []
    all_division_votes: List[Tuple[Any, ...]] = []
    sitting_dates: List[str] = []

    for idx, filename in enumerate(target_files, start=1):
        sitting_date = filename[:-4]  # strip .xml
        sitting_dates.append(sitting_date)
        cache_path = get_cache_path("parliament", "debates_xml", filename)
        if from_cache:
            was_cached = True
            xml_bytes = cache_path.read_bytes()
        else:
            was_cached = cache_path.exists() and not force
            xml_bytes = fetch_cached_bytes(
                f"{DEBATES_INDEX_URL}{filename}",
                cache_path,
                force=force,
                timeout=45,
            )
        speeches, divisions, div_votes = _parse_debate_xml(xml_bytes, sitting_date, member_to_person)
        all_speeches.extend(speeches)
        all_divisions.extend(divisions)
        all_division_votes.extend(div_votes)
        status = "cached" if was_cached else "downloaded"
        print(
            f"[hansard] ({idx}/{len(target_files)}) {filename} [{status}]: "
            f"{len(speeches)} speeches, {len(divisions)} divisions"
        )
        if not was_cached and idx < len(target_files):
            time.sleep(0.15)

    meta_items = {
        "generated_at": utc_now_iso(),
        "sitting_days_indexed": str(len(sitting_dates)),
        "earliest_date": min(sitting_dates) if sitting_dates else "",
        "latest_date": max(sitting_dates) if sitting_dates else "",
        "speech_count": str(len(all_speeches)),
        "division_count": str(len(all_divisions)),
        "division_vote_count": str(len(all_division_votes)),
        "source_url": DEBATES_INDEX_URL,
        "license": "CC BY-NC-ND 3.0 AU (OpenAustralia / Commonwealth of Australia Hansard)",
    }

    print(f"[hansard] Writing SQLite FTS5 database to {OUTPUT_DB_PATH}...")
    _write_sqlite_atomic(
        OUTPUT_DB_PATH,
        all_speeches,
        all_divisions,
        all_division_votes,
        meta_items,
    )
    os.chmod(OUTPUT_DB_PATH, 0o644)
    print(f"[hansard] Built {OUTPUT_DB_PATH} ({OUTPUT_DB_PATH.stat().st_size:,} bytes)")
    print(f"[hansard] Meta: {json.dumps(meta_items)}")
    return meta_items


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest OpenAustralia Hansard XML debates into SQLite FTS5.")
    parser.add_argument("--days", type=int, default=40, help="Number of most recent sitting-day XML files to index.")
    parser.add_argument("--force", action="store_true", help="Ignore local cache and re-download debate XMLs.")
    parser.add_argument("--from-cache", action="store_true", help="Rebuild SQLite strictly from local cached XMLs.")
    args = parser.parse_args()
    build_hansard_fts(days=args.days, force=args.force, from_cache=args.from_cache)


if __name__ == "__main__":
    main()
