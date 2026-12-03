#!/usr/bin/env python3
"""
Tiered automated data-refresh orchestrator for openabundance.au.

Designed to run safely inside the deployed container (or on the host):
    docker exec -u 0 openabundance-web python3 /app/pipeline/refresh_all.py --tier daily

Features (pure Python stdlib):
- Concurrency protection via fcntl.flock (/tmp/openabundance_refresh.lock)
- Tiered selective cache eviction (refreshes fast-moving upstream data without
  re-downloading static ASGS 2021 boundary GeoJSONs or spatial weight tables)
- Pre-step atomic snapshot + post-step JSON/SQLite validation + automatic rollback
  so a single upstream outage never breaks or corrupts live site data
- Persistent telemetry written to data/processed/refresh_status.json (0644)
"""

from __future__ import annotations

import argparse
import fcntl
import glob
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    CACHE_DIR,
    PROCESSED_DIR,
    atomic_write_json,
    utc_now_iso,
)

PIPELINE_DIR = Path(__file__).resolve().parent
LOCK_PATH = Path("/tmp/openabundance_refresh.lock")
STATUS_PATH = PROCESSED_DIR / "refresh_status.json"


@dataclass(frozen=True)
class StepSpec:
    script: str
    output: str
    args: Tuple[str, ...] = ()
    kind: str = "json"  # "json" or "sqlite"


# Selective cache globs (relative to data/cache/) evicted before each tier runs.
# Static ASGS 2021 polygon GeoJSONs and spatial weight maps are intentionally preserved.
TIER_CACHE_EVICTIONS: Dict[str, List[str]] = {
    "daily": [
        "fuel/wa_fuelwatch_*.json",
        "fuel/aip_tgp*.xlsx",
        "bill_savers/aemo_*",
        "bill_savers/bank_*",
        "bill_savers/eme_*",
    ],
    "weekly": [
        "national_das/*.json",
        "money/austender_parsed.json",
        "money/moreton_*",
        "upcoming_parliament/*",
    ],
    "monthly": [
        "physical_energy/*.csv",
        "building_approvals/*.csv",
        "housing_living_floor/*.csv",
        "housing_living_floor/*.xlsx",
        "income_labour/*.csv",
        "income_labour/*.xlsx",
        "food_prices/*",
        "insurance/*",
        "insurance_providers/*",
        "pay_gaps/*",
        "wave3_equity/*",
        "wave3_mobility/*.csv",
        "wave3_mobility/*.json",
        "health_env/*.csv",
        "health_env/*.xlsx",
        "health_env/*.json",
        "medicare_health/*.xlsx",
        "medicare_health/*.zip",
        "education/*.xlsx",
        "education/*.csv",
        "bill_savers/mba_*.csv",
        "fuel/qld_fuel_*.csv",
        "fuel/nsw_act_fuelcheck_*.xlsx",
    ],
}

# Verified exact pipeline script names and their target data/processed/ outputs.
TIER_STEPS: Dict[str, List[StepSpec]] = {
    "daily": [
        StepSpec("fetch_fuel_and_excise.py", "fuel_and_excise.json"),
        StepSpec("fetch_bill_savers.py", "bill_savers.json"),
        StepSpec("build_subdivision_index.py", "subdivision_index.json"),
        StepSpec("build_stats_registry.py", "stats_registry.json"),
    ],
    "weekly": [
        StepSpec("ingest_national_das.py", "national_direct_das.json"),
        StepSpec("ingest_aph_handbook.py", "parliament_direct.json"),
        StepSpec("ingest_openaustralia_xml.py", "hansard_fts.sqlite", kind="sqlite"),
        StepSpec("build_direct_votes.py", "direct_votes.json"),
        StepSpec("build_bills_spotlight.py", "bills_spotlight.json"),
        StepSpec("fetch_upcoming_parliament.py", "upcoming_parliament.json"),
        StepSpec("build_attention_audit.py", "parliament_attention.json"),
        StepSpec("ingest_austender.py", "money_and_da.json"),
        StepSpec("ingest_moreton_da.py", "money_and_da.json"),
        StepSpec("build_stats_registry.py", "stats_registry.json"),
    ],
    "monthly": [
        StepSpec("ingest_physical_energy.py", "physical_energy.json"),
        StepSpec("ingest_building_approvals.py", "building_approvals.json"),
        StepSpec("ingest_wave3_equity_survival.py", "equity_survival.json"),
        StepSpec("fetch_pay_gaps.py", "pay_gaps.json"),
        StepSpec("ingest_wave3_mobility_waits.py", "mobility_waits.json"),
        StepSpec("fetch_income_labour.py", "income_and_labour.json"),
        StepSpec("fetch_housing_living_floor.py", "housing_living_floor.json"),
        StepSpec("build_headline_vs_reality.py", "headline_vs_reality.json"),
        StepSpec("fetch_food_prices.py", "food_prices.json"),
        StepSpec("fetch_insurance.py", "insurance.json"),
        StepSpec("fetch_insurance_providers.py", "insurance_providers.json"),
        StepSpec("ingest_health_env_integrity.py", "health_env_integrity.json"),
        StepSpec("ingest_medicare_health.py", "medicare_health.json"),
        StepSpec("fetch_education.py", "education.json"),
        StepSpec("fetch_fuel_and_excise.py", "fuel_and_excise.json"),
        StepSpec("fetch_bill_savers.py", "bill_savers.json"),
        StepSpec("build_subdivision_index.py", "subdivision_index.json"),
        StepSpec("build_stats_registry.py", "stats_registry.json"),
    ],
}


def resolve_plan(tier: str) -> Tuple[List[str], List[StepSpec]]:
    if tier == "all":
        evictions: List[str] = []
        steps: List[StepSpec] = []
        seen_scripts = set()
        for t in ("monthly", "weekly", "daily"):
            for pat in TIER_CACHE_EVICTIONS[t]:
                if pat not in evictions:
                    evictions.append(pat)
            for sp in TIER_STEPS[t]:
                # Keep final aggregation scripts once at the very end
                if sp.script in ("build_subdivision_index.py", "build_stats_registry.py"):
                    continue
                if sp.script not in seen_scripts:
                    seen_scripts.add(sp.script)
                    steps.append(sp)
        steps.append(StepSpec("build_subdivision_index.py", "subdivision_index.json"))
        steps.append(StepSpec("build_stats_registry.py", "stats_registry.json"))
        return evictions, steps
    return list(TIER_CACHE_EVICTIONS[tier]), list(TIER_STEPS[tier])


def evict_cache_patterns(patterns: List[str], dry_run: bool = False) -> Tuple[int, List[str]]:
    removed = 0
    matched_summary: List[str] = []
    for rel_pat in patterns:
        full_pat = str(CACHE_DIR / rel_pat)
        matches = sorted(glob.glob(full_pat))
        file_matches = [m for m in matches if os.path.isfile(m)]
        matched_summary.append(f"{rel_pat} ({len(file_matches)} files)")
        if dry_run:
            removed += len(file_matches)
            continue
        for fp in file_matches:
            try:
                os.unlink(fp)
                removed += 1
            except OSError:
                pass
    return removed, matched_summary


def validate_output(path: Path, kind: str) -> Tuple[bool, int, Optional[str]]:
    if not path.exists():
        return False, 0, f"output file missing: {path.name}"
    size = path.stat().st_size
    if kind == "sqlite":
        if size < 4096:
            return False, size, f"sqlite file too small ({size} bytes)"
        try:
            conn = sqlite3.connect(str(path))
            try:
                res = conn.execute("PRAGMA quick_check").fetchone()
                if not res or str(res[0]).lower() != "ok":
                    return False, size, f"sqlite quick_check failed: {res}"
            finally:
                conn.close()
            return True, size, None
        except Exception as exc:
            return False, size, f"sqlite validation error: {exc}"

    if size < 100:
        return False, size, f"json file too small ({size} bytes)"
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, (dict, list)) or len(data) == 0:
            return False, size, "json root is empty or invalid type"
        return True, size, None
    except Exception as exc:
        return False, size, f"json parse error: {exc}"


def restore_backup(backup_path: Optional[Path], target_path: Path) -> None:
    if not backup_path or not backup_path.exists():
        return
    tmp_restore = target_path.with_suffix(target_path.suffix + ".restore.tmp")
    shutil.copy2(backup_path, tmp_restore)
    os.chmod(tmp_restore, 0o644)
    os.replace(tmp_restore, target_path)


def run_step(spec: StepSpec, timeout_sec: int, dry_run: bool = False) -> Dict[str, Any]:
    script_path = PIPELINE_DIR / spec.script
    target_path = PROCESSED_DIR / spec.output

    if not script_path.exists():
        return {
            "script": spec.script,
            "output": spec.output,
            "ok": False,
            "duration_sec": 0.0,
            "output_bytes": target_path.stat().st_size if target_path.exists() else 0,
            "error": f"script not found: {script_path}",
            "rolled_back": False,
        }

    if dry_run:
        return {
            "script": spec.script,
            "output": spec.output,
            "ok": True,
            "duration_sec": 0.0,
            "output_bytes": target_path.stat().st_size if target_path.exists() else 0,
            "error": None,
            "rolled_back": False,
        }

    # Snapshot existing output before running so failures never corrupt live data
    backup_path: Optional[Path] = None
    if target_path.exists():
        fd, tmp_name = tempfile.mkstemp(prefix=f"oa_bak_{spec.output}_", dir="/tmp")
        os.close(fd)
        backup_path = Path(tmp_name)
        shutil.copy2(target_path, backup_path)

    cmd = [sys.executable, str(script_path), *spec.args]
    t0 = time.monotonic()
    err_msg: Optional[str] = None
    rolled_back = False

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(PIPELINE_DIR.parent),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
        if proc.returncode != 0:
            tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-4:]
            err_msg = f"exit {proc.returncode}: {' | '.join(tail)}"[:400]
    except subprocess.TimeoutExpired:
        err_msg = f"timed out after {timeout_sec}s"
    except Exception as exc:
        err_msg = f"execution error: {exc}"

    elapsed = round(time.monotonic() - t0, 2)

    if err_msg is None:
        valid, out_bytes, val_err = validate_output(target_path, spec.kind)
        if valid:
            try:
                os.chmod(target_path, 0o644)
            except OSError:
                pass
        else:
            err_msg = val_err
    else:
        out_bytes = target_path.stat().st_size if target_path.exists() else 0

    if err_msg is not None and backup_path is not None:
        restore_backup(backup_path, target_path)
        rolled_back = True
        out_bytes = target_path.stat().st_size if target_path.exists() else 0

    if backup_path is not None and backup_path.exists():
        try:
            backup_path.unlink()
        except OSError:
            pass

    return {
        "script": spec.script,
        "output": spec.output,
        "ok": err_msg is None,
        "duration_sec": elapsed,
        "output_bytes": out_bytes,
        "error": err_msg,
        "rolled_back": rolled_back,
    }


def write_status(tier: str, steps: List[Dict[str, Any]], total_dur: float, evicted: int) -> None:
    existing_tiers: Dict[str, Any] = {}
    if STATUS_PATH.exists():
        try:
            prev = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
            if isinstance(prev.get("tiers"), dict):
                existing_tiers = prev["tiers"]
        except Exception:
            pass

    now = utc_now_iso()
    ok_count = sum(1 for s in steps if s["ok"])
    fail_count = len(steps) - ok_count

    tier_summary = {
        "last_run_at": now,
        "ok_count": ok_count,
        "fail_count": fail_count,
        "cache_files_evicted": evicted,
        "total_duration_sec": round(total_dur, 2),
        "steps": steps,
    }
    existing_tiers[tier] = tier_summary

    payload = {
        "last_run_at": now,
        "tier": tier,
        "ok_count": ok_count,
        "fail_count": fail_count,
        "cache_files_evicted": evicted,
        "total_duration_sec": round(total_dur, 2),
        "steps": steps,
        "tiers": existing_tiers,
    }
    atomic_write_json(STATUS_PATH, payload, indent=2)
    try:
        os.chmod(STATUS_PATH, 0o644)
    except OSError:
        pass


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Tiered automated data-refresh orchestrator for openabundance.au."
    )
    parser.add_argument(
        "--tier",
        required=True,
        choices=("daily", "weekly", "monthly", "all"),
        help="Refresh tier to execute.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show cache patterns to evict and scripts to run without modifying any files.",
    )
    parser.add_argument(
        "--timeout-per-script",
        type=int,
        default=600,
        help="Per-script subprocess timeout in seconds (default: 600).",
    )
    args = parser.parse_args()

    evictions, steps_plan = resolve_plan(args.tier)

    if args.dry_run:
        ev_count, ev_summary = evict_cache_patterns(evictions, dry_run=True)
        print(f"[refresh][dry-run] tier={args.tier} | would evict {ev_count} cached files:")
        for line in ev_summary:
            print(f"  cache: {line}")
        print(f"[refresh][dry-run] would run {len(steps_plan)} scripts (timeout={args.timeout_per_script}s each):")
        missing = 0
        for idx, sp in enumerate(steps_plan, 1):
            exists = (PIPELINE_DIR / sp.script).exists()
            tag = "OK" if exists else "MISSING!"
            if not exists:
                missing += 1
            print(f"  {idx:2d}. {sp.script} -> data/processed/{sp.output} [{tag}]")
        return 1 if missing else 0

    # Non-blocking exclusive lock to prevent overlapping cron runs
    lock_fh = open(LOCK_PATH, "w", encoding="utf-8")
    try:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print(f"[refresh] Another refresh is already holding {LOCK_PATH}; skipping {args.tier} run.")
        lock_fh.close()
        return 0

    try:
        lock_fh.write(f"pid={os.getpid()} tier={args.tier} started={utc_now_iso()}\n")
        lock_fh.flush()

        t_start = time.monotonic()
        print(f"[refresh] Starting tier={args.tier} at {utc_now_iso()}")

        ev_count, ev_summary = evict_cache_patterns(evictions, dry_run=False)
        print(f"[refresh] Evicted {ev_count} cached files ({', '.join(ev_summary)})")

        results: List[Dict[str, Any]] = []
        for idx, sp in enumerate(steps_plan, 1):
            print(f"[refresh] ({idx}/{len(steps_plan)}) Running {sp.script} -> {sp.output} ...")
            res = run_step(sp, timeout_sec=args.timeout_per_script, dry_run=False)
            results.append(res)
            status_word = "OK" if res["ok"] else ("ROLLED BACK" if res["rolled_back"] else "FAILED")
            print(
                f"[refresh]   -> {status_word} in {res['duration_sec']}s "
                f"({res['output_bytes']:,} bytes)"
                + (f" | {res['error']}" if res["error"] else "")
            )

        total_dur = time.monotonic() - t_start
        write_status(args.tier, results, total_dur, ev_count)
        ok_n = sum(1 for r in results if r["ok"])
        fail_n = len(results) - ok_n
        print(
            f"[refresh] Finished tier={args.tier} in {total_dur:.1f}s: "
            f"{ok_n}/{len(results)} ok, {fail_n} failed. Status -> {STATUS_PATH}"
        )
        return 0 if fail_n == 0 else 2
    finally:
        try:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        lock_fh.close()


if __name__ == "__main__":
    raise SystemExit(main())
