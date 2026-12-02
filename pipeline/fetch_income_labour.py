#!/usr/bin/env python3
"""Ingest FY 2023-24 ATO Individual Income & Negative Gearing, DEWR SALM SA2
Unemployment (June Quarter 2026), and DSS JobSeeker/Concession Cross-Metrics
for all 150 Australian federal electoral divisions (ASGS 2025).

Keyless HTTP 200 Official Sources:
  1. ATO Taxation Statistics 2023–24 — Individuals Table 25 & Table 6B (CC BY 2.5 AU)
     mapped from ~2,566 postcodes onto all 150 CEDs via `poa_to_ced2025_weights.json`.
  2. DEWR / Jobs and Skills Australia — Small Area Labour Markets (SALM) Smoothed SA2
     Datafiles (ASGS 2021, June Quarter 2026 CSV, CC BY 4.0) mapped onto all 150 CEDs
     via `sa2_to_ced2025_weights.json`.
  3. DSS Payments by Commonwealth Electoral Division (`2024-12` to `2026-09`, CC BY 2.5 AU)
     cross-joined with SALM labour force/unemployment and ABS SEIFA URP population.

Outputs:
  - Cache:  data/cache/income_labour/*
  - Output: data/processed/income_and_labour.json
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import statistics
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    CACHE_DIR,
    PROCESSED_DIR,
    atomic_write_json,
    fetch_cached_bytes,
    get_cache_path,
    norm_name,
    utc_now_iso,
)

INCOME_CACHE_DIR = get_cache_path("income_labour")
OUTPUT_PATH = PROCESSED_DIR / "income_and_labour.json"

DIVISIONS_PATH = PROCESSED_DIR / "divisions_dataset.json"
EQUITY_SURVIVAL_PATH = PROCESSED_DIR / "equity_survival.json"
MOBILITY_WAITS_PATH = PROCESSED_DIR / "mobility_waits.json"
POA_WEIGHTS_PATH = CACHE_DIR / "physical_energy" / "poa_to_ced2025_weights.json"
SA2_WEIGHTS_PATH = CACHE_DIR / "building_approvals" / "sa2_to_ced2025_weights.json"
DSS_CACHED_CSV_PATH = CACHE_DIR / "wave3_equity" / "dss_ced_2026_09.csv"

ATO_TABLE25_URL = (
    "https://data.gov.au/data/dataset/faea4485-f407-457d-97f8-3f0822ccd654/"
    "resource/d6122018-989a-453c-bd40-294990adbe40/download/"
    "ts24individual25countaveragemedianbypostcode.xlsx"
)
ATO_TABLE6_URL = (
    "https://data.gov.au/data/dataset/faea4485-f407-457d-97f8-3f0822ccd654/"
    "resource/9d8577b7-a096-4758-9b3b-0649f3b83de7/download/"
    "ts24individual06taxablestatusstatesa4postcode.xlsx"
)
ATO_PORTAL_URL = "https://data.gov.au/data/dataset/taxation-statistics-2023-24"

SALM_CSV_URL = (
    "https://www.dewr.gov.au/download/17068/"
    "salm-smoothed-sa2-datafiles-asgs-2021-june-quarter-2026/43876/"
    "salm-smoothed-sa2-datafiles-asgs-2021-june-quarter-2026/csv"
)
SALM_PORTAL_URL = "https://www.dewr.gov.au/employment-research/small-area-labour-markets"

DSS_CSV_URL = (
    "https://data.gov.au/data/dataset/1c3745c2-ccd7-4a9f-be73-c08328c9cbe6/"
    "resource/a0a40699-d0d6-45da-8528-09037b49d297/download/"
    "dss-benefit-and-payment-recipient-demographics-2024-ced-september-2026.csv"
)
DSS_PORTAL_URL = "https://data.gov.au/data/dataset/dss-payments-by-commonwealth-electoral-division"

XLSX_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
ROW_TAG = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}row"
T_TAG = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"
COL_REF_RE = re.compile(r"^([A-Z]+)")


def _col_to_idx(letters: str) -> int:
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def _parse_num(raw: Any) -> Optional[float]:
    if raw is None:
        return None
    s = str(raw).strip().replace(",", "").replace("$", "").replace("%", "")
    if not s or s in ("-", "n/a", "N/A", "na", "NA", "np", "NP", "<5"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _norm_postcode(raw: Any) -> str:
    s = str(raw or "").strip()
    if not s:
        return ""
    if s.endswith(".0"):
        s = s[:-2]
    digits = re.sub(r"\D+", "", s)
    if not digits or len(digits) > 4:
        return ""
    return digits.zfill(4)


def _iter_xlsx_sheet_rows(xlsx_path: Path, sheet_name_exact: str):
    """Stream rows (list of strings) from an XLSX sheet using pure stdlib iterparse."""
    with zipfile.ZipFile(xlsx_path) as zf:
        wb = ET.fromstring(zf.read("xl/workbook.xml"))
        rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rmap = {r.attrib["Id"]: r.attrib["Target"] for r in rels}

        shared_strings: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            sst = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sst.findall("m:si", XLSX_NS):
                shared_strings.append("".join(t.text or "" for t in si.iter(T_TAG)))

        target_xml = None
        for sh in wb.findall(".//m:sheet", XLSX_NS):
            if sh.attrib.get("name", "").strip().lower() == sheet_name_exact.lower():
                rid = sh.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
                target_xml = "xl/" + rmap[rid].lstrip("/")
                break
        if not target_xml:
            raise RuntimeError(f"Sheet {sheet_name_exact!r} not found in {xlsx_path}")

        with zf.open(target_xml) as f:
            for _ev, elem in ET.iterparse(f, events=("end",)):
                if elem.tag == ROW_TAG:
                    cells: Dict[int, str] = {}
                    max_idx = -1
                    for c in elem:
                        ref = c.attrib.get("r", "")
                        m = COL_REF_RE.match(ref)
                        cidx = _col_to_idx(m.group(1)) if m else (max_idx + 1)
                        max_idx = max(max_idx, cidx)
                        ctype = c.attrib.get("t")
                        v_el = c.find("m:v", XLSX_NS)
                        if v_el is not None and v_el.text is not None:
                            cells[cidx] = shared_strings[int(v_el.text)] if ctype == "s" else v_el.text
                        else:
                            is_el = c.find("m:is", XLSX_NS)
                            if is_el is not None:
                                cells[cidx] = "".join(t.text or "" for t in is_el.iter(T_TAG))
                            else:
                                cells[cidx] = ""
                    elem.clear()
                    if max_idx >= 0:
                        yield [cells.get(i, "") for i in range(max_idx + 1)]


# ---------------------------------------------------------------------------
# 1. ATO FY 2023–24 Table 25 & Table 6B (Postcode -> 150 CEDs)
# ---------------------------------------------------------------------------


def parse_ato_by_postcode(force: bool = False) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """Download/parse ATO Table 25 and Table 6B into per-postcode dicts (4-digit zero-padded)."""
    t25_path = INCOME_CACHE_DIR / "ato_ts24_table25.xlsx"
    t6_path = INCOME_CACHE_DIR / "ato_ts24_table6.xlsx"
    fetch_cached_bytes(ATO_TABLE25_URL, t25_path, force=force, max_age_seconds=86400 * 14, timeout=45)
    fetch_cached_bytes(ATO_TABLE6_URL, t6_path, force=force, max_age_seconds=86400 * 14, timeout=60)

    # Parse Table 25 (postcode medians & averages)
    t25_by_pc: Dict[str, Dict[str, Any]] = {}
    hdr25: Optional[List[str]] = None
    col25: Dict[str, int] = {}

    for row in _iter_xlsx_sheet_rows(t25_path, "Table 25"):
        if hdr25 is None:
            if row and row[0].strip().lower() == "postcode":
                hdr25 = [" ".join(c.lower().split()) for c in row]
                for i, h in enumerate(hdr25):
                    if h == "postcode":
                        col25["pc"] = i
                    elif h.startswith("individuals"):
                        col25["individuals"] = i
                    elif h.startswith("taxable income or loss") and "no." in h:
                        col25["taxable_no"] = i
                    elif h.startswith("average taxable income"):
                        col25["avg_taxable"] = i
                    elif h.startswith("median taxable income"):
                        col25["med_taxable"] = i
                    elif h.startswith("salary or wages") and "no." in h:
                        col25["salary_no"] = i
                    elif h.startswith("average salary or wages"):
                        col25["avg_salary"] = i
                    elif h.startswith("median salary or wages"):
                        col25["med_salary"] = i
                    elif h.startswith("net rent") and "no." in h:
                        col25["net_rent_no"] = i
                    elif h.startswith("average net rent"):
                        col25["avg_net_rent"] = i
                    elif h.startswith("median net rent"):
                        col25["med_net_rent"] = i
            continue

        pc = _norm_postcode(row[col25["pc"]] if col25["pc"] < len(row) else "")
        if not pc:
            continue
        indiv = _parse_num(row[col25["individuals"]]) or 0.0
        if indiv <= 0:
            continue

        t25_by_pc[pc] = {
            "individuals": indiv,
            "taxable_no": _parse_num(row[col25["taxable_no"]]) or indiv,
            "avg_taxable": _parse_num(row[col25["avg_taxable"]]),
            "med_taxable": _parse_num(row[col25["med_taxable"]]),
            "salary_no": _parse_num(row[col25["salary_no"]]) or 0.0,
            "avg_salary": _parse_num(row[col25["avg_salary"]]),
            "med_salary": _parse_num(row[col25["med_salary"]]),
            "net_rent_no": _parse_num(row[col25["net_rent_no"]]) or 0.0,
            "avg_net_rent": _parse_num(row[col25["avg_net_rent"]]),
            "med_net_rent": _parse_num(row[col25["med_net_rent"]]),
        }

    # Parse Table 6B (combined taxable + non-taxable exact sums by State/SA4/Postcode — sum per postcode!)
    t6_by_pc: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
    hdr6: Optional[List[str]] = None
    col6: Dict[str, int] = {}

    for row in _iter_xlsx_sheet_rows(t6_path, "Table 6B"):
        if hdr6 is None:
            if len(row) > 5 and any(c.strip().lower() == "postcode" for c in row[:5]):
                hdr6 = [" ".join(c.lower().split()) for c in row]
                for i, h in enumerate(hdr6):
                    if h == "postcode":
                        col6["pc"] = i
                    elif h == "individuals no.":
                        col6["individuals"] = i
                    elif h.startswith("taxable income or loss") and h.endswith("$"):
                        col6["taxable_sum"] = i
                    elif h.startswith("salary or wages") and h.endswith("$"):
                        col6["salary_sum"] = i
                    elif h == "gross rent no.":
                        col6["gross_rent_no"] = i
                    elif h == "gross rent $":
                        col6["gross_rent_sum"] = i
                    elif h == "rent interest deductions no.":
                        col6["rent_interest_no"] = i
                    elif h == "rent interest deductions $":
                        col6["rent_interest_sum"] = i
                    elif h.startswith("net rent - profit") and h.endswith("no."):
                        col6["net_rent_profit_no"] = i
                    elif h.startswith("net rent - profit") and h.endswith("$"):
                        col6["net_rent_profit_sum"] = i
                    elif h.startswith("net rent - loss") and h.endswith("no."):
                        col6["net_rent_loss_no"] = i
                    elif h.startswith("net rent - loss") and h.endswith("$"):
                        col6["net_rent_loss_sum"] = i
                    elif h.startswith("net rent4") and h.endswith("no."):
                        col6["net_rent_no"] = i
                    elif h.startswith("net rent4") and h.endswith("$"):
                        col6["net_rent_sum"] = i
                    elif h == "help debt balance no.":
                        col6["help_no"] = i
                    elif h == "help debt balance $":
                        col6["help_sum"] = i
            continue

        pc = _norm_postcode(row[col6["pc"]] if col6["pc"] < len(row) else "")
        if not pc:
            continue
        acc = t6_by_pc[pc]
        for k, idx in col6.items():
            if k == "pc" or idx >= len(row):
                continue
            v = _parse_num(row[idx])
            if v is not None:
                acc[k] += v

    return t25_by_pc, dict(t6_by_pc)


def aggregate_ato_to_divisions(
    t25_by_pc: Dict[str, Dict[str, Any]],
    t6_by_pc: Dict[str, Dict[str, float]],
    poa_weights: Dict[str, Dict[str, float]],
    div_keys: List[str],
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Any]]:
    """Aggregate postcode ATO metrics onto all 150 divisions using taxpayer × spatial weights."""
    acc: Dict[str, Dict[str, float]] = {k: defaultdict(float) for k in div_keys}
    postcodes_mapped = set()

    all_pcs = set(t25_by_pc.keys()) | set(t6_by_pc.keys())
    for pc in all_pcs:
        wmap = poa_weights.get(pc)
        if not wmap:
            continue
        r25 = t25_by_pc.get(pc)
        r6 = t6_by_pc.get(pc)
        postcodes_mapped.add(pc)

        for dkey, sw in wmap.items():
            if dkey not in acc or sw <= 0:
                continue
            d = acc[dkey]
            d["postcodes_mapped"] += 1.0 if sw >= 0.01 else 0.0

            if r25:
                indiv_w = r25["individuals"] * sw
                tax_no_w = r25["taxable_no"] * sw
                sal_no_w = r25["salary_no"] * sw
                nr_no_w = r25["net_rent_no"] * sw

                d["taxpayers_count"] += indiv_w
                if r25["avg_taxable"] is not None:
                    d["taxable_mean_num"] += r25["avg_taxable"] * tax_no_w
                    d["taxable_mean_den"] += tax_no_w
                if r25["med_taxable"] is not None:
                    d["taxable_med_num"] += r25["med_taxable"] * tax_no_w
                    d["taxable_med_den"] += tax_no_w

                if r25["avg_salary"] is not None and sal_no_w > 0:
                    d["salary_mean_num"] += r25["avg_salary"] * sal_no_w
                    d["salary_mean_den"] += sal_no_w
                if r25["med_salary"] is not None and sal_no_w > 0:
                    d["salary_med_num"] += r25["med_salary"] * sal_no_w
                    d["salary_med_den"] += sal_no_w

                d["net_rent_count_t25"] += nr_no_w
                if r25["avg_net_rent"] is not None and nr_no_w > 0:
                    d["net_rent_sum_t25"] += r25["avg_net_rent"] * nr_no_w

            if r6:
                d["gross_rent_aud"] += r6.get("gross_rent_sum", 0.0) * sw
                d["rent_interest_deductions_aud"] += r6.get("rent_interest_sum", 0.0) * sw
                d["net_rent_loss_count"] += r6.get("net_rent_loss_no", 0.0) * sw
                d["net_rent_loss_aud"] += r6.get("net_rent_loss_sum", 0.0) * sw
                d["net_rent_profit_count"] += r6.get("net_rent_profit_no", 0.0) * sw
                d["net_rent_profit_aud"] += r6.get("net_rent_profit_sum", 0.0) * sw
                d["net_rent_count_t6"] += r6.get("net_rent_no", 0.0) * sw
                d["net_rent_sum_t6"] += r6.get("net_rent_sum", 0.0) * sw
                d["help_debt_holders_count"] += r6.get("help_no", 0.0) * sw
                d["help_debt_total_aud"] += r6.get("help_sum", 0.0) * sw

    out: Dict[str, Dict[str, Any]] = {}
    for dkey in div_keys:
        d = acc[dkey]
        taxpayers = int(round(d["taxpayers_count"]))
        mean_tax = round(d["taxable_mean_num"] / d["taxable_mean_den"]) if d["taxable_mean_den"] > 0 else None
        med_tax = round(d["taxable_med_num"] / d["taxable_med_den"]) if d["taxable_med_den"] > 0 else None
        mean_sal = round(d["salary_mean_num"] / d["salary_mean_den"]) if d["salary_mean_den"] > 0 else None
        med_sal = round(d["salary_med_num"] / d["salary_med_den"]) if d["salary_med_den"] > 0 else None

        # Prefer exact Table 6B net rent count/sum when available, else Table 25
        nr_count = int(round(d["net_rent_count_t6"] if d["net_rent_count_t6"] > 0 else d["net_rent_count_t25"]))
        nr_total = round(d["net_rent_sum_t6"] if d["net_rent_count_t6"] > 0 else d["net_rent_sum_t25"])
        avg_nr = round(nr_total / nr_count) if nr_count > 0 else None
        nr_share = round((nr_count / taxpayers) * 100.0, 1) if taxpayers > 0 else None

        loss_cnt = int(round(d["net_rent_loss_count"]))
        profit_cnt = int(round(d["net_rent_profit_count"]))
        loss_share = round((loss_cnt / nr_count) * 100.0, 1) if nr_count > 0 else None

        help_cnt = int(round(d["help_debt_holders_count"]))
        help_tot = round(d["help_debt_total_aud"])
        help_avg = round(help_tot / help_cnt) if help_cnt > 0 else None

        out[dkey] = {
            "taxpayers_count": taxpayers,
            "mean_taxable_income_aud": mean_tax,
            "median_taxable_income_aud": med_tax,
            "median_weekly_taxable_income_aud": round(med_tax / 52.0, 1) if med_tax is not None else None,
            "mean_salary_wages_aud": mean_sal,
            "median_salary_wages_aud": med_sal,
            "median_weekly_wage_aud": round(med_sal / 52.0, 1) if med_sal is not None else None,
            "net_rent_taxpayers_count": nr_count,
            "net_rent_share_pct": nr_share,
            "avg_net_rent_aud": avg_nr,
            "total_net_rent_aud": nr_total,
            "gross_rent_aud": round(d["gross_rent_aud"]),
            "rent_interest_deductions_aud": round(d["rent_interest_deductions_aud"]),
            "net_rent_loss_count": loss_cnt,
            "net_rent_loss_aud": round(d["net_rent_loss_aud"]),
            "net_rent_loss_share_pct": loss_share,
            "net_rent_profit_count": profit_cnt,
            "help_debt_holders_count": help_cnt,
            "help_debt_total_aud": help_tot,
            "help_debt_avg_aud": help_avg,
            "postcodes_mapped": int(round(d["postcodes_mapped"])),
        }

    meta = {
        "income_year": "2023-24",
        "postcodes_in_table25": len(t25_by_pc),
        "postcodes_in_table6b": len(t6_by_pc),
        "postcodes_mapped_to_ceds": len(postcodes_mapped),
    }
    return out, meta


# ---------------------------------------------------------------------------
# 2. DEWR / JSA SALM SA2 Unemployment (June Quarter 2026 -> 150 CEDs)
# ---------------------------------------------------------------------------


def ingest_salm_to_divisions(
    sa2_weights: Dict[str, Dict[str, float]],
    div_keys: List[str],
    force: bool = False,
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Any]]:
    """Fetch DEWR SALM Smoothed SA2 CSV and aggregate exact ratios onto all 150 divisions."""
    salm_path = INCOME_CACHE_DIR / "salm_sa2_jun2026.csv"
    raw = fetch_cached_bytes(
        SALM_CSV_URL,
        salm_path,
        force=force,
        max_age_seconds=86400 * 14,
        timeout=45,
        headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"},
    )

    reader = csv.reader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", errors="replace"))
    hdr: Optional[List[str]] = None
    for row in reader:
        if row and row[0].strip() == "Data Item":
            hdr = [c.strip() for c in row]
            break
    if not hdr:
        raise RuntimeError("Could not find 'Data Item' header row in SALM CSV")

    latest_q = hdr[-1]
    latest_idx = len(hdr) - 1
    # Find 1-year-prior quarter (4 columns back)
    yoy_idx = latest_idx - 4 if latest_idx >= 7 else None
    yoy_q = hdr[yoy_idx] if yoy_idx is not None else None

    unemp_latest: Dict[str, float] = {}
    lf_latest: Dict[str, float] = {}
    unemp_yoy: Dict[str, float] = {}
    lf_yoy: Dict[str, float] = {}

    for row in reader:
        if len(row) <= latest_idx:
            continue
        item = row[0].strip()
        sa2_code = row[2].strip()
        if not sa2_code:
            continue
        v_cur = _parse_num(row[latest_idx])
        v_prev = _parse_num(row[yoy_idx]) if yoy_idx is not None else None

        if item == "Smoothed unemployment (persons)":
            if v_cur is not None:
                unemp_latest[sa2_code] = v_cur
            if v_prev is not None:
                unemp_yoy[sa2_code] = v_prev
        elif item == "Smoothed labour force (persons)":
            if v_cur is not None:
                lf_latest[sa2_code] = v_cur
            if v_prev is not None:
                lf_yoy[sa2_code] = v_prev

    acc: Dict[str, Dict[str, float]] = {k: defaultdict(float) for k in div_keys}
    sa2s_mapped = set()

    for sa2_code, lf_val in lf_latest.items():
        if sa2_code not in unemp_latest or lf_val <= 0:
            continue
        wmap = sa2_weights.get(sa2_code)
        if not wmap:
            continue
        sa2s_mapped.add(sa2_code)
        u_val = unemp_latest[sa2_code]
        has_yoy = sa2_code in lf_yoy and sa2_code in unemp_yoy and lf_yoy[sa2_code] > 0

        for dkey, sw in wmap.items():
            if dkey not in acc or sw <= 0:
                continue
            d = acc[dkey]
            d["unemp"] += u_val * sw
            d["lf"] += lf_val * sw
            d["sa2s"] += 1.0 if sw >= 0.01 else 0.0
            if has_yoy:
                d["unemp_yoy"] += unemp_yoy[sa2_code] * sw
                d["lf_yoy"] += lf_yoy[sa2_code] * sw

    out: Dict[str, Dict[str, Any]] = {}
    for dkey in div_keys:
        d = acc[dkey]
        unemp = int(round(d["unemp"]))
        lf = int(round(d["lf"]))
        rate = round((d["unemp"] / d["lf"]) * 100.0, 2) if d["lf"] > 0 else None
        rate_prev = round((d["unemp_yoy"] / d["lf_yoy"]) * 100.0, 2) if d["lf_yoy"] > 0 else None
        yoy_pp = round(rate - rate_prev, 2) if (rate is not None and rate_prev is not None) else None

        out[dkey] = {
            "salm_quarter": latest_q,
            "salm_yoy_base_quarter": yoy_q,
            "unemployed_persons": unemp,
            "labour_force_persons": lf,
            "unemployment_rate_pct": rate,
            "unemployment_rate_yoy_base_pct": rate_prev,
            "unemployment_rate_yoy_pp": yoy_pp,
            "sa2s_mapped": int(round(d["sa2s"])),
        }

    meta = {
        "salm_quarter": latest_q,
        "salm_yoy_base_quarter": yoy_q,
        "sa2s_with_data": len(lf_latest),
        "sa2s_mapped_to_ceds": len(sa2s_mapped),
    }
    return out, meta


# ---------------------------------------------------------------------------
# 3. DSS JobSeeker, Youth Allowance & Concession Cross-Metrics
# ---------------------------------------------------------------------------


def load_dss_history_by_division(valid_div_keys: set, force: bool = False) -> Tuple[Dict[str, Dict[str, Any]], List[str]]:
    """Load quarterly DSS JobSeeker history (2024-12 -> 2026-09) from cached CED CSV."""
    csv_path = DSS_CACHED_CSV_PATH if DSS_CACHED_CSV_PATH.exists() else (INCOME_CACHE_DIR / "dss_ced_2026_09.csv")
    if not csv_path.exists() or force:
        fetch_cached_bytes(DSS_CSV_URL, csv_path, force=force, max_age_seconds=86400 * 7, timeout=30)

    by_div_q: Dict[str, Dict[str, Dict[str, int]]] = defaultdict(dict)
    quarters_set = set()
    with csv_path.open("r", encoding="utf-8-sig", errors="replace") as f:
        for r in csv.DictReader(f):
            q = (r.get("DATE") or "").strip()
            dkey = norm_name((r.get("CED_2024") or "").strip())
            if not q or dkey not in valid_div_keys:
                continue
            quarters_set.add(q)
            by_div_q[dkey][q] = {
                "jobseeker": int(round(_parse_num(r.get("JobSeeker Payment")) or 0)),
                "rent_assistance": int(round(_parse_num(r.get("Commonwealth Rent Assistance")) or 0)),
                "youth_other": int(round(_parse_num(r.get("Youth Allowance (other)")) or 0)),
                "youth_student": int(round(_parse_num(r.get("Youth Allowance (student and apprentice)")) or 0)),
                "hcc": int(round(_parse_num(r.get("Health Care Card")) or 0)),
                "lic": int(round(_parse_num(r.get("Low Income Card")) or 0)),
                "pcc": int(round(_parse_num(r.get("Pension Concession Card")) or 0)),
            }
    return dict(by_div_q), sorted(quarters_set)


def run(force: bool = False) -> Dict[str, Any]:
    """Run all income, labour, and social-security cross-metric pipelines."""
    divs_meta = json.loads(DIVISIONS_PATH.read_text(encoding="utf-8"))["divisions"]
    div_keys = sorted(divs_meta.keys())
    valid_div_set = set(div_keys)

    poa_weights = json.loads(POA_WEIGHTS_PATH.read_text(encoding="utf-8"))["weights"]
    sa2_weights = json.loads(SA2_WEIGHTS_PATH.read_text(encoding="utf-8"))["weights"]
    eq_dss = json.loads(EQUITY_SURVIVAL_PATH.read_text(encoding="utf-8"))["dss_by_division"]["by_division_key"]
    mob_divs = json.loads(MOBILITY_WAITS_PATH.read_text(encoding="utf-8"))["by_division_key"]

    # 1. ATO FY 2023-24
    t25_by_pc, t6_by_pc = parse_ato_by_postcode(force=force)
    ato_by_div, ato_meta = aggregate_ato_to_divisions(t25_by_pc, t6_by_pc, poa_weights, div_keys)

    # 2. DEWR SALM Jun-26
    salm_by_div, salm_meta = ingest_salm_to_divisions(sa2_weights, div_keys, force=force)

    # 3. DSS cross-metrics + 1-year / Dec-2024 trends
    dss_hist, dss_quarters = load_dss_history_by_division(valid_div_set, force=force)
    latest_dss_q = "2026-09" if "2026-09" in dss_quarters else dss_quarters[-1]
    yoy_dss_q = "2025-09" if "2025-09" in dss_quarters else None
    earliest_dss_q = dss_quarters[0] if dss_quarters else None

    by_division_key: Dict[str, Dict[str, Any]] = {}

    for dkey in div_keys:
        dm = divs_meta[dkey]
        ato = ato_by_div[dkey]
        salm = salm_by_div[dkey]
        eq = eq_dss.get(dkey) or {}
        hist = dss_hist.get(dkey) or {}
        mob = mob_divs.get(dkey) or {}

        # Resident population from SEIFA URP (covers all 150 divisions including Bullwinkel!)
        pop = (mob.get("seifa") or {}).get("urp_weighted") or (mob.get("disability") or {}).get("population_stated")

        latest_rec = hist.get(latest_dss_q) or {}
        js_now = int(eq.get("jobseeker") if eq.get("jobseeker") is not None else latest_rec.get("jobseeker", 0))
        ya_other = int(
            eq.get("youth_allowance_other")
            if eq.get("youth_allowance_other") is not None
            else latest_rec.get("youth_other", 0)
        )
        ya_student = int(
            eq.get("youth_allowance_student")
            if eq.get("youth_allowance_student") is not None
            else latest_rec.get("youth_student", 0)
        )
        ya_tot = ya_other + ya_student
        ya_js_share = round((ya_other / ya_tot) * 100.0, 1) if ya_tot > 0 else None

        hcc = int(eq.get("health_care_card") if eq.get("health_care_card") is not None else latest_rec.get("hcc", 0))
        lic = int(eq.get("low_income_card") if eq.get("low_income_card") is not None else latest_rec.get("lic", 0))
        pcc = int(
            eq.get("pension_concession_card") if eq.get("pension_concession_card") is not None else latest_rec.get("pcc", 0)
        )
        concession_total = hcc + lic + pcc
        concession_per_100 = round((concession_total / pop) * 100.0, 1) if (pop and pop > 0) else None

        lf = salm["labour_force_persons"]
        unemp = salm["unemployed_persons"]
        js_pct_lf = round((js_now / lf) * 100.0, 2) if lf > 0 else None
        js_to_unemp = round(js_now / unemp, 2) if unemp > 0 else None

        # JobSeeker 1-year (2025-09 -> 2026-09) and series (2024-12 -> 2026-09) trends
        js_1y_chg = None
        js_1y_pct = None
        if yoy_dss_q and yoy_dss_q in hist and hist[yoy_dss_q]["jobseeker"] > 0:
            prev1 = hist[yoy_dss_q]["jobseeker"]
            js_1y_chg = js_now - prev1
            js_1y_pct = round(((js_now - prev1) / prev1) * 100.0, 1)

        js_series_chg = None
        js_series_pct = None
        if earliest_dss_q and earliest_dss_q in hist and hist[earliest_dss_q]["jobseeker"] > 0:
            prev0 = hist[earliest_dss_q]["jobseeker"]
            js_series_chg = js_now - prev0
            js_series_pct = round(((js_now - prev0) / prev0) * 100.0, 1)

        by_division_key[dkey] = {
            "division": dm["division"],
            "ced_code": dm.get("ced_code", ""),
            "state": dm.get("state", ""),
            "resident_population_urp": pop,
            # 1. ATO FY 2023-24 Income, Wages & Negative Gearing
            **ato,
            # 2. DEWR SALM June Quarter 2026 Labour Market
            **salm,
            # 3. DSS Social Security & Concession Cross-Metrics
            "dss_quarter": latest_dss_q,
            "dss_jobseeker_count": js_now,
            "jobseeker_pct_of_labour_force": js_pct_lf,
            "jobseeker_to_unemployed_ratio": js_to_unemp,
            "concession_cards_total": concession_total,
            "concession_cards_per_100_residents": concession_per_100,
            "youth_allowance_jobseeker": ya_other,
            "youth_allowance_student": ya_student,
            "youth_allowance_jobseeker_share_pct": ya_js_share,
            "dss_jobseeker_1y_base_quarter": yoy_dss_q,
            "dss_jobseeker_1y_change": js_1y_chg,
            "dss_jobseeker_1y_change_pct": js_1y_pct,
            "dss_jobseeker_series_base_quarter": earliest_dss_q,
            "dss_jobseeker_series_change": js_series_chg,
            "dss_jobseeker_series_change_pct": js_series_pct,
        }

    # National summary & medians
    vals = list(by_division_key.values())
    nat_taxpayers = sum(v["taxpayers_count"] for v in vals)
    nat_nr_count = sum(v["net_rent_taxpayers_count"] for v in vals)
    nat_nr_total = sum(v["total_net_rent_aud"] for v in vals)
    nat_gross_rent = sum(v["gross_rent_aud"] for v in vals)
    nat_rent_interest = sum(v["rent_interest_deductions_aud"] for v in vals)
    nat_nr_loss_cnt = sum(v["net_rent_loss_count"] for v in vals)
    nat_nr_loss_aud = sum(v["net_rent_loss_aud"] for v in vals)
    nat_help_cnt = sum(v["help_debt_holders_count"] for v in vals)
    nat_help_tot = sum(v["help_debt_total_aud"] for v in vals)

    nat_unemp = sum(v["unemployed_persons"] for v in vals)
    nat_lf = sum(v["labour_force_persons"] for v in vals)
    nat_unemp_rate = round((nat_unemp / nat_lf) * 100.0, 2) if nat_lf > 0 else None

    nat_js = sum(v["dss_jobseeker_count"] for v in vals)
    nat_conc = sum(v["concession_cards_total"] for v in vals)
    nat_pop = sum(v["resident_population_urp"] or 0 for v in vals)
    nat_ya_js = sum(v["youth_allowance_jobseeker"] for v in vals)
    nat_ya_st = sum(v["youth_allowance_student"] for v in vals)

    def _med(field: str) -> Optional[float]:
        nums = [v[field] for v in vals if v.get(field) is not None]
        return round(statistics.median(nums), 2) if nums else None

    national_summary = {
        "divisions_covered": len(vals),
        "total_divisions": len(div_keys),
        "ato_income_year": ato_meta["income_year"],
        "salm_quarter": salm_meta["salm_quarter"],
        "salm_yoy_base_quarter": salm_meta["salm_yoy_base_quarter"],
        "dss_quarter": latest_dss_q,
        "dss_available_quarters": dss_quarters,
        "taxpayers_total": nat_taxpayers,
        "median_division_taxable_income_aud": _med("median_taxable_income_aud"),
        "median_division_weekly_wage_aud": _med("median_weekly_wage_aud"),
        "net_rent_taxpayers_total": nat_nr_count,
        "net_rent_share_pct": round((nat_nr_count / nat_taxpayers) * 100.0, 1) if nat_taxpayers > 0 else None,
        "total_net_rent_aud": nat_nr_total,
        "avg_net_rent_aud": round(nat_nr_total / nat_nr_count) if nat_nr_count > 0 else None,
        "gross_rent_total_aud": nat_gross_rent,
        "rent_interest_deductions_total_aud": nat_rent_interest,
        "net_rent_loss_count_total": nat_nr_loss_cnt,
        "net_rent_loss_aud_total": nat_nr_loss_aud,
        "net_rent_loss_share_pct": round((nat_nr_loss_cnt / nat_nr_count) * 100.0, 1) if nat_nr_count > 0 else None,
        "help_debt_holders_total": nat_help_cnt,
        "help_debt_total_aud": nat_help_tot,
        "unemployed_persons_total": nat_unemp,
        "labour_force_persons_total": nat_lf,
        "unemployment_rate_pct": nat_unemp_rate,
        "median_division_unemployment_rate_pct": _med("unemployment_rate_pct"),
        "dss_jobseeker_total": nat_js,
        "jobseeker_pct_of_labour_force": round((nat_js / nat_lf) * 100.0, 2) if nat_lf > 0 else None,
        "jobseeker_to_unemployed_ratio": round(nat_js / nat_unemp, 2) if nat_unemp > 0 else None,
        "concession_cards_total": nat_conc,
        "concession_cards_per_100_residents": round((nat_conc / nat_pop) * 100.0, 1) if nat_pop > 0 else None,
        "youth_allowance_jobseeker_total": nat_ya_js,
        "youth_allowance_student_total": nat_ya_st,
        "youth_allowance_jobseeker_share_pct": round((nat_ya_js / (nat_ya_js + nat_ya_st)) * 100.0, 1)
        if (nat_ya_js + nat_ya_st) > 0
        else None,
    }

    payload = {
        "generated_at": utc_now_iso(),
        "sources": [
            {
                "id": "ato_tax_stats_2023_24",
                "name": "ATO Taxation Statistics 2023–24 — Individuals Table 25 & Table 6B (by Postcode)",
                "url": ATO_PORTAL_URL,
                "download_urls": [ATO_TABLE25_URL, ATO_TABLE6_URL],
                "license": "CC BY 2.5 AU (Australian Taxation Office)",
            },
            {
                "id": "dewr_salm_sa2_jun2026",
                "name": "DEWR / Jobs and Skills Australia — Small Area Labour Markets (SALM) Smoothed SA2 (June Quarter 2026)",
                "url": SALM_PORTAL_URL,
                "download_url": SALM_CSV_URL,
                "license": "CC BY 4.0 (Department of Employment and Workplace Relations)",
            },
            {
                "id": "dss_payments_ced_sep2026",
                "name": "DSS Payments by Commonwealth Electoral Division (Quarterly Dec 2024 – Sep 2026)",
                "url": DSS_PORTAL_URL,
                "download_url": DSS_CSV_URL,
                "license": "CC BY 2.5 AU (Department of Social Services)",
            },
        ],
        "methodology_note": (
            "ATO FY 2023–24 Table 25 (postcode medians/means) and Table 6B (postcode gross rent, rental interest "
            "deductions, net rental profit/loss, and HELP balances) are apportioned across all 150 ASGS 2025 "
            "electorates using `poa_to_ced2025_weights.json`, weighting averages and medians by postcode taxpayer "
            "counts × spatial overlap. DEWR SALM June Quarter 2026 SA2 smoothed unemployment and labour force counts "
            "are apportioned via `sa2_to_ced2025_weights.json` so each division's unemployment rate is an exact ratio "
            "of summed unemployed / summed labour force. JobSeeker-to-unemployed ratios compare DSS Sept 2026 "
            "recipients (which include part-time earners and partial-capacity jobseekers) against SALM June 2026 "
            "headline ILO-definition unemployment."
        ),
        "coverage_meta": {
            "ato": ato_meta,
            "salm": salm_meta,
        },
        "national_summary": national_summary,
        "by_division_key": by_division_key,
    }
    atomic_write_json(OUTPUT_PATH, payload, indent=2)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Build income_and_labour.json across all 150 divisions.")
    parser.add_argument("--force", action="store_true", help="Re-download upstream files even if cached.")
    args = parser.parse_args()

    res = run(force=args.force)
    ns = res["national_summary"]
    print(
        f"[Income & Labour] {ns['divisions_covered']}/{ns['total_divisions']} divs | "
        f"ATO {ns['ato_income_year']} taxpayers={ns['taxpayers_total']:,}, "
        f"med div taxable=${ns['median_division_taxable_income_aud']:,.0f}, "
        f"neg-gearing share={ns['net_rent_loss_share_pct']}% (${ns['total_net_rent_aud']:,.0f} net rent, "
        f"${ns['rent_interest_deductions_total_aud']:,.0f} interest deductions)"
    )
    print(
        f"[SALM {ns['salm_quarter']}] unemp={ns['unemployed_persons_total']:,} / "
        f"LF={ns['labour_force_persons_total']:,} ({ns['unemployment_rate_pct']}%) | "
        f"DSS JobSeeker={ns['dss_jobseeker_total']:,} ({ns['jobseeker_pct_of_labour_force']}% LF, "
        f"{ns['jobseeker_to_unemployed_ratio']}x headline unemp) | "
        f"Concession cards={ns['concession_cards_total']:,} ({ns['concession_cards_per_100_residents']}/100)"
    )
    for k in ("longman", "sydney", "melbourne", "wentworth", "hinkler", "lingiari", "bullwinkel"):
        v = res["by_division_key"][k]
        print(
            f"  - {k:11s}: medTax=${v['median_taxable_income_aud']:,} | medWkWage=${v['median_weekly_wage_aud']} | "
            f"netRent=${v['avg_net_rent_aud']:,} (loss {v['net_rent_loss_share_pct']}%) | "
            f"unemp={v['unemployment_rate_pct']}% (YoY {v['unemployment_rate_yoy_pp']:+}pp) | "
            f"JS={v['dss_jobseeker_count']:,} ({v['jobseeker_to_unemployed_ratio']}x) | "
            f"conc={v['concession_cards_per_100_residents']}/100"
        )


if __name__ == "__main__":
    main()
