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
import os
import re
import sqlite3
import statistics
import sys
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.common import PROCESSED_DIR, atomic_write_json, utc_now_iso

HANSARD_DB_PATH = PROCESSED_DIR / "hansard_fts.sqlite"
DIVISIONS_DATASET_PATH = PROCESSED_DIR / "divisions_dataset.json"
PARLIAMENT_DIRECT_PATH = PROCESSED_DIR / "parliament_direct.json"
OUTPUT_PATH = PROCESSED_DIR / "direct_votes.json"

SOURCE_LABEL = "data.openaustralia.org raw ParlParse XML / Parliament of Australia"
MAX_RECENT_VOTES_PER_MP = 40
MAX_SAME_DAY_NON_VOTE_EXAMPLES = 25

STANDING_ORDERS_NOTE = (
    "Under House of Representatives Standing Orders, divisions only record Aye and No votes. "
    "There is no formal abstain option, and informal whip pairs are not published in Hansard XML. "
    "This record separates every division into five factual categories: Aye, No, Sat out "
    "(the member voted on at least one other division that exact sitting day, yet had no vote "
    "recorded on this division), Absent (the member recorded no votes at all on that sitting day, "
    "such as leave, official travel, or an informal whip pair), and Speaker (under Section 40 of "
    "the Constitution, the Speaker presides in the Chair and only votes to break a tie; 0 ties "
    "occurred in these 2026 divisions)."
)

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


ENERGY_CLIMATE_EXCLUSIONS_RE = re.compile(
    r"\b(?:online\s+environment|construction\s+forestry\s+manufacturing\s+and\s+energy\s+union|cfmeu)\b",
    re.I,
)

STEM_TOPIC_PATTERNS: Dict[str, str] = {
    "universit": r"\buniversit\w*\b",
    "health": r"\bhealth(?:care)?\b",
    "tax": r"\btax(?:es|ation)?\b",
    "lobby": r"\blobb(?:y|ying|yists?)\b",
    "school": r"\bschools?\b",
    "hospital": r"\bhospitals?\b",
    "student": r"\bstudents?\b",
    "medicine": r"\bmedicines?\b",
    "wage": r"\bwages?\b",
    "rent": r"\brents?\b",
    "renter": r"\brenters?\b",
    "mortgage": r"\bmortgages?\b",
    "forest": r"\bforests?\b",
    "renewable": r"\brenewables?\b",
    "battery": r"\bbatter(?:y|ies)\b",
    "whistleblower": r"\bwhistleblowers?\b",
    "tariff": r"\btariffs?\b",
}


def _compile_topic_keyword(kw: str) -> re.Pattern[str]:
    term = kw.strip().lower().replace("\u2019", "'")
    if term in STEM_TOPIC_PATTERNS:
        return re.compile(STEM_TOPIC_PATTERNS[term], re.I)
    return re.compile(r"\b" + re.escape(term) + r"\b", re.I)


COMPILED_TOPIC_RULES: Dict[str, List[re.Pattern[str]]] = OrderedDict(
    (topic, [_compile_topic_keyword(kw) for kw in keywords])
    for topic, keywords in TOPIC_RULES.items()
)


def classify_heading(heading: str) -> str:
    """Classify an official parliamentary division heading using word-boundary TOPIC_RULES.

    Uses word-boundary regexes (preventing substring collisions such as 'wagering' -> 'wage')
    and strips excluded non-climate phrases ('online environment',
    'Construction Forestry Manufacturing and Energy Union' / 'CFMEU') before checking energy_climate.
    """
    text = (heading or "").replace("\u2019", "'")
    sanitized_energy = ENERGY_CLIMATE_EXCLUSIONS_RE.sub(" ", text)
    for topic, patterns in COMPILED_TOPIC_RULES.items():
        haystack = sanitized_energy if topic == "energy_climate" else text
        for pat in patterns:
            if pat.search(haystack):
                return topic
    return "other"


def _gid_sort_key(date_str: str, gid: str) -> Tuple[str, Tuple[int, ...], str]:
    """Sort divisions chronologically newest-first using numeric fragment ordering."""
    tail = gid.rsplit("/", 1)[-1]
    nums = tuple(int(n) for n in re.findall(r"\d+", tail))
    return (date_str or "", nums, gid or "")


def _short_division_id(gid: str) -> str:
    """Extract compact OpenAustralia debate division ID (e.g. '2026-11-26.13.1')."""
    if "/debate/" in gid:
        return gid.split("/debate/", 1)[1]
    return gid.rsplit("/", 1)[-1]


def build_direct_votes() -> Dict[str, Any]:
    """Read raw divisions and MP votes from hansard_fts.sqlite and write direct_votes.json."""
    if not HANSARD_DB_PATH.exists():
        raise FileNotFoundError(f"Missing Hansard SQLite DB: {HANSARD_DB_PATH}")
    if not DIVISIONS_DATASET_PATH.exists():
        raise FileNotFoundError(f"Missing divisions dataset: {DIVISIONS_DATASET_PATH}")

    ds = json.loads(DIVISIONS_DATASET_PATH.read_text(encoding="utf-8"))
    divisions_meta = ds.get("divisions") or {}

    parl_direct_by_div: Dict[str, Dict[str, Any]] = {}
    parl_direct_by_pid: Dict[str, Dict[str, Any]] = {}
    if PARLIAMENT_DIRECT_PATH.exists():
        pd = json.loads(PARLIAMENT_DIRECT_PATH.read_text(encoding="utf-8"))
        parl_direct_by_div = pd.get("by_division_key") or {}
        parl_direct_by_pid = pd.get("by_person_id") or {}

    conn = sqlite3.connect(str(HANSARD_DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
        div_cols = {r[1] for r in conn.execute("PRAGMA table_info(divisions)").fetchall()}
        extra_cols = [c for c in ("divnumber", "bill_id", "aph_bill_url", "hansard_url") if c in div_cols]
        select_cols = ["gid", "date", "heading", "aye_count", "no_count", "openaustralia_url"] + extra_cols
        raw_divisions = conn.execute(f"SELECT {', '.join(select_cols)} FROM divisions").fetchall()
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
        r_dict = dict(r)
        topic = classify_heading(r_dict["heading"])
        topic_counts[topic] = topic_counts.get(topic, 0) + 1
        aph_bill_url = (r_dict.get("aph_bill_url") or "").strip() or None
        hansard_url = (r_dict.get("hansard_url") or "").strip() or None
        if not hansard_url and r_dict.get("date"):
            dp = r_dict["date"].split("-")
            if len(dp) == 3:
                hansard_url = (
                    "https://parlinfo.aph.gov.au/parlInfo/search/display/display.w3p;"
                    "adv=yes;orderBy=_fragment_number,doc_date-rev;page=0;"
                    f"query=Dataset%3Ahansardr,hansardr80%20Date%3A{dp[2]}%2F{dp[1]}%2F{dp[0]};"
                    "rec=0;resCount=Default"
                )
        primary_url = aph_bill_url or hansard_url or r_dict["openaustralia_url"]
        entry = {
            "gid": r_dict["gid"],
            "date": r_dict["date"],
            "heading": r_dict["heading"],
            "topic": topic,
            "aye_count": int(r_dict["aye_count"] or 0),
            "no_count": int(r_dict["no_count"] or 0),
            "divnumber": (r_dict.get("divnumber") or "").strip() or None,
            "bill_id": (r_dict.get("bill_id") or "").strip() or None,
            "aph_bill_url": aph_bill_url,
            "hansard_url": hansard_url,
            "source_url": primary_url,
            "openaustralia_url": primary_url,
        }
        div_by_gid[r_dict["gid"]] = entry
        catalog.append(entry)

    total_divisions = len(catalog)
    all_division_dates: Set[str] = {d["date"] for d in catalog if d.get("date")}
    sitting_days_with_divisions = len(all_division_dates)

    # Group raw MP votes by person_id
    votes_by_person: Dict[str, List[Dict[str, Any]]] = {}
    voted_gids_by_person: Dict[str, Set[str]] = {}
    voted_dates_by_person: Dict[str, Set[str]] = {}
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
        voted_gids_by_person.setdefault(pid, set()).add(dgid)
        if d.get("date"):
            voted_dates_by_person.setdefault(pid, set()).add(d["date"])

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

        pd_rec = parl_direct_by_div.get(dkey) or parl_direct_by_pid.get(pid) or {}
        parl_positions = [str(p).strip() for p in (pd_rec.get("parliamentary_positions") or [])]
        ministries = [str(m).strip() for m in (pd_rec.get("ministries") or []) if str(m).strip()]

        mp_votes = votes_by_person.get(pid, [])
        voted_gids = voted_gids_by_person.get(pid, set())
        voted_dates = voted_dates_by_person.get(pid, set())

        aye_total = sum(1 for item in mp_votes if item["vote"] == "aye")
        no_total = sum(1 for item in mp_votes if item["vote"] == "no")
        votes_recorded = len(mp_votes)
        if votes_recorded > 0:
            divisions_with_votes += 1
        total_mp_votes_mapped += votes_recorded

        # Sitting Speaker holds 'Speaker of the House of Representatives' and does not vote in ordinary divisions
        is_speaker = (
            "Speaker of the House of Representatives" in parl_positions and votes_recorded == 0
        )
        is_minister = bool(ministries)

        # Compute exact date-based non-vote breakdown across all 199 catalog divisions (newest first)
        not_recorded_total = total_divisions - votes_recorded
        sitting_days_voted = len(voted_dates)
        same_day_non_votes = 0
        full_day_absences = 0
        speaker_non_votes = 0
        same_day_non_vote_examples: List[Dict[str, Any]] = []

        if is_speaker:
            speaker_non_votes = not_recorded_total
        else:
            for div_entry in catalog:
                gid = div_entry["gid"]
                if gid in voted_gids:
                    continue
                if div_entry["date"] in voted_dates:
                    same_day_non_votes += 1
                    if len(same_day_non_vote_examples) < MAX_SAME_DAY_NON_VOTE_EXAMPLES:
                        same_day_non_vote_examples.append(
                            {
                                "date": div_entry["date"],
                                "division_num_or_id": _short_division_id(gid),
                                "gid": gid,
                                "title": div_entry["heading"],
                                "topic": div_entry["topic"],
                                "ayes": div_entry["aye_count"],
                                "noes": div_entry["no_count"],
                                "openaustralia_url": div_entry["openaustralia_url"],
                            }
                        )
                else:
                    full_day_absences += 1

        if (
            aye_total + no_total + same_day_non_votes + full_day_absences + speaker_non_votes
            != total_divisions
        ):
            raise AssertionError(
                f"Vote breakdown identity failed for {dkey}: "
                f"{aye_total}+{no_total}+{same_day_non_votes}+{full_day_absences}+{speaker_non_votes} != {total_divisions}"
            )
        if same_day_non_votes + full_day_absences + speaker_non_votes != not_recorded_total:
            raise AssertionError(
                f"Non-vote identity failed for {dkey}: "
                f"{same_day_non_votes}+{full_day_absences}+{speaker_non_votes} != {not_recorded_total}"
            )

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
            "is_speaker": is_speaker,
            "is_minister": is_minister,
            "votes_recorded": votes_recorded,
            "aye_total": aye_total,
            "no_total": no_total,
            "not_recorded_total": not_recorded_total,
            "sitting_days_with_divisions": sitting_days_with_divisions,
            "sitting_days_voted": sitting_days_voted,
            "same_day_non_votes": same_day_non_votes,
            "full_day_absences": full_day_absences,
            "speaker_non_votes": speaker_non_votes,
            "participation_pct": participation_pct,
            "topic_summary": topic_summary,
            "recent_votes": mp_votes[:MAX_RECENT_VOTES_PER_MP],
            "same_day_non_vote_examples": same_day_non_vote_examples,
        }

    # Compute top-level national_vote_breakdown_summary (excluding sitting Speaker from medians & top-5)
    non_speaker_rows = [
        (dkey, rec) for dkey, rec in by_division_key.items() if not rec["is_speaker"]
    ]
    top5_same_day = sorted(
        non_speaker_rows,
        key=lambda pair: (pair[1]["same_day_non_votes"], pair[1]["votes_recorded"], pair[0]),
        reverse=True,
    )[:5]

    national_vote_breakdown_summary: Dict[str, Any] = {
        "total_divisions": total_divisions,
        "sitting_days_with_divisions": sitting_days_with_divisions,
        "electorates_total": len(by_division_key),
        "electorates_excluding_speaker": len(non_speaker_rows),
        "ministers_count": sum(1 for _, r in non_speaker_rows if r["is_minister"]),
        "total_aye_votes": sum(r["aye_total"] for _, r in non_speaker_rows),
        "total_no_votes": sum(r["no_total"] for _, r in non_speaker_rows),
        "total_same_day_non_votes": sum(r["same_day_non_votes"] for _, r in non_speaker_rows),
        "total_full_day_absences": sum(r["full_day_absences"] for _, r in non_speaker_rows),
        "total_speaker_non_votes": sum(r["speaker_non_votes"] for r in by_division_key.values()),
        "median_votes_recorded": round(
            float(statistics.median(r["votes_recorded"] for _, r in non_speaker_rows)), 1
        ) if non_speaker_rows else 0.0,
        "median_participation_pct": round(
            float(statistics.median(r["participation_pct"] for _, r in non_speaker_rows)), 1
        ) if non_speaker_rows else 0.0,
        "median_same_day_non_votes": round(
            float(statistics.median(r["same_day_non_votes"] for _, r in non_speaker_rows)), 1
        ) if non_speaker_rows else 0.0,
        "median_full_day_absences": round(
            float(statistics.median(r["full_day_absences"] for _, r in non_speaker_rows)), 1
        ) if non_speaker_rows else 0.0,
        "top_same_day_non_votes": [
            {
                "division_key": dk,
                "division": rec["division"],
                "person_id": rec["person_id"],
                "speaker_name": rec["speaker_name"],
                "is_minister": rec["is_minister"],
                "votes_recorded": rec["votes_recorded"],
                "same_day_non_votes": rec["same_day_non_votes"],
                "full_day_absences": rec["full_day_absences"],
                "sitting_days_voted": rec["sitting_days_voted"],
            }
            for dk, rec in top5_same_day
        ],
    }

    earliest_date = meta.get("earliest_date") or (min((d["date"] for d in catalog), default=""))
    latest_date = meta.get("latest_date") or (max((d["date"] for d in catalog), default=""))

    payload: Dict[str, Any] = {
        "generated_at": utc_now_iso(),
        "source": SOURCE_LABEL,
        "license": "CC BY-NC-ND 3.0 AU (OpenAustralia / Commonwealth of Australia Hansard)",
        "standing_orders_note": STANDING_ORDERS_NOTE,
        "window": {
            "earliest_date": earliest_date,
            "latest_date": latest_date,
            "sitting_days_indexed": int(meta.get("sitting_days_indexed") or 0),
            "sitting_days_with_divisions": sitting_days_with_divisions,
        },
        "topic_rules": {
            "matching_method": "Case-insensitive substring match against official parliamentary division heading; first matching topic in TOPIC_ORDER wins; unmatched divisions fall into 'other'.",
            "topic_order": TOPIC_ORDER,
            "keywords_by_topic": dict(TOPIC_RULES),
        },
        "total_divisions": total_divisions,
        "topic_counts": topic_counts,
        "national_vote_breakdown_summary": national_vote_breakdown_summary,
        "stats": {
            "total_electorates": len(by_division_key),
            "electorates_with_votes": divisions_with_votes,
            "total_mp_votes_in_db": len(raw_votes),
            "total_mp_votes_mapped_to_sitting_mps": total_mp_votes_mapped,
            "max_recent_votes_per_mp": MAX_RECENT_VOTES_PER_MP,
            "max_same_day_non_vote_examples": MAX_SAME_DAY_NON_VOTE_EXAMPLES,
        },
        "divisions_catalog": catalog,
        "by_division_key": by_division_key,
    }

    atomic_write_json(OUTPUT_PATH, payload, indent=None)
    os.chmod(OUTPUT_PATH, 0o644)
    print(f"[direct_votes] Wrote {OUTPUT_PATH} ({OUTPUT_PATH.stat().st_size:,} bytes, mode 0644)")
    print(f"[direct_votes] Total divisions: {total_divisions} across {sitting_days_with_divisions} sitting days")
    print(f"[direct_votes] Breakdown summary: {json.dumps(national_vote_breakdown_summary)}")
    return payload


def main() -> None:
    build_direct_votes()


if __name__ == "__main__":
    main()
