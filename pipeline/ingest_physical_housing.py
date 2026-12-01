#!/usr/bin/env python3
"""
Baseline Abundance — Direct ABS Census Physical Housing Ingestion Pipeline

Ingests keyless, CC BY 4.0 Census 2021 Commonwealth Electoral Division (CED)
tables directly from the Australian Bureau of Statistics Data API:
  - C21_G37_CED: Tenure and Landlord Type by Dwelling Structure (total occupied
    private dwellings, rented dwellings, State/Territory & community housing)
  - C21_G40_CED: Weekly Rent Ranges by Landlord Type (high-rent household share)
  - C21_G38_CED: Monthly Mortgage Repayments by Dwelling Structure (high-mortgage
    repayment household share)

Joins cleanly to all 150 ASGS 2025 divisions in `data/processed/divisions_dataset.json`
via `pipeline.common.norm_name()`. Brand-new 2025 divisions absent from 2021 Census
CED boundaries (e.g. Bullwinkel WA) are flagged `census_2021_available: false`
with null metrics rather than inventing numbers.

Outputs:
  - data/processed/physical_housing.json
Cache:
  - data/cache/physical_housing/C21_G37_CED.csv
  - data/cache/physical_housing/C21_G38_CED.csv
  - data/cache/physical_housing/C21_G40_CED.csv
"""

from __future__ import annotations

import csv
import io
import json
import statistics
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR.parent) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR.parent))

from pipeline.common import (
    CACHE_DIR,
    PROCESSED_DIR,
    atomic_write_json,
    fetch_cached_bytes,
    norm_name,
    utc_now_iso,
)

ABS_DATASETS = {
    "C21_G37_CED": "https://data.api.abs.gov.au/rest/data/ABS,C21_G37_CED,1.0.0/all",
    "C21_G38_CED": "https://data.api.abs.gov.au/rest/data/ABS,C21_G38_CED,1.0.0/all",
    "C21_G40_CED": "https://data.api.abs.gov.au/rest/data/ABS,C21_G40_CED,1.0.0/all",
}

SDMX_CSV_HEADERS = {
    "Accept": "application/vnd.sdmx.data+csv;labels=both",
}

# Weekly rent brackets in C21_G40_CED:
# 10=$550-$649, 11=$650-$749, 12=$750-$849, 13=$850-$949, 14=$950 and over
HIGH_RENT_CODES = {"10", "11", "12", "13", "14"}
HIGH_RENT_THRESHOLD = "$550+/week"

# Monthly mortgage repayment brackets in C21_G38_CED:
# 10=$3,000-$3,999, 11=$4,000 and over
HIGH_MORTGAGE_CODES = {"10", "11"}
HIGH_MORTGAGE_THRESHOLD = "$3,000+/month"


def split_code_label(value: str) -> Tuple[str, str]:
    """Split an SDMX `code: label` field into `(code, label)`."""
    if not value:
        return "", ""
    if ": " in value:
        code, label = value.split(": ", 1)
        return code.strip(), label.strip()
    s = value.strip()
    return s, s


def find_column(fieldnames: List[str], prefix: str) -> str:
    """Locate an SDMX CSV column starting with `prefix` (handles labeled headers)."""
    for col in fieldnames:
        if col == prefix or col.startswith(f"{prefix}:"):
            return col
    raise KeyError(f"Column '{prefix}' not found in CSV headers: {fieldnames}")


def parse_int(val: Any) -> int:
    """Parse an ABS integer observation value safely."""
    if val is None or val == "":
        return 0
    return int(round(float(val)))


def pct(num: int, den: int) -> Optional[float]:
    """Compute a percentage rounded to 2 decimal places, or None when denominator <= 0."""
    if den <= 0:
        return None
    return round((num / den) * 100.0, 2)


def fetch_abs_csv_rows(dataset_id: str, force: bool = False) -> Tuple[List[str], List[Dict[str, str]]]:
    """Fetch (or read cached) ABS SDMX CSV dataset and return `(fieldnames, rows)`."""
    cache_path = CACHE_DIR / "physical_housing" / f"{dataset_id}.csv"
    url = ABS_DATASETS[dataset_id]
    print(f"[abs] Loading {dataset_id} ({'force refresh' if force else 'cached if present'})...")
    raw = fetch_cached_bytes(
        url,
        cache_path,
        force=force,
        timeout=90,
        retries=3,
        headers=SDMX_CSV_HEADERS,
    )
    text = raw.decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    fieldnames = list(reader.fieldnames or [])
    rows = list(reader)
    print(f"[abs]   {dataset_id}: {len(rows):,} rows ({len(raw) / 1024:.1f} KB)")
    return fieldnames, rows


def parse_g37_tenure(fieldnames: List[str], rows: List[Dict[str, str]]) -> Dict[str, Dict[str, Any]]:
    """Parse C21_G37_CED (Tenure & Landlord Type) keyed by normalized CED name."""
    col_ten = find_column(fieldnames, "TENLLD")
    col_strd = find_column(fieldnames, "STRD")
    col_region = find_column(fieldnames, "REGION")
    col_val = find_column(fieldnames, "OBS_VALUE")

    out: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        strd_code, _ = split_code_label(row.get(col_strd, ""))
        if strd_code != "_T":
            continue
        ced_code, ced_name = split_code_label(row.get(col_region, ""))
        key = norm_name(ced_name)
        if not key:
            continue
        ten_code, _ = split_code_label(row.get(col_ten, ""))
        val = parse_int(row.get(col_val))

        rec = out.setdefault(
            key,
            {
                "ced_code_2021": ced_code,
                "ced_name_2021": ced_name,
                "total_dwellings": 0,
                "owned_outright_dwellings": 0,
                "mortgaged_dwellings": 0,
                "rented_dwellings": 0,
                "state_housing_dwellings": 0,
                "community_housing_dwellings": 0,
                "tenure_not_stated": 0,
            },
        )
        if ten_code == "_T":
            rec["total_dwellings"] = val
        elif ten_code == "1":
            rec["owned_outright_dwellings"] = val
        elif ten_code == "2":
            rec["mortgaged_dwellings"] = val
        elif ten_code == "R_T":
            rec["rented_dwellings"] = val
        elif ten_code == "4":
            rec["state_housing_dwellings"] = val
        elif ten_code == "5":
            rec["community_housing_dwellings"] = val
        elif ten_code == "_N":
            rec["tenure_not_stated"] = val

    return out


def parse_g40_rent(fieldnames: List[str], rows: List[Dict[str, str]]) -> Dict[str, Dict[str, int]]:
    """Parse C21_G40_CED (Weekly Rent Ranges by Landlord Type) keyed by normalized CED name."""
    col_rnt = find_column(fieldnames, "RNTRD")
    col_lld = find_column(fieldnames, "LLDD")
    col_region = find_column(fieldnames, "REGION")
    col_val = find_column(fieldnames, "OBS_VALUE")

    out: Dict[str, Dict[str, int]] = {}
    for row in rows:
        _, ced_name = split_code_label(row.get(col_region, ""))
        key = norm_name(ced_name)
        if not key:
            continue
        lld_code, _ = split_code_label(row.get(col_lld, ""))
        rnt_code, _ = split_code_label(row.get(col_rnt, ""))
        val = parse_int(row.get(col_val))

        rec = out.setdefault(
            key,
            {
                "rent_total": 0,
                "rent_not_stated": 0,
                "high_rent_dwellings": 0,
                "g40_state_housing": 0,
                "g40_community_housing": 0,
            },
        )
        if lld_code == "_T":
            if rnt_code == "_T":
                rec["rent_total"] = val
            elif rnt_code == "_N":
                rec["rent_not_stated"] = val
            elif rnt_code in HIGH_RENT_CODES:
                rec["high_rent_dwellings"] += val
        elif rnt_code == "_T":
            if lld_code == "2":
                rec["g40_state_housing"] = val
            elif lld_code == "3":
                rec["g40_community_housing"] = val

    return out


def parse_g38_mortgage(fieldnames: List[str], rows: List[Dict[str, str]]) -> Dict[str, Dict[str, int]]:
    """Parse C21_G38_CED (Monthly Mortgage Repayments) keyed by normalized CED name."""
    col_mre = find_column(fieldnames, "MRERD")
    col_strd = find_column(fieldnames, "STRD")
    col_region = find_column(fieldnames, "REGION")
    col_val = find_column(fieldnames, "OBS_VALUE")

    out: Dict[str, Dict[str, int]] = {}
    for row in rows:
        strd_code, _ = split_code_label(row.get(col_strd, ""))
        if strd_code != "_T":
            continue
        _, ced_name = split_code_label(row.get(col_region, ""))
        key = norm_name(ced_name)
        if not key:
            continue
        mre_code, _ = split_code_label(row.get(col_mre, ""))
        val = parse_int(row.get(col_val))

        rec = out.setdefault(
            key,
            {
                "mortgaged_total": 0,
                "mortgage_not_stated": 0,
                "high_mortgage_dwellings": 0,
            },
        )
        if mre_code == "_T":
            rec["mortgaged_total"] = val
        elif mre_code == "_N":
            rec["mortgage_not_stated"] = val
        elif mre_code in HIGH_MORTGAGE_CODES:
            rec["high_mortgage_dwellings"] += val

    return out


def build_physical_housing(force: bool = False) -> Dict[str, Any]:
    """Ingest ABS Census CED housing tables and write `data/processed/physical_housing.json`."""
    divisions_path = PROCESSED_DIR / "divisions_dataset.json"
    if not divisions_path.exists():
        raise FileNotFoundError(f"Missing baseline divisions dataset at {divisions_path}")
    divisions_doc = json.loads(divisions_path.read_text(encoding="utf-8"))
    divisions: Dict[str, Dict[str, Any]] = divisions_doc.get("divisions", {})

    g37_fields, g37_rows = fetch_abs_csv_rows("C21_G37_CED", force=force)
    g40_fields, g40_rows = fetch_abs_csv_rows("C21_G40_CED", force=force)
    g38_fields, g38_rows = fetch_abs_csv_rows("C21_G38_CED", force=force)

    tenure_by_key = parse_g37_tenure(g37_fields, g37_rows)
    rent_by_key = parse_g40_rent(g40_fields, g40_rows)
    mortgage_by_key = parse_g38_mortgage(g38_fields, g38_rows)

    by_division_key: Dict[str, Dict[str, Any]] = {}
    matched_count = 0
    missing_divisions: List[str] = []

    nat_total_dwellings = 0
    nat_rented_dwellings = 0
    nat_rent_stated = 0
    nat_social_housing = 0
    nat_state_housing = 0
    nat_community_housing = 0
    nat_high_rent = 0
    nat_mortgaged = 0
    nat_mortgage_stated = 0
    nat_high_mortgage = 0

    rented_pcts: List[float] = []
    social_pcts: List[float] = []
    high_rent_pcts: List[float] = []
    high_mortgage_pcts: List[float] = []

    for div_key in sorted(divisions.keys()):
        div_meta = divisions[div_key]
        div_name = div_meta.get("division") or div_key
        t_rec = tenure_by_key.get(div_key)
        r_rec = rent_by_key.get(div_key)
        m_rec = mortgage_by_key.get(div_key)

        if not t_rec or not r_rec or not m_rec:
            missing_divisions.append(div_name)
            by_division_key[div_key] = {
                "division": div_name,
                "ced_code_2021": None,
                "census_2021_available": False,
                "total_dwellings": None,
                "owned_outright_dwellings": None,
                "rented_dwellings": None,
                "rented_pct": None,
                "social_housing_dwellings": None,
                "state_housing_dwellings": None,
                "community_housing_dwellings": None,
                "social_housing_pct": None,
                "high_rent_dwellings": None,
                "high_rent_pct": None,
                "high_rent_threshold": HIGH_RENT_THRESHOLD,
                "mortgaged_dwellings": None,
                "high_mortgage_dwellings": None,
                "high_mortgage_pct": None,
                "high_mortgage_threshold": HIGH_MORTGAGE_THRESHOLD,
            }
            continue

        matched_count += 1
        total_dwellings = t_rec["total_dwellings"]
        owned_outright = t_rec["owned_outright_dwellings"]
        rented_dwellings = t_rec["rented_dwellings"] or r_rec["rent_total"]
        state_housing = t_rec["state_housing_dwellings"] or r_rec["g40_state_housing"]
        community_housing = t_rec["community_housing_dwellings"] or r_rec["g40_community_housing"]
        social_housing = state_housing + community_housing

        rent_stated = max(0, r_rec["rent_total"] - r_rec["rent_not_stated"])
        high_rent_dwellings = r_rec["high_rent_dwellings"]

        mortgaged_dwellings = t_rec["mortgaged_dwellings"] or m_rec["mortgaged_total"]
        mortgage_stated = max(0, m_rec["mortgaged_total"] - m_rec["mortgage_not_stated"])
        high_mortgage_dwellings = m_rec["high_mortgage_dwellings"]

        r_pct = pct(rented_dwellings, total_dwellings)
        s_pct = pct(social_housing, total_dwellings)
        hr_pct = pct(high_rent_dwellings, rent_stated)
        hm_pct = pct(high_mortgage_dwellings, mortgage_stated)

        nat_total_dwellings += total_dwellings
        nat_rented_dwellings += rented_dwellings
        nat_rent_stated += rent_stated
        nat_social_housing += social_housing
        nat_state_housing += state_housing
        nat_community_housing += community_housing
        nat_high_rent += high_rent_dwellings
        nat_mortgaged += mortgaged_dwellings
        nat_mortgage_stated += mortgage_stated
        nat_high_mortgage += high_mortgage_dwellings

        if r_pct is not None:
            rented_pcts.append(r_pct)
        if s_pct is not None:
            social_pcts.append(s_pct)
        if hr_pct is not None:
            high_rent_pcts.append(hr_pct)
        if hm_pct is not None:
            high_mortgage_pcts.append(hm_pct)

        by_division_key[div_key] = {
            "division": div_name,
            "ced_code_2021": t_rec["ced_code_2021"],
            "census_2021_available": True,
            "total_dwellings": total_dwellings,
            "owned_outright_dwellings": owned_outright,
            "rented_dwellings": rented_dwellings,
            "rented_pct": r_pct,
            "social_housing_dwellings": social_housing,
            "state_housing_dwellings": state_housing,
            "community_housing_dwellings": community_housing,
            "social_housing_pct": s_pct,
            "high_rent_dwellings": high_rent_dwellings,
            "high_rent_pct": hr_pct,
            "high_rent_threshold": HIGH_RENT_THRESHOLD,
            "mortgaged_dwellings": mortgaged_dwellings,
            "high_mortgage_dwellings": high_mortgage_dwellings,
            "high_mortgage_pct": hm_pct,
            "high_mortgage_threshold": HIGH_MORTGAGE_THRESHOLD,
        }

    output = {
        "generated_at": utc_now_iso(),
        "source": (
            "Australian Bureau of Statistics — 2021 Census of Population and Housing "
            "(ABS Data API: C21_G37_CED, C21_G38_CED, C21_G40_CED)"
        ),
        "source_urls": {
            "abs_data_api_guide": "https://www.abs.gov.au/about/data-services/application-programming-interfaces-apis/data-api-user-guide",
            "C21_G37_CED": ABS_DATASETS["C21_G37_CED"],
            "C21_G38_CED": ABS_DATASETS["C21_G38_CED"],
            "C21_G40_CED": ABS_DATASETS["C21_G40_CED"],
        },
        "license": "CC BY 4.0 — Australian Bureau of Statistics",
        "methodology_note": (
            "Directly ingested from ABS 2021 Census Commonwealth Electoral Division (CED) tables via "
            "data.api.abs.gov.au (no interpolation or modelling). "
            "`total_dwellings`, `rented_dwellings`, and `social_housing_dwellings` (State/Territory housing "
            "authority + Community housing provider) come from C21_G37_CED (STRD=_T occupied private dwellings); "
            "`rented_pct` and `social_housing_pct` are shares of `total_dwellings`. "
            "`high_rent_pct` is the share of renting households with stated weekly rent (excluding Census "
            "'Not stated') paying $550+/week from C21_G40_CED (RNTRD codes 10-14, LLDD=_T). "
            "`high_mortgage_pct` is the share of mortgaged households with stated monthly repayments (excluding "
            "'Not stated') paying $3,000+/month from C21_G38_CED (MRERD codes 10-11, STRD=_T). "
            "Divisions created in the 2024-25 AEC redistribution that did not exist in the 2021 Census CED "
            "geography (Bullwinkel WA) are flagged `census_2021_available: false` with null values rather than "
            "synthesising estimates."
        ),
        "national_summary": {
            "divisions_total": len(divisions),
            "divisions_with_census_2021": matched_count,
            "divisions_missing_census_2021": len(missing_divisions),
            "missing_divisions": missing_divisions,
            "total_dwellings": nat_total_dwellings,
            "rented_dwellings": nat_rented_dwellings,
            "rented_pct": pct(nat_rented_dwellings, nat_total_dwellings),
            "social_housing_dwellings": nat_social_housing,
            "state_housing_dwellings": nat_state_housing,
            "community_housing_dwellings": nat_community_housing,
            "social_housing_pct": pct(nat_social_housing, nat_total_dwellings),
            "high_rent_dwellings": nat_high_rent,
            "high_rent_pct": pct(nat_high_rent, nat_rent_stated),
            "high_rent_threshold": HIGH_RENT_THRESHOLD,
            "mortgaged_dwellings": nat_mortgaged,
            "high_mortgage_dwellings": nat_high_mortgage,
            "high_mortgage_pct": pct(nat_high_mortgage, nat_mortgage_stated),
            "high_mortgage_threshold": HIGH_MORTGAGE_THRESHOLD,
            "medians": {
                "rented_pct": round(statistics.median(rented_pcts), 2) if rented_pcts else None,
                "social_housing_pct": round(statistics.median(social_pcts), 2) if social_pcts else None,
                "high_rent_pct": round(statistics.median(high_rent_pcts), 2) if high_rent_pcts else None,
                "high_mortgage_pct": round(statistics.median(high_mortgage_pcts), 2) if high_mortgage_pcts else None,
            },
        },
        "by_division_key": by_division_key,
    }

    out_path = PROCESSED_DIR / "physical_housing.json"
    atomic_write_json(out_path, output, indent=2)
    print(
        f"[done] Wrote {out_path} ({out_path.stat().st_size / 1024:.1f} KB) — "
        f"{matched_count}/{len(divisions)} divisions matched (missing: {missing_divisions})"
    )
    return output


if __name__ == "__main__":
    force_flag = "--force" in sys.argv
    build_physical_housing(force=force_flag)
