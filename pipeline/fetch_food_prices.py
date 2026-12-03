#!/usr/bin/env python3
"""Ingest Australian Food Price Inflation, Farm-Gate vs. Retail Comparisons, and
Remote Market Basket Costs for openabundance.au.

Strictly keyless HTTP 200 official sources (pure Python stdlib):
  1. ABS CPI (`1.1.0` quarterly `2021-Q3`..`2025-Q3` spliced seamlessly on
     `2025-Q3` with `2.0.0` monthly through `2026-Q3` / `2026-10`, CC BY 4.0)
     across Australia + all 8 capital cities and 19 food/benchmark categories.
  2. ABS WPI (`1.2.0`, CC BY 4.0) state & national wage index (`2021-Q3`..`2026-Q3`)
     for direct Grocery Inflation vs. Wage Growth (`food_vs_wage_gap_pp`).
  3. ABARES Agricultural Commodities December 2026 (`Table 1` Prices Received /
     Prices Paid & `Table 6` Gross Unit Values of Farm Products, CC BY 4.0)
     paired directly against FY-averaged ABS retail shelf CPI.
  4. NT Health — 2023 NT Market Basket Survey (`data.nt.gov.au`, CC BY 4.0)
     documenting remote store vs. urban supermarket grocery price gaps.

Outputs:
  - Cache:  data/cache/food_prices/*
  - Output: data/processed/food_prices.json (`0644`)
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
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
    utc_now_iso,
)

FOOD_CACHE_DIR = get_cache_path("food_prices")
OUTPUT_PATH = PROCESSED_DIR / "food_prices.json"
WPI_SHARED_CACHE = CACHE_DIR / "housing_living_floor" / "WPI.csv"

CPI_CODES = (
    "10001+20001+30001+30002+30003+30007+"
    "114120+114121+114122+131179+131180+97550+"
    "40001+40002+40005+40009+40010+40012+40027"
)
CPI_1_1_URL = (
    f"https://data.api.abs.gov.au/rest/data/ABS,CPI,1.1.0/1.{CPI_CODES}.10..Q"
    "?startPeriod=2021-Q3&endPeriod=2025-Q3"
)
CPI_2_0_URL = (
    f"https://data.api.abs.gov.au/rest/data/ABS,CPI,2.0.0/1.{CPI_CODES}.10..M"
    "?startPeriod=2025-07&endPeriod=2026-10"
)
WPI_URL = "https://data.api.abs.gov.au/rest/data/ABS,WPI,1.2.0/1.THRPEB.7.TOT.10..Q?lastNObservations=22"
ABARES_STATS_URL = "https://daff.ent.sirsidynix.net.au/client/en_AU/search/asset/1038801/3/.xlsx"
ABARES_PORTAL_URL = "https://www.agriculture.gov.au/abares/research-topics/agricultural-outlook/data"
NT_MBS_2023_URL = (
    "https://data.nt.gov.au/dataset/04db1f7b-e1d4-4da4-80bf-f8c87c01511b/"
    "resource/d15a796f-6a8d-4fd0-abfd-45674e65c8be/download/"
    "attachment-b-2023-nt-market-basket-survey-data-sheet.xlsx"
)
NT_MBS_PORTAL_URL = "https://data.nt.gov.au/dataset/nt-market-basket-survey-2023"

SDMX_CSV_HDR = {"Accept": "application/vnd.sdmx.data+csv;labels=both"}
BROWSER_HDR = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}

# ABS CPI region code -> (state_code, capital_city_name)
CPI_REGION_TO_STATE: Dict[str, Tuple[str, str]] = {
    "50": ("AUS", "Australia (8 Capitals)"),
    "1": ("NSW", "Sydney"),
    "2": ("VIC", "Melbourne"),
    "3": ("QLD", "Brisbane"),
    "4": ("SA", "Adelaide"),
    "5": ("WA", "Perth"),
    "6": ("TAS", "Hobart"),
    "7": ("NT", "Darwin"),
    "8": ("ACT", "Canberra"),
}

# ABS WPI region code -> state_code
WPI_REGION_TO_STATE: Dict[str, str] = {
    "AUS": "AUS",
    "1": "NSW",
    "2": "VIC",
    "3": "QLD",
    "4": "SA",
    "5": "WA",
    "6": "TAS",
    "7": "NT",
    "8": "ACT",
}

FOOD_CATEGORIES: Tuple[Tuple[str, str, str, str], ...] = (
    ("20001", "food_overall", "Food and non-alcoholic beverages", "overall"),
    ("30002", "bread_cereal", "Bread and cereal products", "staples"),
    ("40005", "bread", "Bread", "staples"),
    ("30003", "meat_seafood", "Meat and seafoods", "protein"),
    ("40009", "beef_veal", "Beef and veal", "protein"),
    ("40010", "lamb_goat", "Lamb and goat", "protein"),
    ("40012", "poultry", "Poultry", "protein"),
    ("30001", "dairy_related", "Dairy and related products", "dairy_eggs"),
    ("40001", "milk", "Milk", "dairy_eggs"),
    ("40002", "cheese", "Cheese", "dairy_eggs"),
    ("40027", "eggs", "Eggs", "dairy_eggs"),
    ("114120", "fruit_veg", "Fruit and vegetables", "produce"),
    ("114121", "fruit", "Fruit", "produce"),
    ("114122", "vegetables", "Vegetables", "produce"),
    ("97550", "oils_fats", "Oils and fats", "staples"),
    ("131180", "non_alcoholic_beverages", "Non-alcoholic beverages", "staples"),
    ("131179", "food_nec", "Food products n.e.c.", "staples"),
    ("30007", "meals_takeaway", "Meals out and takeaway foods", "dining"),
    ("10001", "all_groups_cpi", "All groups CPI (benchmark)", "benchmark"),
)

QUARTERS_21_26 = [
    "2021-Q3", "2021-Q4",
    "2022-Q1", "2022-Q2", "2022-Q3", "2022-Q4",
    "2023-Q1", "2023-Q2", "2023-Q3", "2023-Q4",
    "2024-Q1", "2024-Q2", "2024-Q3", "2024-Q4",
    "2025-Q1", "2025-Q2", "2025-Q3", "2025-Q4",
    "2026-Q1", "2026-Q2", "2026-Q3",
]

FY_QUARTERS: Dict[str, List[str]] = {
    "2021-22": ["2021-Q3", "2021-Q4", "2022-Q1", "2022-Q2"],
    "2022-23": ["2022-Q3", "2022-Q4", "2023-Q1", "2023-Q2"],
    "2023-24": ["2023-Q3", "2023-Q4", "2024-Q1", "2024-Q2"],
    "2024-25": ["2024-Q3", "2024-Q4", "2025-Q1", "2025-Q2"],
    "2025-26": ["2025-Q3", "2025-Q4", "2026-Q1", "2026-Q2"],
}

XLSX_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
COL_RE = re.compile(r"^([A-Z]+)")


def _col_to_idx(letters: str) -> int:
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def _parse_num(raw: Any) -> Optional[float]:
    if raw is None:
        return None
    s = str(raw).strip().replace(",", "").replace("$", "").replace("%", "")
    if not s or s.lower() in ("na", "n/a", "np", "-", ".."):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _read_xlsx_sheet(path: Path, sheet_name: str) -> List[List[str]]:
    with zipfile.ZipFile(path) as zf:
        wb = ET.fromstring(zf.read("xl/workbook.xml"))
        rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rmap = {r.attrib["Id"]: r.attrib["Target"] for r in rels}
        ss: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            sst = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sst.findall("m:si", XLSX_NS):
                ss.append("".join(t.text or "" for t in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")))
        for sh in wb.findall(".//m:sheet", XLSX_NS):
            if sh.attrib.get("name") == sheet_name:
                rid = sh.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
                target = "xl/" + rmap[rid].lstrip("/")
                root = ET.fromstring(zf.read(target))
                rows: List[List[str]] = []
                for r in root.findall(".//m:sheetData/m:row", XLSX_NS):
                    d: Dict[int, str] = {}
                    mx = -1
                    for c in r.findall("m:c", XLSX_NS):
                        m = COL_RE.match(c.attrib.get("r", ""))
                        idx = _col_to_idx(m.group(1)) if m else mx + 1
                        mx = max(mx, idx)
                        v = c.find("m:v", XLSX_NS)
                        if v is not None and v.text is not None:
                            d[idx] = ss[int(v.text)] if c.attrib.get("t") == "s" else v.text
                    if mx >= 0:
                        rows.append([d.get(i, "") for i in range(mx + 1)])
                return rows
    raise RuntimeError(f"Sheet {sheet_name!r} not found in {path}")


def _month_to_quarter(ym: str) -> Optional[str]:
    m = re.match(r"^(\d{4})-(\d{2})$", ym.strip())
    if not m:
        return None
    yr, mo = int(m.group(1)), int(m.group(2))
    q = (mo - 1) // 3 + 1
    return f"{yr}-Q{q}"


# ---------------------------------------------------------------------------
# 1. ABS CPI 1.1.0 + 2.0.0 Spliced Quarterly Food Series (2021-Q3..2026-Q3)
# ---------------------------------------------------------------------------


def parse_abs_cpi_food(force: bool = False) -> Tuple[Dict[Tuple[str, str], Dict[str, float]], str]:
    """Return {(state_code, cpi_code): {quarter: spliced_index_raw}} and latest monthly period."""
    p1 = FOOD_CACHE_DIR / "cpi_1_1_food_q.csv"
    p2 = FOOD_CACHE_DIR / "cpi_2_0_food_m.csv"
    raw1 = fetch_cached_bytes(CPI_1_1_URL, p1, force=force, max_age_seconds=86400 * 7, timeout=45, headers=SDMX_CSV_HDR)
    raw2 = fetch_cached_bytes(CPI_2_0_URL, p2, force=force, max_age_seconds=86400 * 7, timeout=45, headers=SDMX_CSV_HDR)

    # Read CPI 1.1.0 quarterly (2021-Q3..2025-Q3)
    q1_data: Dict[Tuple[str, str], Dict[str, float]] = defaultdict(dict)
    r1 = csv.DictReader(io.TextIOWrapper(io.BytesIO(raw1), encoding="utf-8-sig", errors="replace"))
    fn1 = r1.fieldnames or []
    c_idx1 = next(c for c in fn1 if c.startswith("INDEX"))
    c_reg1 = next(c for c in fn1 if c.startswith("REGION"))
    c_tp1 = next(c for c in fn1 if c.startswith("TIME_PERIOD"))
    for row in r1:
        reg_code = (row.get(c_reg1) or "").split(":")[0].strip()
        if reg_code not in CPI_REGION_TO_STATE:
            continue
        st = CPI_REGION_TO_STATE[reg_code][0]
        idx_code = (row.get(c_idx1) or "").split(":")[0].strip()
        tp = (row.get(c_tp1) or "").strip()
        val = _parse_num(row.get("OBS_VALUE"))
        if val is not None and tp:
            q1_data[(st, idx_code)][tp] = val

    # Read CPI 2.0.0 monthly (2025-07..2026-10) and average into complete 3-month quarters
    m2_buckets: Dict[Tuple[str, str, str], List[float]] = defaultdict(list)
    latest_month = ""
    r2 = csv.DictReader(io.TextIOWrapper(io.BytesIO(raw2), encoding="utf-8-sig", errors="replace"))
    fn2 = r2.fieldnames or []
    c_idx2 = next(c for c in fn2 if c.startswith("INDEX"))
    c_reg2 = next(c for c in fn2 if c.startswith("REGION"))
    c_tp2 = next(c for c in fn2 if c.startswith("TIME_PERIOD"))
    for row in r2:
        reg_code = (row.get(c_reg2) or "").split(":")[0].strip()
        if reg_code not in CPI_REGION_TO_STATE:
            continue
        st = CPI_REGION_TO_STATE[reg_code][0]
        idx_code = (row.get(c_idx2) or "").split(":")[0].strip()
        ym = (row.get(c_tp2) or "").strip()
        val = _parse_num(row.get("OBS_VALUE"))
        if val is None or not ym:
            continue
        if ym > latest_month:
            latest_month = ym
        q = _month_to_quarter(ym)
        if q:
            m2_buckets[(st, idx_code, q)].append(val)

    q2_avg: Dict[Tuple[str, str], Dict[str, float]] = defaultdict(dict)
    for (st, idx_code, q), vals in m2_buckets.items():
        if len(vals) == 3:  # require full 3-month quarter
            q2_avg[(st, idx_code)][q] = sum(vals) / 3.0

    # Splice 2.0.0 onto 1.1.0 via exact 2025-Q3 bridge ratio
    spliced: Dict[Tuple[str, str], Dict[str, float]] = {}
    for key, qmap in q1_data.items():
        merged = dict(qmap)
        b1 = qmap.get("2025-Q3")
        b2 = q2_avg.get(key, {}).get("2025-Q3")
        if b1 and b2 and b2 > 0:
            ratio = b1 / b2
            for q, v2 in q2_avg.get(key, {}).items():
                if q > "2025-Q3":
                    merged[q] = v2 * ratio
        spliced[key] = merged

    return spliced, latest_month


def parse_abs_wpi(force: bool = False) -> Dict[str, Dict[str, float]]:
    """Return {state_code: {quarter: wpi_raw}} from shared housing cache or ABS SDMX."""
    if WPI_SHARED_CACHE.exists() and not force:
        raw = WPI_SHARED_CACHE.read_bytes()
    else:
        raw = fetch_cached_bytes(
            WPI_URL,
            FOOD_CACHE_DIR / "WPI.csv",
            force=force,
            max_age_seconds=86400 * 7,
            timeout=30,
            headers=SDMX_CSV_HDR,
        )
    out: Dict[str, Dict[str, float]] = defaultdict(dict)
    r = csv.DictReader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", errors="replace"))
    fn = r.fieldnames or []
    c_reg = next(c for c in fn if c.startswith("REGION"))
    c_tp = next(c for c in fn if c.startswith("TIME_PERIOD"))
    for row in r:
        reg_code = (row.get(c_reg) or "").split(":")[0].strip()
        st = WPI_REGION_TO_STATE.get(reg_code)
        if not st:
            continue
        tp = (row.get(c_tp) or "").strip()
        val = _parse_num(row.get("OBS_VALUE"))
        if tp and val is not None:
            out[st][tp] = val
    return dict(out)


# ---------------------------------------------------------------------------
# 2. ABARES Farm-Gate Prices (Table 6 & Table 1) vs. ABS Retail Shelf CPI
# ---------------------------------------------------------------------------


def parse_abares_farm_gate(
    spliced_cpi: Dict[Tuple[str, str], Dict[str, float]],
    force: bool = False,
) -> Dict[str, Any]:
    """Parse ABARES Dec 2026 Table 1 & Table 6 and compare directly against FY ABS CPI."""
    ab_path = FOOD_CACHE_DIR / "abares_commodities_b.xlsx"
    fetch_cached_bytes(ABARES_STATS_URL, ab_path, force=force, max_age_seconds=86400 * 14, timeout=45, headers=BROWSER_HDR)

    fys = ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26"]

    def _find_fy_cols(hdr_row: List[str]) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for i, h in enumerate(hdr_row):
            clean = h.replace("–", "-").strip()
            for fy in fys:
                if clean.startswith(fy):
                    out[fy] = i
        return out

    # Table 6: Gross unit values of farm products
    r6 = _read_xlsx_sheet(ab_path, "Table 6")
    fy_cols6 = _find_fy_cols(r6[2])
    t6_map: Dict[str, Tuple[str, Dict[str, float]]] = {}
    for row in r6[3:]:
        if len(row) < 5 or not row[1]:
            continue
        raw_name = re.sub(r"\s+[a-z]$", "", row[1].strip()).strip()
        unit = row[2].strip()
        vals = {}
        for fy, idx in fy_cols6.items():
            if idx < len(row):
                v = _parse_num(row[idx])
                if v is not None:
                    vals[fy] = round(v, 2)
        if len(vals) == len(fys):
            t6_map[raw_name.lower()] = (unit, vals)

    # Table 1: Prices received & prices paid indexes (rebased to 2021-22 = 100)
    r1 = _read_xlsx_sheet(ab_path, "Table 1")
    fy_cols1 = _find_fy_cols(r1[2])
    t1_map: Dict[str, Dict[str, float]] = {}
    for row in r1[3:]:
        if len(row) < 5 or not row[1]:
            continue
        raw_name = re.sub(r"\s+[a-z]$", "", row[1].strip()).strip()
        vals = {}
        for fy, idx in fy_cols1.items():
            if idx < len(row):
                v = _parse_num(row[idx])
                if v is not None:
                    vals[fy] = v
        if len(vals) == len(fys) and raw_name.lower() not in t1_map:
            t1_map[raw_name.lower()] = vals

    def _rebase_fy(vals: Dict[str, float]) -> Tuple[List[float], float]:
        base = vals["2021-22"]
        arr = [round((vals[fy] / base) * 100.0, 1) for fy in fys]
        return arr, round(arr[-1] - 100.0, 1)

    pr_idx, pr_4y = _rebase_fy(t1_map["prices received"])
    pp_idx, pp_4y = _rebase_fy(t1_map["prices paid"])
    tot_idx, tot_4y = _rebase_fy(t1_map["farmers' terms of trade"])

    input_cost_4y: Dict[str, float] = {}
    for key, label in (
        ("insurance", "insurance"),
        ("electricity", "electricity"),
        ("labour", "labour"),
        ("water", "water"),
        ("fuel", "fuel"),
        ("fertiliser", "fertiliser"),
    ):
        if key in t1_map:
            _, chg = _rebase_fy(t1_map[key])
            input_cost_4y[label] = chg

    # Pair ABARES farm-gate unit values directly with FY-averaged Australian ABS CPI shelf categories
    pairs_spec = (
        ("wheat_vs_bread", "wheat", "Wheat (farm-gate)", "40005", "Bread (ABS CPI)"),
        ("cattle_vs_beef", "cattle and calves", "Cattle & calves (saleyard/carcase)", "40009", "Beef & veal (ABS CPI)"),
        ("lambs_vs_lamb", "lambs", "Lambs (saleyard/carcase)", "40010", "Lamb & goat (ABS CPI)"),
        ("poultry_vs_poultry", "poultry", "Poultry (farm-gate)", "40012", "Poultry (ABS CPI)"),
        ("milk_vs_milk", "milk", "Milk (farm-gate)", "40001", "Milk (ABS CPI)"),
        ("eggs_vs_eggs", "eggs", "Eggs (farm-gate)", "40027", "Eggs (ABS CPI)"),
    )

    commodities: List[Dict[str, Any]] = []
    for cid, ab_key, farm_label, cpi_code, retail_label in pairs_spec:
        if ab_key not in t6_map:
            continue
        unit, farm_vals = t6_map[ab_key]
        farm_idx, farm_4y = _rebase_fy(farm_vals)

        # Compute exact FY annual average of national ABS CPI (Q3+Q4+Q1+Q2)
        aus_q = spliced_cpi.get(("AUS", cpi_code)) or {}
        retail_fy_vals: Dict[str, float] = {}
        for fy, qlist in FY_QUARTERS.items():
            qvals = [aus_q[q] for q in qlist if q in aus_q]
            if len(qvals) == 4:
                retail_fy_vals[fy] = sum(qvals) / 4.0
        if len(retail_fy_vals) != len(fys):
            continue
        retail_idx, retail_4y = _rebase_fy(retail_fy_vals)

        # Identify farm-gate trough (e.g. 2023-24 livestock slump vs retail shelf!)
        min_i = min(range(len(farm_idx)), key=lambda i: farm_idx[i])
        commodities.append(
            {
                "id": cid,
                "farm_commodity": farm_label,
                "farm_unit": unit,
                "retail_cpi_code": cpi_code,
                "retail_cpi_label": retail_label,
                "farm_prices_by_fy": farm_vals,
                "farm_idx_2122_100": farm_idx,
                "farm_4y_pct": farm_4y,
                "farm_trough_fy": fys[min_i],
                "farm_trough_vs_2122_pct": round(farm_idx[min_i] - 100.0, 1),
                "retail_at_farm_trough_vs_2122_pct": round(retail_idx[min_i] - 100.0, 1),
                "retail_cpi_idx_2122_100": retail_idx,
                "retail_4y_pct": retail_4y,
                "retail_minus_farm_4y_pp": round(retail_4y - farm_4y, 1),
            }
        )

    return {
        "source": "ABARES Agricultural Commodities December 2026 (Table 1 & Table 6) vs. ABS CPI (FY annual averages)",
        "source_url": ABARES_PORTAL_URL,
        "download_url": ABARES_STATS_URL,
        "license": "CC BY 4.0 (DAFF / ABARES & ABS)",
        "financial_years": fys,
        "farm_terms_of_trade": {
            "prices_received_idx_2122_100": pr_idx,
            "prices_paid_idx_2122_100": pp_idx,
            "terms_of_trade_idx_2122_100": tot_idx,
            "prices_received_4y_pct": pr_4y,
            "prices_paid_4y_pct": pp_4y,
            "terms_of_trade_4y_pct": tot_4y,
            "input_cost_4y_pct": input_cost_4y,
        },
        "commodities": commodities,
    }


# ---------------------------------------------------------------------------
# 3. NT Market Basket Survey 2023 (Remote vs. Supermarket Cost Gap)
# ---------------------------------------------------------------------------


def parse_nt_market_basket_2023(force: bool = False) -> Dict[str, Any]:
    """Parse NT Market Basket Survey 2023 XLSX (District Food Group Averages)."""
    p = FOOD_CACHE_DIR / "nt_mbs_2023.xlsx"
    fetch_cached_bytes(NT_MBS_2023_URL, p, force=force, max_age_seconds=86400 * 30, timeout=30, headers=BROWSER_HDR)

    rows = _read_xlsx_sheet(p, "District Food Group Averages")
    # Columns: 2/3=Barkly(HFB/CDB), 4/5=Big Rivers, 6/7=Central Aus, 8/9=East Arnhem, 10/11=Top End, 12/13=NT Average
    district_cols = (
        ("Barkly", 2, 3),
        ("Big Rivers", 4, 5),
        ("Central Australia", 6, 7),
        ("East Arnhem", 8, 9),
        ("Top End", 10, 11),
    )

    by_food_group: List[Dict[str, Any]] = []
    cur_group = ""
    group_rows: Dict[str, Dict[str, List[str]]] = defaultdict(dict)

    for r in rows[3:]:
        label = r[1].strip() if len(r) > 1 else ""
        if not label:
            continue
        if label in ("Supermarket", "Corner store", "Remote stores"):
            if cur_group:
                group_rows[cur_group][label] = r
        elif label.startswith("Remote store %") or label.startswith("Note:") or label.startswith("HFB ="):
            cur_group = ""
        else:
            cur_group = label

    for grp in ("Bread & cereals", "Fruit", "Vegetables", "Meat & alternative", "Dairy", "Takeaway", "Other foods"):
        gr = group_rows.get(grp) or {}
        sup_r = gr.get("Supermarket") or []
        rem_r = gr.get("Remote stores") or []
        sup_hfb = _parse_num(sup_r[12]) if len(sup_r) > 12 else None
        rem_hfb = _parse_num(rem_r[12]) if len(rem_r) > 12 else None
        if sup_hfb and rem_hfb:
            by_food_group.append(
                {
                    "food_group": grp,
                    "supermarket_hfb_aud": round(sup_hfb, 0),
                    "remote_store_hfb_aud": round(rem_hfb, 0),
                    "remote_premium_pct": round(((rem_hfb - sup_hfb) / sup_hfb) * 100.0, 1),
                }
            )

    tot = group_rows.get("Total basket") or {}
    sup_tot = tot.get("Supermarket") or []
    cor_tot = tot.get("Corner store") or []
    rem_tot = tot.get("Remote stores") or []

    by_district: List[Dict[str, Any]] = []
    for dname, h_col, c_col in district_cols:
        s_hfb = _parse_num(sup_tot[h_col]) if len(sup_tot) > h_col else None
        r_hfb = _parse_num(rem_tot[h_col]) if len(rem_tot) > h_col else None
        s_cdb = _parse_num(sup_tot[c_col]) if len(sup_tot) > c_col else None
        r_cdb = _parse_num(rem_tot[c_col]) if len(rem_tot) > c_col else None
        if s_hfb and r_hfb:
            by_district.append(
                {
                    "district": dname,
                    "supermarket_hfb_aud": round(s_hfb, 0),
                    "remote_store_hfb_aud": round(r_hfb, 0),
                    "remote_vs_supermarket_hfb_pct": round(((r_hfb - s_hfb) / s_hfb) * 100.0, 1),
                    "supermarket_cdb_aud": round(s_cdb, 0) if s_cdb else None,
                    "remote_store_cdb_aud": round(r_cdb, 0) if r_cdb else None,
                    "remote_vs_supermarket_cdb_pct": round(((r_cdb - s_cdb) / s_cdb) * 100.0, 1)
                    if (s_cdb and r_cdb)
                    else None,
                }
            )

    nt_s_hfb = _parse_num(sup_tot[12]) if len(sup_tot) > 12 else None
    nt_c_hfb = _parse_num(cor_tot[12]) if len(cor_tot) > 12 else None
    nt_r_hfb = _parse_num(rem_tot[12]) if len(rem_tot) > 12 else None
    nt_s_cdb = _parse_num(sup_tot[13]) if len(sup_tot) > 13 else None
    nt_r_cdb = _parse_num(rem_tot[13]) if len(rem_tot) > 13 else None

    return {
        "source": "NT Health — 2023 NT Market Basket Survey (data.nt.gov.au)",
        "source_url": NT_MBS_PORTAL_URL,
        "download_url": NT_MBS_2023_URL,
        "license": "CC BY 4.0 (Northern Territory Government)",
        "survey_year": 2023,
        "basket_basis": "Fortnightly food basket for a reference family of 6 (Healthy Food Basket vs. Current Diet Basket)",
        "nt_average": {
            "supermarket_hfb_aud": round(nt_s_hfb, 0) if nt_s_hfb else None,
            "corner_store_hfb_aud": round(nt_c_hfb, 0) if nt_c_hfb else None,
            "remote_store_hfb_aud": round(nt_r_hfb, 0) if nt_r_hfb else None,
            "remote_vs_supermarket_hfb_pct": round(((nt_r_hfb - nt_s_hfb) / nt_s_hfb) * 100.0, 1)
            if (nt_s_hfb and nt_r_hfb)
            else None,
            "supermarket_cdb_aud": round(nt_s_cdb, 0) if nt_s_cdb else None,
            "remote_store_cdb_aud": round(nt_r_cdb, 0) if nt_r_cdb else None,
            "remote_vs_supermarket_cdb_pct": round(((nt_r_cdb - nt_s_cdb) / nt_s_cdb) * 100.0, 1)
            if (nt_s_cdb and nt_r_cdb)
            else None,
        },
        "by_district": by_district,
        "by_food_group": by_food_group,
    }


# ---------------------------------------------------------------------------
# Main builder
# ---------------------------------------------------------------------------


def build_food_prices(force: bool = False) -> Dict[str, Any]:
    spliced_cpi, latest_month = parse_abs_cpi_food(force=force)
    wpi_by_state = parse_abs_wpi(force=force)
    farm_gate = parse_abares_farm_gate(spliced_cpi, force=force)
    nt_mbs = parse_nt_market_basket_2023(force=force)

    def _rebase_q(qmap: Dict[str, float]) -> Tuple[List[Optional[float]], Optional[float], Optional[float]]:
        base = qmap.get("2021-Q3")
        if not base or base <= 0:
            return [None] * len(QUARTERS_21_26), None, None
        series = [round((qmap[q] / base) * 100.0, 2) if q in qmap else None for q in QUARTERS_21_26]
        latest = series[-1]
        yoy_base = series[-5]  # 2025-Q3
        chg_5y = round(latest - 100.0, 1) if latest is not None else None
        chg_1y = round(((latest / yoy_base) - 1.0) * 100.0, 1) if (latest is not None and yoy_base) else None
        return series, chg_5y, chg_1y

    # Build by_state (AUS + 8 states/capitals)
    by_state: Dict[str, Any] = {}
    for _reg_code, (st, city) in CPI_REGION_TO_STATE.items():
        wpi_series, wpi_5y, wpi_1y = _rebase_q(wpi_by_state.get(st) or {})
        food_series, food_5y, food_1y = _rebase_q(spliced_cpi.get((st, "20001")) or {})
        all_series, all_5y, all_1y = _rebase_q(spliced_cpi.get((st, "10001")) or {})

        cats_state: Dict[str, Any] = {}
        for cpi_code, cat_id, label, group in FOOD_CATEGORIES:
            s_arr, c5, c1 = _rebase_q(spliced_cpi.get((st, cpi_code)) or {})
            cats_state[cat_id] = {
                "code": cpi_code,
                "label": label,
                "group": group,
                "latest_idx": s_arr[-1],
                "change_5y_pct": c5,
                "change_1y_pct": c1,
            }

        gap_pp = round(food_5y - wpi_5y, 1) if (food_5y is not None and wpi_5y is not None) else None
        by_state[st] = {
            "state": st,
            "capital_city": city,
            "food_overall_5y_pct": food_5y,
            "food_overall_1y_pct": food_1y,
            "all_cpi_5y_pct": all_5y,
            "all_cpi_1y_pct": all_1y,
            "wpi_5y_pct": wpi_5y,
            "wpi_1y_pct": wpi_1y,
            "food_vs_wage_gap_pp": gap_pp,
            "food_series_idx": food_series,
            "all_cpi_series_idx": all_series,
            "wpi_series_idx": wpi_series,
            "categories": cats_state,
        }

    # National categories with full quarterly trajectories (2021-Q3 = 100)
    aus_wpi_5y = by_state["AUS"]["wpi_5y_pct"]
    categories_national: List[Dict[str, Any]] = []
    for cpi_code, cat_id, label, group in FOOD_CATEGORIES:
        s_arr, c5, c1 = _rebase_q(spliced_cpi.get(("AUS", cpi_code)) or {})
        categories_national.append(
            {
                "code": cpi_code,
                "id": cat_id,
                "label": label,
                "group": group,
                "index_2021q3_100": s_arr,
                "latest_idx": s_arr[-1],
                "change_5y_pct": c5,
                "change_1y_pct": c1,
                "vs_wage_gap_5y_pp": round(c5 - aus_wpi_5y, 1) if (c5 is not None and aus_wpi_5y is not None) else None,
            }
        )

    # Headline summary
    food_only_cats = [
        c for c in categories_national if c["group"] not in ("overall", "benchmark") and c["change_5y_pct"] is not None
    ]
    top_risers = sorted(food_only_cats, key=lambda c: c["change_5y_pct"], reverse=True)[:5]

    capitals = [v for k, v in by_state.items() if k != "AUS" and v["food_overall_5y_pct"] is not None]
    capitals_sorted = sorted(capitals, key=lambda v: v["food_overall_5y_pct"], reverse=True)

    national_summary = {
        "food_5y_pct": by_state["AUS"]["food_overall_5y_pct"],
        "food_1y_pct": by_state["AUS"]["food_overall_1y_pct"],
        "all_cpi_5y_pct": by_state["AUS"]["all_cpi_5y_pct"],
        "wpi_5y_pct": aus_wpi_5y,
        "food_vs_wage_gap_pp": by_state["AUS"]["food_vs_wage_gap_pp"],
        "top_5y_rising_categories": [
            {"id": c["id"], "label": c["label"], "change_5y_pct": c["change_5y_pct"], "change_1y_pct": c["change_1y_pct"]}
            for c in top_risers
        ],
        "highest_city_5y": {
            "state": capitals_sorted[0]["state"],
            "capital_city": capitals_sorted[0]["capital_city"],
            "food_5y_pct": capitals_sorted[0]["food_overall_5y_pct"],
            "food_vs_wage_gap_pp": capitals_sorted[0]["food_vs_wage_gap_pp"],
        },
        "lowest_city_5y": {
            "state": capitals_sorted[-1]["state"],
            "capital_city": capitals_sorted[-1]["capital_city"],
            "food_5y_pct": capitals_sorted[-1]["food_overall_5y_pct"],
            "food_vs_wage_gap_pp": capitals_sorted[-1]["food_vs_wage_gap_pp"],
        },
        "abares_prices_received_4y_pct": farm_gate["farm_terms_of_trade"]["prices_received_4y_pct"],
        "abares_prices_paid_4y_pct": farm_gate["farm_terms_of_trade"]["prices_paid_4y_pct"],
        "nt_remote_basket_premium_pct": nt_mbs["nt_average"]["remote_vs_supermarket_hfb_pct"],
    }

    payload = {
        "generated_at": utc_now_iso(),
        "sources": [
            {
                "id": "abs_cpi_food",
                "name": "ABS Consumer Price Index (CPI 1.1.0 & 2.0.0) — Food & Non-Alcoholic Beverages",
                "url": "https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/consumer-price-index-australia/latest-release",
                "api_urls": [CPI_1_1_URL, CPI_2_0_URL],
                "license": "CC BY 4.0 (Australian Bureau of Statistics)",
            },
            {
                "id": "abs_wpi",
                "name": "ABS Wage Price Index (WPI 1.2.0) — State & National Hourly Pay",
                "url": "https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/wage-price-index-australia/latest-release",
                "api_url": WPI_URL,
                "license": "CC BY 4.0 (Australian Bureau of Statistics)",
            },
            {
                "id": "abares_agricultural_commodities_2026",
                "name": "ABARES Agricultural Commodities December 2026 — Statistical Tables (Table 1 & Table 6)",
                "url": ABARES_PORTAL_URL,
                "download_url": ABARES_STATS_URL,
                "license": "CC BY 4.0 (DAFF / ABARES)",
            },
            {
                "id": "nt_market_basket_survey_2023",
                "name": "NT Health — 2023 NT Market Basket Survey (Remote Stores vs. Urban Supermarkets)",
                "url": NT_MBS_PORTAL_URL,
                "download_url": NT_MBS_2023_URL,
                "license": "CC BY 4.0 (Northern Territory Government)",
            },
        ],
        "methodology_note": (
            "ABS CPI 1.1.0 quarterly food sub-indexes (2021-Q3 to 2025-Q3) are spliced seamlessly onto "
            "ABS CPI 2.0.0 monthly food sub-indexes averaged into full 3-month quarters (2025-Q4 to 2026-Q3) "
            "using the exact 2025-Q3 overlap ratio, then rebased to 2021-Q3 = 100 alongside ABS WPI state wages. "
            "Farm-gate unit values come directly from ABARES December 2026 Table 6 (2021-22 to 2025-26) paired "
            "against financial-year averages (Q3+Q4+Q1+Q2) of the matching Australian ABS CPI item."
        ),
        "window": {
            "start_quarter": "2021-Q3",
            "end_quarter": "2026-Q3",
            "splice_bridge_quarter": "2025-Q3",
            "latest_monthly_period": latest_month,
            "quarters": QUARTERS_21_26,
        },
        "national_summary": national_summary,
        "categories_national": categories_national,
        "by_state": by_state,
        "farm_gate_vs_retail": farm_gate,
        "regional_remote_basket": nt_mbs,
        "transparency_gap": {
            "headline": "No mandatory open supermarket unit-pricing API in Australia",
            "summary": (
                "Unlike retail fuel (mandated live state APIs in NSW, QLD, WA, SA, TAS, NT) and electricity "
                "or banking (mandated Consumer Data Right open product APIs), Australia has no mandatory open "
                "supermarket shelf-price or unit-pricing API. Major chains publish prices behind anti-bot "
                "defences, preventing independent postcode-level grocery basket comparisons outside periodic "
                "surveys such as the NT Market Basket Survey. The ACCC Supermarkets Inquiry recommended "
                "stronger price transparency and dynamic online unit-price visibility."
            ),
            "reference_url": "https://www.accc.gov.au/inquiries-and-consultations/supermarkets-inquiry-2024-25",
        },
    }

    atomic_write_json(OUTPUT_PATH, payload, indent=2)
    os.chmod(OUTPUT_PATH, 0o644)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Build food_prices.json from ABS CPI, WPI, ABARES, and NT MBS.")
    parser.add_argument("--force", action="store_true", help="Re-download upstream files even if cached.")
    args = parser.parse_args()

    res = build_food_prices(force=args.force)
    ns = res["national_summary"]
    print(
        f"[FoodPrices] Wrote {OUTPUT_PATH} ({OUTPUT_PATH.stat().st_size/1024:.1f} KB) | "
        f"AUS Food 5y: +{ns['food_5y_pct']}% (1y: +{ns['food_1y_pct']}%) vs WPI 5y: +{ns['wpi_5y_pct']}% "
        f"(gap: {ns['food_vs_wage_gap_pp']:+}pp) | All CPI 5y: +{ns['all_cpi_5y_pct']}%"
    )
    print("  Top 5y rising categories:")
    for c in ns["top_5y_rising_categories"]:
        print(f"    - {c['label']:32s}: +{c['change_5y_pct']}% (1y: {c['change_1y_pct']:+}%)")
    print("  By capital city (5y food vs 5y WPI):")
    for st in ("NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT"):
        v = res["by_state"][st]
        print(
            f"    - {st:3s} ({v['capital_city']:10s}): food +{v['food_overall_5y_pct']}% "
            f"(1y +{v['food_overall_1y_pct']}%) vs WPI +{v['wpi_5y_pct']}% (gap {v['food_vs_wage_gap_pp']:+}pp)"
        )
    print("  ABARES Farm-Gate vs Retail Shelf (4y 2021-22 -> 2025-26):")
    for cm in res["farm_gate_vs_retail"]["commodities"]:
        print(
            f"    - {cm['farm_commodity']:34s}: farm {cm['farm_4y_pct']:+}% "
            f"(trough {cm['farm_trough_fy']} {cm['farm_trough_vs_2122_pct']:+}% vs retail {cm['retail_at_farm_trough_vs_2122_pct']:+}%) | "
            f"retail {cm['retail_4y_pct']:+}% (diff {cm['retail_minus_farm_4y_pp']:+}pp)"
        )
    nt = res["regional_remote_basket"]["nt_average"]
    print(
        f"  NT Market Basket 2023 (HFB): Supermarket ${nt['supermarket_hfb_aud']:.0f} vs "
        f"Remote Store ${nt['remote_store_hfb_aud']:.0f} (+{nt['remote_vs_supermarket_hfb_pct']}%)"
    )


if __name__ == "__main__":
    main()
