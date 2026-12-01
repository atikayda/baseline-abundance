#!/usr/bin/env python3
"""Build raw 2026 House of Representatives roll-call vote records from local Hansard SQLite.

Reads:
  - data/processed/hansard_fts.sqlite (`divisions`, `division_votes`, `meta`)
  - data/processed/divisions_dataset.json (150 Commonwealth Electoral Divisions -> sitting MP person_id)

Outputs:
  - data/processed/direct_votes.json

Zero editorial policy scoring: every division is classified solely by transparent,
inspectable keyword matching on its official parliamentary heading, and the exact
`topic_rules` dictionary is embedded in the output JSON for full auditability.
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.common import PROCESSED_DIR, atomic_write_json, utc_now_iso

HANSARD_DB_PATH = PROCESSED_DIR / "hansard_fts.sqlite"
DIVISIONS_DATASET_PATH = PROCESSED_DIR / "divisions_dataset.json"
OUTPUT_PATH = PROCESSED_DIR / "direct_votes.json"

SOURCE_LABEL = "data.openaustralia.org raw ParlParse XML / Parliament of Australia"
MAX_RECENT_VOTES_PER_MP = 40

# Ordered topic classification rules evaluated in sequence against the lowercase official heading.
# First matching topic wins; headings matching no rule are classified as "other".
TOPIC_ORDER: List[str] = [
    "housing",
    "energy_climate",
    "health_education",
    "transparency_integrity",
    "economy_cost_of_living",
    "other",
]

TOPIC_RULES: Dict[str, List[str]] = OrderedDict(
    [
        (
            "housing",
            [
                "housing",
                "rent ",
                "rental",
                "renter",
                "mortgage",
                "homeless",
                "build to rent",
                "first home",
                "social housing",
                "public housing",
                "affordable housing",
                "tenancy",
                "residential",
            ],
        ),
        (
            "energy_climate",
            [
                "energy",
                "climate",
                "carbon",
                "emissions",
                "renewable",
                "solar",
                "battery",
                "electricity",
                "domestic gas",
                "gas reservation",
                "fossil",
                "forest",
                "environment",
                "net zero",
                "safeguard",
                "hydrogen",
                "clean energy",
            ],
        ),
        (
            "health_education",
            [
                "health",
                "aged care",
                "medicare",
                "medicine",
                "pharmaceutical",
                "ndis",
                "disability",
                "hospital",
                "veterans' healthcare",
                "mental health",
                "universit",
                "education",
                "school",
                "childcare",
                "student",
                "hecs",
                "tafe",
                "tobacco",
            ],
        ),
        (
            "transparency_integrity",
            [
                "electoral",
                "anti-corruption",
                "corruption",
                "integrity",
                "transparency",
                "disclosure",
                "freedom of information",
                "whistleblower",
                "lobby",
                "political donation",
                "royal commission",
                "financial reporting",
                "accountability",
                "censure",
                "news journalism",
                "news media bargaining",
                "consultation",
            ],
        ),
        (
            "economy_cost_of_living",
            [
                "tax",
                "treasury",
                "appropriation",
                "budget",
                "economy",
                "fuel excise",
                "cost of living",
                "wage",
                "workplace",
                "superannuation",
                "consumer",
                "cash distribution",
                "child support",
                "family assistance",
                "passenger movement charge",
                "tariff",
                "competition",
                "inflation",
            ],
        ),
    ]
)


def classify_heading(heading: str) -> str:
    """Classify an official parliamentary division heading using TOPIC_RULES."""
    low = f" {(heading or '').lower()} "
    for topic, keywords in TOPIC_RULES.items():
        for kw in keywords:
            if kw in low:
                return topic
    return "other"


def _gid_sort_key(date_str: str, gid: str) -> Tuple[str, Tuple[int, ...], str]:
    """Sort divisions chronologically newest-first using numeric fragment ordering."""
    tail = gid.rsplit("/", 1)[-1]
    nums = tuple(int(n) for n in re.findall(r"\d+", tail))
    return (date_str or "", nums, gid or "")


def build_direct_votes() -> Dict[str, Any]:
    """Read raw divisions and MP votes from hansard_fts.sqlite and write direct_votes.json."""
    if not HANSARD_DB_PATH.exists():
        raise FileNotFoundError(f"Missing Hansard SQLite DB: {HANSARD_DB_PATH}")
    if not DIVISIONS_DATASET_PATH.exists():
        raise FileNotFoundError(f"Missing divisions dataset: {DIVISIONS_DATASET_PATH}")

    ds = json.loads(DIVISIONS_DATASET_PATH.read_text(encoding="utf-8"))
    divisions_meta = ds.get("divisions") or {}

    conn = sqlite3.connect(str(HANSARD_DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
        raw_divisions = conn.execute(
            """
            SELECT gid, date, heading, aye_count, no_count, openaustralia_url
            FROM divisions
            """
        ).fetchall()
        raw_votes = conn.execute(
            """
            SELECT division_gid, person_id, speaker_name, vote
            FROM division_votes
            """
        ).fetchall()
    finally:
        conn.close()

    # Build catalog sorted newest first
    div_by_gid: Dict[str, Dict[str, Any]] = {}
    catalog: List[Dict[str, Any]] = []
    topic_counts: Dict[str, int] = {t: 0 for t in TOPIC_ORDER}

    sorted_divs = sorted(
        raw_divisions,
        key=lambda r: _gid_sort_key(r["date"], r["gid"]),
        reverse=True,
    )

    for r in sorted_divs:
        topic = classify_heading(r["heading"])
        topic_counts[topic] = topic_counts.get(topic, 0) + 1
        entry = {
            "gid": r["gid"],
            "date": r["date"],
            "heading": r["heading"],
            "topic": topic,
            "aye_count": int(r["aye_count"] or 0),
            "no_count": int(r["no_count"] or 0),
            "openaustralia_url": r["openaustralia_url"],
        }
        div_by_gid[r["gid"]] = entry
        catalog.append(entry)

    total_divisions = len(catalog)

    # Group raw MP votes by person_id
    votes_by_person: Dict[str, List[Dict[str, Any]]] = {}
    speaker_name_by_person: Dict[str, str] = {}
    for v in raw_votes:
        pid = str(v["person_id"] or "").strip()
        dgid = str(v["division_gid"] or "").strip()
        if not pid or dgid not in div_by_gid:
            continue
        vote_norm = str(v["vote"] or "").strip().lower()
        if vote_norm not in ("aye", "no"):
            continue
        if v["speaker_name"] and pid not in speaker_name_by_person:
            speaker_name_by_person[pid] = str(v["speaker_name"]).strip()
        d = div_by_gid[dgid]
        votes_by_person.setdefault(pid, []).append(
            {
                "gid": d["gid"],
                "date": d["date"],
                "heading": d["heading"],
                "topic": d["topic"],
                "vote": vote_norm,
                "aye_count": d["aye_count"],
                "no_count": d["no_count"],
                "openaustralia_url": d["openaustralia_url"],
            }
        )

    # Sort each MP's votes newest first
    for pid, vlist in votes_by_person.items():
        vlist.sort(key=lambda item: _gid_sort_key(item["date"], item["gid"]), reverse=True)

    # Build by_division_key across all 150 Commonwealth Electoral Divisions
    by_division_key: Dict[str, Dict[str, Any]] = {}
    divisions_with_votes = 0
    total_mp_votes_mapped = 0

    for dkey in sorted(divisions_meta.keys()):
        dinfo = divisions_meta[dkey]
        rep = dinfo.get("representative") or {}
        division_name = str(dinfo.get("division") or dkey.title()).strip()
        pid = str(rep.get("person_id") or "").strip()
        rep_name = str(rep.get("name") or speaker_name_by_person.get(pid) or "").strip()

        mp_votes = votes_by_person.get(pid, [])
        aye_total = sum(1 for item in mp_votes if item["vote"] == "aye")
        no_total = sum(1 for item in mp_votes if item["vote"] == "no")
        votes_recorded = len(mp_votes)
        if votes_recorded > 0:
            divisions_with_votes += 1
        total_mp_votes_mapped += votes_recorded

        participation_pct = round((votes_recorded / total_divisions) * 100.0, 1) if total_divisions > 0 else 0.0

        topic_summary: Dict[str, Dict[str, int]] = {
            t: {"aye": 0, "no": 0, "total": 0} for t in TOPIC_ORDER
        }
        for item in mp_votes:
            t = item["topic"]
            bucket = topic_summary.setdefault(t, {"aye": 0, "no": 0, "total": 0})
            if item["vote"] == "aye":
                bucket["aye"] += 1
            elif item["vote"] == "no":
                bucket["no"] += 1
            bucket["total"] += 1

        by_division_key[dkey] = {
            "division": division_name,
            "person_id": pid,
            "speaker_name": speaker_name_by_person.get(pid) or rep_name,
            "votes_recorded": votes_recorded,
            "aye_total": aye_total,
            "no_total": no_total,
            "participation_pct": participation_pct,
            "topic_summary": topic_summary,
            "recent_votes": mp_votes[:MAX_RECENT_VOTES_PER_MP],
        }

    earliest_date = meta.get("earliest_date") or (min((d["date"] for d in catalog), default=""))
    latest_date = meta.get("latest_date") or (max((d["date"] for d in catalog), default=""))

    payload: Dict[str, Any] = {
        "generated_at": utc_now_iso(),
        "source": SOURCE_LABEL,
        "license": "CC BY-NC-ND 3.0 AU (OpenAustralia / Commonwealth of Australia Hansard)",
        "window": {
            "earliest_date": earliest_date,
            "latest_date": latest_date,
            "sitting_days_indexed": int(meta.get("sitting_days_indexed") or 0),
        },
        "topic_rules": {
            "matching_method": "Case-insensitive substring match against official parliamentary division heading; first matching topic in TOPIC_ORDER wins; unmatched divisions fall into 'other'.",
            "topic_order": TOPIC_ORDER,
            "keywords_by_topic": dict(TOPIC_RULES),
        },
        "total_divisions": total_divisions,
        "topic_counts": topic_counts,
        "stats": {
            "total_electorates": len(by_division_key),
            "electorates_with_votes": divisions_with_votes,
            "total_mp_votes_in_db": len(raw_votes),
            "total_mp_votes_mapped_to_sitting_mps": total_mp_votes_mapped,
            "max_recent_votes_per_mp": MAX_RECENT_VOTES_PER_MP,
        },
        "divisions_catalog": catalog,
        "by_division_key": by_division_key,
    }

    atomic_write_json(OUTPUT_PATH, payload, indent=None)
    print(f"[direct_votes] Wrote {OUTPUT_PATH} ({OUTPUT_PATH.stat().st_size:,} bytes)")
    print(f"[direct_votes] Total divisions: {total_divisions}, Topic counts: {json.dumps(topic_counts)}")
    print(f"[direct_votes] Stats: {json.dumps(payload['stats'])}")
    return payload


def main() -> None:
    build_direct_votes()


if __name__ == "__main__":
    main()
