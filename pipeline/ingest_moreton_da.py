#!/usr/bin/env python3
"""Ingest Development Applications directly from Moreton Bay City Council's public API.

Clean Python implementation modeled on:
  https://github.com/planningalerts-scrapers/moreton_bay_qld

Queries Moreton Bay City Council's public DA Tracker search API directly:
  https://api.moretonbay.qld.gov.au/mplu/da/search/advanced

Classifies applications into civic/abundance categories, preserves direct official
Moreton Bay DA Tracker links, and combines all three money & DA feeds (AEC,
AusTender, Moreton Bay Direct DAs) into `data/processed/money_and_da.json`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    PROCESSED_DIR,
    atomic_write_json,
    fetch_cached_json,
    get_cache_path,
    utc_now_iso,
)

MORETON_API_URL = "https://api.moretonbay.qld.gov.au/mplu/da/search/advanced"
MORETON_TRACKER_URL_PREFIX = "https://www.moretonbay.qld.gov.au/Services/Building-Development/DA-Tracker/"
MORETON_SCRAPER_REF = "https://github.com/planningalerts-scrapers/moreton_bay_qld"
MORETON_LICENSE = "Moreton Bay City Council Public DA Tracker API (open public register)"

CACHE_DIR = get_cache_path("money")
PARSED_CACHE_PATH = CACHE_DIR / "moreton_da_parsed.json"
AEC_PARSED_CACHE_PATH = CACHE_DIR / "aec_parsed.json"
AUSTENDER_PARSED_CACHE_PATH = CACHE_DIR / "austender_parsed.json"
COMBINED_OUTPUT_PATH = PROCESSED_DIR / "money_and_da.json"

CATEGORY_ORDER = (
    "Secondary / Modular Dwelling",
    "Housing & Residential",
    "Subdivision & Land Reconfig",
    "Energy, Water & Infrastructure",
    "Commercial & Industrial",
    "Other",
)

# Ordered classification rules: first match wins.
CATEGORY_RULES: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    (
        "Secondary / Modular Dwelling",
        (
            "secondary dwelling",
            "granny flat",
            "auxiliary unit",
            "modular",
            "relocatable",
            "tiny home",
            "dual occupancy",
            "ancillary dwelling",
        ),
    ),
    (
        "Subdivision & Land Reconfig",
        (
            "reconfiguring a lot",
            "reconfigure a lot",
            "reconfiguration of a lot",
            "subdivision",
            "boundary realignment",
            "community title",
            "access easement",
            "lot into",
            "lots into",
        ),
    ),
    (
        "Energy, Water & Infrastructure",
        (
            "solar",
            "battery",
            "renewable",
            "substation",
            "electrical reticulation",
            "electricity",
            "roadwork",
            "road works",
            "earthwork",
            "stormwater",
            "drainage",
            "sewer",
            "water supply",
            "telecommunication",
            "utility",
            "infrastructure",
            "bridge",
            "culvert",
            "transport",
            "pump station",
        ),
    ),
    (
        "Commercial & Industrial",
        (
            "warehouse",
            "industrial",
            "commercial",
            "retail",
            "shop",
            "office",
            "food and drink",
            "service station",
            "childcare",
            "child care",
            "medical",
            "showroom",
            "hotel",
            "motel",
            "sales office",
            "carpark",
            "car park",
            "storage",
            "manufacturing",
            "business",
            "hardware",
            "bulk goods",
            "veterinary",
            "health care",
        ),
    ),
    (
        "Housing & Residential",
        (
            "dwelling house",
            "multiple dwelling",
            "residential",
            "townhouse",
            "apartment",
            "rooming accommodation",
            "retirement",
            "domestic outbuilding",
            "building works - domestic",
            "domestic",
            "shed",
            "carport",
            "patio",
            "swimming pool",
            "verandah",
            "deck",
            "garage",
            "home based business",
            "caretaking",
        ),
    ),
)

POSTCODE_RE = re.compile(r"\bQLD\s+(\d{4})\b", re.IGNORECASE)
SUBURB_RE = re.compile(r"\b([A-Z][A-Z\s'-]{2,}?)\s+QLD\s+\d{4}\b")


def classify_da(description: str) -> str:
    """Classify a Moreton Bay DA description into one of six standard categories."""
    low = " ".join((description or "").lower().split())
    if not low:
        return "Other"
    for category, keywords in CATEGORY_RULES:
        if any(kw in low for kw in keywords):
            return category
    return "Other"


def _clean_text(raw: Any) -> str:
    return " ".join(str(raw or "").split())


def _extract_suburb_postcode(address: str) -> Tuple[str, str]:
    postcode = ""
    suburb = ""
    pm = POSTCODE_RE.search(address)
    if pm:
        postcode = pm.group(1)
    sm = SUBURB_RE.search(address)
    if sm:
        # Take trailing uppercase suburb words after street type if possible
        candidate = sm.group(1).strip()
        # Often address has mixed case street name then UPPERCASE SUBURB
        upper_tokens = []
        for tok in reversed(candidate.split()):
            if tok.isupper() and len(tok) >= 2:
                upper_tokens.append(tok)
            else:
                break
        if upper_tokens:
            suburb = " ".join(reversed(upper_tokens)).title()
        else:
            suburb = candidate.title()
    return suburb, postcode


def parse_moreton_applications(raw_items: Any) -> List[Dict[str, Any]]:
    """Normalize and classify Moreton Bay DA API records."""
    if isinstance(raw_items, dict):
        items = raw_items.get("applications") or raw_items.get("results") or raw_items.get("data") or []
    elif isinstance(raw_items, list):
        items = raw_items
    else:
        items = []

    seen_ids = set()
    parsed: List[Dict[str, Any]] = []

    for item in items:
        if not isinstance(item, dict):
            continue
        app_id = item.get("applicationId")
        council_ref = _clean_text(item.get("fileId") or item.get("councilReference") or app_id)
        dedupe_key = str(app_id or council_ref)
        if not dedupe_key or dedupe_key in seen_ids:
            continue
        seen_ids.add(dedupe_key)

        address = _clean_text(item.get("primaryPropertyAddress") or item.get("siteName"))
        description = _clean_text(item.get("description") or item.get("formattedTitle"))
        lodged_raw = _clean_text(item.get("lodgedDate"))
        lodged_date = lodged_raw[:10] if len(lodged_raw) >= 10 else lodged_raw

        status = _clean_text(
            item.get("status")
            or item.get("decision")
            or item.get("applicationStatus")
            or item.get("decisionType")
            or ""
        )
        app_type = _clean_text(item.get("applicationType"))
        suburb, postcode = _extract_suburb_postcode(address)
        category = classify_da(description)

        if app_id is not None and str(app_id).strip():
            info_url = f"{MORETON_TRACKER_URL_PREFIX}{str(app_id).strip()}"
        else:
            info_url = MORETON_TRACKER_URL_PREFIX.rstrip("/")

        parsed.append(
            {
                "application_id": str(app_id) if app_id is not None else "",
                "council_reference": council_ref,
                "address": address,
                "suburb": suburb,
                "postcode": postcode,
                "description": description,
                "application_type": app_type,
                "lodged_date": lodged_date,
                "status": status or None,
                "category": category,
                "info_url": info_url,
            }
        )

    parsed.sort(key=lambda x: (x["lodged_date"], x["council_reference"]), reverse=True)
    return parsed


def run(days: int = 28, force: bool = False, end_date: Optional[date] = None) -> Dict[str, Any]:
    """Query Moreton Bay City Council's public DA API and classify applications."""
    end_d = end_date or date.today()
    start_d = end_d - timedelta(days=days)
    start_s = start_d.isoformat()
    end_s = end_d.isoformat()

    params = urllib.parse.urlencode(
        {
            "searchType": "advanced",
            "propertyType": "address",
            "dateRange": "custom",
            "start": start_s,
            "end": end_s,
        }
    )
    url = f"{MORETON_API_URL}?{params}"
    raw_cache = CACHE_DIR / f"moreton_da_{start_s}_{end_s}.json"

    raw_data = fetch_cached_json(
        url,
        raw_cache,
        force=force,
        max_age_seconds=86400,
        timeout=45,
        retries=3,
        headers={"Accept": "application/json"},
    )

    applications = parse_moreton_applications(raw_data)
    counts = Counter(app["category"] for app in applications)
    category_counts = {cat: counts.get(cat, 0) for cat in CATEGORY_ORDER}

    moreton_obj = {
        "source": "Moreton Bay City Council Public DA Tracker API (direct)",
        "source_url": MORETON_TRACKER_URL_PREFIX.rstrip("/"),
        "api_url": MORETON_API_URL,
        "scraper_reference": MORETON_SCRAPER_REF,
        "license": MORETON_LICENSE,
        "window": {
            "start_date": start_s,
            "end_date": end_s,
            "days": days,
        },
        "count": len(applications),
        "category_counts": category_counts,
        "applications": applications,
    }

    payload = {
        "generated_at": utc_now_iso(),
        "moreton_bay_direct_das": moreton_obj,
    }
    atomic_write_json(PARSED_CACHE_PATH, payload, indent=2)
    return payload


def combine_money_and_da(output_path: Path = COMBINED_OUTPUT_PATH) -> Dict[str, Any]:
    """Combine AEC, AusTender, and Moreton Bay Direct DA caches into `money_and_da.json`."""
    aec_payload = json.loads(AEC_PARSED_CACHE_PATH.read_text(encoding="utf-8")) if AEC_PARSED_CACHE_PATH.exists() else {}
    au_payload = (
        json.loads(AUSTENDER_PARSED_CACHE_PATH.read_text(encoding="utf-8")) if AUSTENDER_PARSED_CACHE_PATH.exists() else {}
    )
    mb_payload = json.loads(PARSED_CACHE_PATH.read_text(encoding="utf-8")) if PARSED_CACHE_PATH.exists() else {}

    aec = aec_payload.get("aec") or {}
    austender = au_payload.get("austender") or {}
    moreton = mb_payload.get("moreton_bay_direct_das") or {}

    combined = {
        "generated_at": utc_now_iso(),
        "sources": [
            {
                "id": "aec_transparency",
                "name": "Australian Electoral Commission (AEC) Transparency Register",
                "url": "https://transparency.aec.gov.au/",
                "download_url": "https://transparency.aec.gov.au/Download/AllAnnualData",
                "license": "CC BY 4.0",
            },
            {
                "id": "austender_ocds",
                "name": "Department of Finance AusTender OCDS REST API",
                "url": "https://www.tenders.gov.au/",
                "api_url": "https://api.tenders.gov.au/ocds/findByDates/contractPublished",
                "license": "CC BY 4.0",
            },
            {
                "id": "moreton_bay_da_api",
                "name": "Moreton Bay City Council Public DA Tracker API",
                "url": "https://www.moretonbay.qld.gov.au/Services/Building-Development/DA-Tracker",
                "api_url": MORETON_API_URL,
                "scraper_reference": MORETON_SCRAPER_REF,
                "license": "Public Council Register",
            },
        ],
        "aec": aec,
        "austender": austender,
        "moreton_bay_direct_das": moreton,
    }
    atomic_write_json(output_path, combined, indent=2)
    return combined


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest Moreton Bay DAs directly and build money_and_da.json.")
    parser.add_argument("--days", type=int, default=28, help="Days back to query (default: 28).")
    parser.add_argument("--force", action="store_true", help="Ignore cached Moreton Bay DA JSON.")
    parser.add_argument(
        "--no-combine",
        action="store_true",
        help="Do not automatically write combined data/processed/money_and_da.json.",
    )
    args = parser.parse_args()

    result = run(days=args.days, force=args.force)
    mb = result["moreton_bay_direct_das"]
    print(
        f"[MoretonBay] Window {mb['window']['start_date']} -> {mb['window']['end_date']}: "
        f"{mb['count']} applications"
    )
    for cat, cnt in mb["category_counts"].items():
        print(f"  - {cat:32s}: {cnt}")

    if not args.no_combine:
        combined = combine_money_and_da()
        print(
            f"[Combined] Wrote {COMBINED_OUTPUT_PATH} "
            f"(AEC parties={len((combined.get('aec') or {}).get('by_party', {}))}, "
            f"AusTender contracts={(combined.get('austender') or {}).get('summary', {}).get('total_contracts', 0)}, "
            f"Moreton DAs={(combined.get('moreton_bay_direct_das') or {}).get('count', 0)})"
        )


if __name__ == "__main__":
    main()
