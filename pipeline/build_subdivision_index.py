#!/usr/bin/env python3
"""Universal Sub-Division Heat-Map & Local Spread Compiler for openabundance.au.

Compiles EVERY cached sub-electorate dataset in the repository (zero external
scraping) into a single compact, fast index (`data/processed/subdivision_index.json`)
supporting clipped local heat-map gradients and within-electorate spread cards:

  1. SA2 grain (~2,336 SA2s, ASGS 2021):
     - DEWR SALM Jun 2026 unemployment rate & labour force
     - ABS Annual ERP 2025 population & 1-year growth
     - ABS BA_SA2 12-month dwelling approvals (rate /1k, growth ratio, higher-density %)
     - ABS SEIFA 2021 IRSAD & IEO − IER
  2. Postcode (POA) grain (~2,560 postcodes, ASGS 2021):
     - ATO FY 2023–24 Table 25 & Table 6B income, mean/median skew, negative gearing, HELP debt
     - CER Rooftop Solar & Home Battery totals and adoption intensity
     - NSW Fair Trading (Oct 2026) & SA CBS (Jun 2026) open rental bonds + local rent/wage burden
  3. SA3 grain (~334 SA3s, population-weighted centroids derived from 5-digit SA2 prefixes):
     - NHWDS 2025 Clinical GP FTE per 100k
     - AIHW PHC-019 2024–25 GP & Specialist out-of-pocket gaps, GP visits/person, GP workload
     - AIHW MORT 2020–2024 Potentially Avoidable Deaths (age-standardised rate /100k)
  4. Point-level facilities & schools:
     - AIHW public hospitals (lat/lon + ED 4hr % / elective wait days)
     - ACARA 2025 schools (auto-merged whenever `data/cache/education/schools_points_2025.json` exists)

Outputs:
  - `/Users/kaity/src/baseline-abundance/data/processed/subdivision_index.json` (`0644`)
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    CACHE_DIR,
    PROCESSED_DIR,
    atomic_write_text,
    fetch_cached_bytes,
    utc_now_iso,
)
import fetch_housing_living_floor as hlf  # noqa: E402
import fetch_income_labour as il  # noqa: E402
import ingest_building_approvals as ba  # noqa: E402
import ingest_medicare_health as mh  # noqa: E402

OUTPUT_PATH = PROCESSED_DIR / "subdivision_index.json"
DIVISIONS_PATH = PROCESSED_DIR / "divisions_dataset.json"
HEALTH_ENV_PATH = PROCESSED_DIR / "health_env_integrity.json"

SA2_GEOJSON_PATH = CACHE_DIR / "building_approvals" / "abs_asgs2021_sa2.geojson"
SA2_WEIGHTS_PATH = CACHE_DIR / "building_approvals" / "sa2_to_ced2025_weights.json"
POA_GEOJSON_PATH = CACHE_DIR / "physical_energy" / "abs_asgs2021_poa.geojson"
POA_WEIGHTS_PATH = CACHE_DIR / "physical_energy" / "poa_to_ced2025_weights.json"

SALM_CSV_PATH = CACHE_DIR / "income_labour" / "salm_sa2_jun2026.csv"
ERP_SA2_CSV_PATH = CACHE_DIR / "housing_living_floor" / "ABS_ERP_SA2.csv"
SEIFA_SA2_CSV_PATH = CACHE_DIR / "wave3_mobility" / "ABS_SEIFA2021_SA2.csv"
NSW_BONDS_XLSX_PATH = CACHE_DIR / "housing_living_floor" / "nsw_bonds_2026_10.xlsx"
SA_RENTS_XLSX_PATH = CACHE_DIR / "housing_living_floor" / "sa_rents_2026_06.xlsx"

CER_DIR = CACHE_DIR / "physical_energy"
POA_DWELLINGS_CSV_PATH = CER_DIR / "abs_poa_dwellings_2021.csv"
ABS_POA_DWELLINGS_URL = "https://data.api.abs.gov.au/rest/data/ABS,C21_G37_POA,1.0.0/_T._T..POA."
AIHW_UNITS_PATH = CACHE_DIR / "health_env" / "aihw_reporting_units.json"
SCHOOLS_POINTS_PATH = CACHE_DIR / "education" / "schools_points_2025.json"
FUEL_POINTS_PATH = CACHE_DIR / "fuel" / "fuel_points.json"

MIN_WAGE_WEEKLY_AUD = 1004.90
JOBSEEKER_SOLO_WEEKLY_AUD = 524.35

# Maps /map layer_id -> sub-division grain, metric key, display label, and unit.
# Frontend reads this dictionary directly to enable clipped sub-division heat-map gradients.
METRIC_GRAIN_MAP: Dict[str, Dict[str, str]] = {
    # --- SA2 grain ---
    "unemployment_rate_pct": {
        "grain": "sa2",
        "field": "unemployment_rate_pct",
        "label": "Local SA2 Unemployment Rate (Jun 2026)",
        "unit": "%",
    },
    "approvals_per_1k_residents": {
        "grain": "sa2",
        "field": "approvals_per_1k_residents",
        "label": "SA2 New Homes Approved (12m / 1k residents)",
        "unit": "/1k residents",
    },
    "housing_approvals_rate": {
        "grain": "sa2",
        "field": "approvals_per_1k_residents",
        "label": "SA2 New Homes Approved (12m / 1k residents)",
        "unit": "/1k residents",
    },
    "new_residents_per_approved_home": {
        "grain": "sa2",
        "field": "new_residents_per_approved_home",
        "label": "SA2 Population Growth per Approved Home",
        "unit": "residents/home",
    },
    "higher_density_share": {
        "grain": "sa2",
        "field": "higher_density_share_pct",
        "label": "SA2 Higher-Density Approval Share (%)",
        "unit": "%",
    },
    "seifa_irsad": {
        "grain": "sa2",
        "field": "seifa_irsad",
        "label": "SA2 SEIFA Advantage/Disadvantage (IRSAD)",
        "unit": "score",
    },
    "seifa_ieo_minus_ier": {
        "grain": "sa2",
        "field": "seifa_ieo_minus_ier",
        "label": "SA2 Education vs. Wealth Split (IEO − IER)",
        "unit": "pts",
    },
    # --- Postcode (POA) grain ---
    "median_taxable_income_aud": {
        "grain": "poa",
        "field": "median_taxable_income_aud",
        "label": "Postcode Median Taxable Income (FY 2023–24)",
        "unit": "AUD",
    },
    "mean_to_median_income_ratio": {
        "grain": "poa",
        "field": "mean_to_median_income_ratio",
        "label": "Postcode Mean ÷ Median Income Skew",
        "unit": "×",
    },
    "net_rent_loss_share_pct": {
        "grain": "poa",
        "field": "net_rent_loss_share_pct",
        "label": "Postcode Negatively Geared Landlords (%)",
        "unit": "%",
    },
    "local_rent_to_local_wage_pct": {
        "grain": "poa",
        "field": "local_rent_to_local_wage_pct",
        "label": "Postcode 2026 Rent ÷ Local Median Wage (%)",
        "unit": "%",
    },
    "min_wage_rent_share_pct": {
        "grain": "poa",
        "field": "min_wage_rent_share_pct",
        "label": "Postcode 2026 Rent % of Minimum Wage",
        "unit": "%",
    },
    "jobseeker_solo_rent_share_pct": {
        "grain": "poa",
        "field": "jobseeker_solo_rent_share_pct",
        "label": "Postcode 2026 Rent % of Solo JobSeeker",
        "unit": "%",
    },
    "solar_per_dwelling": {
        "grain": "poa",
        "field": "solar_kw_per_dwelling",
        "label": "Postcode Rooftop Solar (kW / dwelling)",
        "unit": "kW/dw",
    },
    "battery_per_dwelling": {
        "grain": "poa",
        "field": "battery_wh_per_dwelling",
        "label": "Postcode Home Battery (Wh / dwelling)",
        "unit": "Wh/dw",
    },
    # --- SA3 grain ---
    "gp_fte_per_100k": {
        "grain": "sa3",
        "field": "gp_fte_per_100k",
        "label": "SA3 Clinical GPs per 100k Residents",
        "unit": "/100k",
    },
    "gp_avg_oop_aud": {
        "grain": "sa3",
        "field": "gp_avg_oop_aud",
        "label": "SA3 Medicare GP Out-of-Pocket Gap",
        "unit": "AUD",
    },
    "specialist_avg_oop_aud": {
        "grain": "sa3",
        "field": "specialist_avg_oop_aud",
        "label": "SA3 Specialist Out-of-Pocket Gap",
        "unit": "AUD",
    },
    "gp_services_per_person": {
        "grain": "sa3",
        "field": "gp_services_per_person",
        "label": "SA3 Annual GP Visits per Person",
        "unit": "visits/yr",
    },
    "gp_visits_per_gp_fte_per_week": {
        "grain": "sa3",
        "field": "gp_visits_per_gp_fte_per_week",
        "label": "SA3 Weekly Resident GP Visits per GP FTE",
        "unit": "visits/wk",
    },
    "pad_asr_per_100k": {
        "grain": "sa3",
        "field": "pad_asr_per_100k",
        "label": "SA3 Potentially Avoidable Deaths (/100k ASR)",
        "unit": "/100k",
    },
    # --- School point grain (active when ACARA schools_points_2025.json is merged) ---
    "weighted_mean_icsea": {
        "grain": "school",
        "field": "icsea",
        "label": "School ICSEA Socio-Educational Index (ACARA 2025)",
        "unit": "ICSEA",
    },
    "student_teacher_ratio_all": {
        "grain": "school",
        "field": "str_ratio",
        "label": "School Student-to-Teacher Ratio (ACARA 2025)",
        "unit": "students/FTE",
    },
    "bottom_sea_quarter_pct": {
        "grain": "school",
        "field": "bottom_sea_pct",
        "label": "School Bottom SEA Quarter Students (%)",
        "unit": "%",
    },
    # --- Fuel station point grain (active when fuel_points.json is merged) ---
    "ulp_median_cpl": {
        "grain": "fuel",
        "field": "ulp_cpl",
        "label": "Local Service Station ULP Price (c/L)",
        "unit": "c/L",
    },
    "ulp_margin_above_tgp_cpl": {
        "grain": "fuel",
        "field": "margin_cpl",
        "label": "Local Station Gross Retail Margin Above AIP TGP (c/L)",
        "unit": "c/L",
    },
}


# ---------------------------------------------------------------------------
# Geometry centroid helpers (pure stdlib shoelace centroid on largest ring)
# ---------------------------------------------------------------------------


def _ring_area_and_centroid(ring: List[List[float]]) -> Tuple[float, float, float]:
    """Return (abs_area, cx, cy) for a GeoJSON linear ring via the shoelace formula."""
    n = len(ring)
    if n < 3:
        if not ring:
            return 0.0, 0.0, 0.0
        return 0.0, ring[0][0], ring[0][1]
    a2 = 0.0
    cx = 0.0
    cy = 0.0
    for i in range(n - 1):
        x0, y0 = ring[i][0], ring[i][1]
        x1, y1 = ring[i + 1][0], ring[i + 1][1]
        cross = x0 * y1 - x1 * y0
        a2 += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if abs(a2) < 1e-12:
        xs = [pt[0] for pt in ring]
        ys = [pt[1] for pt in ring]
        return 0.0, sum(xs) / len(xs), sum(ys) / len(ys)
    return abs(a2) * 0.5, cx / (3.0 * a2), cy / (3.0 * a2)


def _geom_centroid(geom: Optional[Dict[str, Any]]) -> Optional[Tuple[float, float]]:
    """Return (lat, lon) centroid of the largest ring in a Polygon/MultiPolygon."""
    if not isinstance(geom, dict):
        return None
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    if gtype == "Point" and len(coords) >= 2:
        return round(float(coords[1]), 4), round(float(coords[0]), 4)
    rings: List[List[List[float]]] = []
    if gtype == "Polygon" and coords and coords[0]:
        rings.append(coords[0])
    elif gtype == "MultiPolygon":
        for poly in coords:
            if poly and poly[0]:
                rings.append(poly[0])
    if not rings:
        return None
    best_area = -1.0
    best_cx, best_cy = 0.0, 0.0
    for r in rings:
        area, cx, cy = _ring_area_and_centroid(r)
        if area > best_area:
            best_area = area
            best_cx, best_cy = cx, cy
    return round(best_cy, 4), round(best_cx, 4)


def _parse_num(raw: Any) -> Optional[float]:
    if raw is None:
        return None
    s = str(raw).strip().replace(",", "").replace("$", "").replace("%", "")
    if not s or s in ("-", "n/a", "N/A", "na", "NA", "np", "NP", ".."):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _clean_dict(d: Dict[str, Any]) -> Dict[str, Any]:
    """Drop None values to keep JSON payload compact."""
    return {k: v for k, v in d.items() if v is not None}


# ---------------------------------------------------------------------------
# 1. SA2 parsers (GeoJSON centroids, SALM, ERP, BA_SA2, SEIFA)
# ---------------------------------------------------------------------------


def load_sa2_centroids() -> Dict[str, Dict[str, Any]]:
    gj = json.loads(SA2_GEOJSON_PATH.read_text(encoding="utf-8"))
    out: Dict[str, Dict[str, Any]] = {}
    for feat in gj.get("features") or []:
        props = feat.get("properties") or {}
        code = str(props.get("sa2_code_2021") or "").strip()
        name = str(props.get("sa2_name_2021") or code).strip()
        if not code:
            continue
        cent = _geom_centroid(feat.get("geometry"))
        if cent:
            out[code] = {"code": code, "name": name, "lat": cent[0], "lon": cent[1]}
    return out


def parse_salm_sa2() -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    if not SALM_CSV_PATH.exists():
        return out
    with SALM_CSV_PATH.open("r", encoding="utf-8-sig", errors="replace") as f:
        r = csv.reader(f)
        hdr = None
        for row in r:
            if row and row[0].strip() == "Data Item":
                hdr = row
                break
        if not hdr:
            return out
        idx = len(hdr) - 1
        unemp: Dict[str, float] = {}
        lf: Dict[str, float] = {}
        for row in r:
            if len(row) <= idx:
                continue
            item = row[0].strip()
            code = row[2].strip()
            val = _parse_num(row[idx])
            if not code or val is None:
                continue
            if item == "Smoothed unemployment (persons)":
                unemp[code] = val
            elif item == "Smoothed labour force (persons)":
                lf[code] = val
        for code, lf_v in lf.items():
            if code in unemp and lf_v > 0:
                u_v = unemp[code]
                out[code] = {
                    "unemployment_rate_pct": round((u_v / lf_v) * 100.0, 2),
                    "unemployed_persons": int(round(u_v)),
                    "labour_force_persons": int(round(lf_v)),
                }
    return out


def parse_erp_sa2() -> Dict[str, Dict[str, Any]]:
    by_code_yr: Dict[str, Dict[str, float]] = defaultdict(dict)
    if not ERP_SA2_CSV_PATH.exists():
        return {}
    with ERP_SA2_CSV_PATH.open("r", encoding="utf-8-sig", errors="replace") as f:
        reader = csv.DictReader(f)
        fn = reader.fieldnames or []
        c_rt = next((c for c in fn if c.startswith("REGION_TYPE")), "REGION_TYPE")
        c_reg = next((c for c in fn if c.startswith("ASGS_2021")), "ASGS_2021")
        c_tp = next((c for c in fn if c.startswith("TIME_PERIOD")), "TIME_PERIOD")
        c_val = next((c for c in fn if c.startswith("OBS_VALUE")), "OBS_VALUE")
        for row in reader:
            rt = (row.get(c_rt) or "").split(":")[0].strip()
            if rt != "SA2":
                continue
            code = (row.get(c_reg) or "").split(":")[0].strip()
            yr = (row.get(c_tp) or "").strip()
            val = _parse_num(row.get(c_val))
            if code and yr in ("2024", "2025") and val is not None:
                by_code_yr[code][yr] = val

    out: Dict[str, Dict[str, Any]] = {}
    for code, ymap in by_code_yr.items():
        e25 = ymap.get("2025")
        e24 = ymap.get("2024")
        if e25 is None:
            continue
        g1y = round(e25 - e24) if e24 is not None else None
        g1y_pct = round(((e25 - e24) / e24) * 100.0, 2) if (e24 and e24 > 0) else None
        out[code] = {
            "erp_2025": int(round(e25)),
            "erp_growth_1y": int(g1y) if g1y is not None else None,
            "erp_growth_1y_pct": g1y_pct,
        }
    return out


def parse_seifa_sa2() -> Dict[str, Dict[str, Any]]:
    raw_scores: Dict[str, Dict[str, float]] = defaultdict(dict)
    if not SEIFA_SA2_CSV_PATH.exists():
        return {}
    with SEIFA_SA2_CSV_PATH.open("r", encoding="utf-8-sig", errors="replace") as f:
        reader = csv.DictReader(f)
        fn = reader.fieldnames or []
        c_reg = next((c for c in fn if c.startswith("ASGS_2021")), "ASGS_2021")
        c_idx = next((c for c in fn if c.startswith("SEIFAINDEXTYPE")), "SEIFAINDEXTYPE")
        c_meas = next((c for c in fn if c.startswith("SEIFA_MEASURE")), "SEIFA_MEASURE")
        c_val = next((c for c in fn if c.startswith("OBS_VALUE")), "OBS_VALUE")
        for row in reader:
            meas = (row.get(c_meas) or "").split(":")[0].strip()
            if meas != "SCORE":
                continue
            itype = (row.get(c_idx) or "").split(":")[0].strip()
            if itype not in ("IRSAD", "IEO", "IER"):
                continue
            code = (row.get(c_reg) or "").split(":")[0].strip()
            val = _parse_num(row.get(c_val))
            if code and val is not None:
                raw_scores[code][itype] = val

    out: Dict[str, Dict[str, Any]] = {}
    for code, sc in raw_scores.items():
        irsad = round(sc["IRSAD"], 1) if "IRSAD" in sc else None
        diff = round(sc["IEO"] - sc["IER"], 1) if ("IEO" in sc and "IER" in sc) else None
        out[code] = {"seifa_irsad": irsad, "seifa_ieo_minus_ier": diff}
    return out


# ---------------------------------------------------------------------------
# 2. POA parsers (GeoJSON centroids, ATO, CER, NSW/SA 2026 Rental Bonds)
# ---------------------------------------------------------------------------


def load_poa_centroids() -> Dict[str, Dict[str, Any]]:
    gj = json.loads(POA_GEOJSON_PATH.read_text(encoding="utf-8"))
    out: Dict[str, Dict[str, Any]] = {}
    for feat in gj.get("features") or []:
        props = feat.get("properties") or {}
        code = str(props.get("poa_code_2021") or "").strip().zfill(4)
        if not code or not code.isdigit():
            continue
        cent = _geom_centroid(feat.get("geometry"))
        if cent:
            out[code] = {"code": code, "name": f"POA {code}", "lat": cent[0], "lon": cent[1]}
    return out


def load_poa_dwellings(force: bool = False) -> Dict[str, int]:
    """Load official ABS Census 2021 occupied private dwellings per Postcode (C21_G37_POA)."""
    raw = fetch_cached_bytes(
        ABS_POA_DWELLINGS_URL,
        POA_DWELLINGS_CSV_PATH,
        force=force,
        timeout=90,
        retries=3,
        headers={"Accept": "application/vnd.sdmx.data+csv;labels=both"},
    )
    text = raw.decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    fields = list(reader.fieldnames or [])
    col_ten = next((c for c in fields if c.startswith("TENLLD")), "TENLLD: Tenure and landlord type")
    col_strd = next((c for c in fields if c.startswith("STRD")), "STRD: Dwelling structure")
    col_reg = next((c for c in fields if c.startswith("REGION:") or c == "REGION"), "REGION: Region")
    col_val = next((c for c in fields if c.startswith("OBS_VALUE")), "OBS_VALUE")

    out: Dict[str, int] = {}
    for row in reader:
        ten_code = (row.get(col_ten) or "").split(":", 1)[0].strip()
        strd_code = (row.get(col_strd) or "").split(":", 1)[0].strip()
        if ten_code != "_T" or strd_code != "_T":
            continue
        raw_reg = (row.get(col_reg) or "").split(":", 1)[0].strip()
        if raw_reg.upper().startswith("POA"):
            raw_reg = raw_reg[3:]
        if not raw_reg.isdigit():
            continue
        pc = raw_reg.zfill(4)
        val_str = (row.get(col_val) or "").strip()
        if not val_str:
            continue
        try:
            out[pc] = int(round(float(val_str)))
        except ValueError:
            continue
    return out


def _read_cer_total_by_postcode(path: Path) -> Dict[str, float]:
    out: Dict[str, float] = {}
    if not path.exists():
        return out
    with path.open("r", encoding="utf-8-sig", errors="replace") as f:
        r = csv.reader(f)
        hdr = next(r, [])
        if not hdr:
            return out
        tot_idx = len(hdr) - 1
        for row in r:
            if len(row) <= tot_idx:
                continue
            pc = re.sub(r"\D+", "", row[0].strip())
            if not pc or len(pc) > 4 or pc == "0000":
                continue
            val = _parse_num(row[tot_idx])
            if val is not None:
                out[pc.zfill(4)] = val
    return out


def parse_cer_by_postcode() -> Dict[str, Dict[str, Any]]:
    sol_kw = _read_cer_total_by_postcode(CER_DIR / "cer_solar_capacity_kw.csv")
    sol_cnt = _read_cer_total_by_postcode(CER_DIR / "cer_solar_installs.csv")
    bat_kwh = _read_cer_total_by_postcode(CER_DIR / "cer_battery_capacity_kwh.csv")
    bat_cnt = _read_cer_total_by_postcode(CER_DIR / "cer_battery_installs.csv")
    all_pcs = set(sol_kw) | set(bat_kwh)
    out: Dict[str, Dict[str, Any]] = {}
    for pc in all_pcs:
        skw = sol_kw.get(pc, 0.0)
        sc = sol_cnt.get(pc, 0.0)
        bkwh = bat_kwh.get(pc, 0.0)
        bc = bat_cnt.get(pc, 0.0)
        out[pc] = {
            "solar_kw_total": round(skw, 1),
            "solar_installs": int(round(sc)),
            "battery_kwh_total": round(bkwh, 1),
            "battery_to_solar_pct": round((bc / sc) * 100.0, 2) if sc > 0 else None,
        }
    return out


def parse_open_bonds_by_postcode() -> Dict[str, float]:
    """Return 2026 median weekly rent per postcode for NSW (Oct 2026) and SA (Jun 2026)."""
    rents: Dict[str, float] = {}
    # NSW Fair Trading Oct 2026
    if NSW_BONDS_XLSX_PATH.exists():
        nsw_lists: Dict[str, List[float]] = defaultdict(list)
        for rnum, row in hlf.iter_xlsx_rows(NSW_BONDS_XLSX_PATH, "Oct26 Rental Bond Lodgments", max_col=5):
            if rnum <= 3:
                continue
            pc = str(row.get(1, "")).strip().zfill(4)
            rent = _parse_num(row.get(4))
            if pc.isdigit() and rent is not None and 50 <= rent <= 10000:
                nsw_lists[pc].append(rent)
        for pc, vals in nsw_lists.items():
            if len(vals) >= 3:
                rents[pc] = round(statistics.median(vals), 0)

    # SA CBS Apr-Jun 2026
    if SA_RENTS_XLSX_PATH.exists():
        for rnum, row in hlf.iter_xlsx_rows(SA_RENTS_XLSX_PATH, "PC", max_col=28):
            if rnum < 19:
                continue
            pc = str(row.get(0, "")).strip()
            if not pc.isdigit() or len(pc) != 4:
                continue
            med = _parse_num(row.get(26))
            if med is not None and 50 <= med <= 10000:
                rents[pc] = round(med, 0)
    return rents


# ---------------------------------------------------------------------------
# 3. SA3 centroids & Medicare/Health/Mortality metrics
# ---------------------------------------------------------------------------


def build_sa3_data(
    sa2_centroids: Dict[str, Dict[str, Any]],
    sa2_erp: Dict[str, Dict[str, Any]],
    sa2_weights: Dict[str, Dict[str, float]],
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, float]]]:
    """Derive pop-weighted SA3 centroids & SA3->CED weights from SA2 prefix + parse Medicare/MORT."""
    # Derive SA3 centroids and SA3 -> CED weights from 5-digit SA2 prefix
    sa3_lat_num: Dict[str, float] = defaultdict(float)
    sa3_lon_num: Dict[str, float] = defaultdict(float)
    sa3_pop_sum: Dict[str, float] = defaultdict(float)
    sa3_div_mass: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
    sa3_tot_mass: Dict[str, float] = defaultdict(float)

    for sa2_code, cinfo in sa2_centroids.items():
        if len(sa2_code) < 5:
            continue
        sa3_code = sa2_code[:5]
        pop = float((sa2_erp.get(sa2_code) or {}).get("erp_2025") or 1.0)
        if pop <= 0:
            pop = 1.0
        sa3_lat_num[sa3_code] += cinfo["lat"] * pop
        sa3_lon_num[sa3_code] += cinfo["lon"] * pop
        sa3_pop_sum[sa3_code] += pop

        wmap = sa2_weights.get(sa2_code) or {}
        for dkey, sw in wmap.items():
            if sw > 0:
                sa3_div_mass[sa3_code][dkey] += pop * sw
                sa3_tot_mass[sa3_code] += pop * sw

    sa3_weights: Dict[str, Dict[str, float]] = {}
    for sa3_code, dmap in sa3_div_mass.items():
        tot = sa3_tot_mass[sa3_code]
        if tot > 0:
            sa3_weights[sa3_code] = {dk: round(m / tot, 6) for dk, m in dmap.items()}

    # Parse AIHW PHC-019, HWD GP FTE, and AIHW MORT SA3 using existing battle-tested parsers
    phc_sa3, phc_erp, sa3_names = mh.parse_aihw_phc019_2425(mh.CACHE_DIR / "aihw_phc019_2324_2425.zip")
    sa3_name_to_code = {v.strip().lower(): k for k, v in sa3_names.items()}
    hwd_sa3, _hwd_yr, _ = mh.parse_hwd_gp_sa3(mh.CACHE_DIR / "hwd_gp_sa3.csv", sa3_name_to_code)
    mort_sa3 = mh.parse_aihw_mort_sa3(mh.CACHE_DIR / "aihw_mort_sa3_2020_2024.xlsx")

    sa3_records: Dict[str, Dict[str, Any]] = {}
    for sa3_code, psum in sa3_pop_sum.items():
        if psum <= 0:
            continue
        lat = round(sa3_lat_num[sa3_code] / psum, 4)
        lon = round(sa3_lon_num[sa3_code] / psum, 4)
        name = sa3_names.get(sa3_code) or f"SA3 {sa3_code}"

        p = phc_sa3.get(sa3_code) or {}
        gp = p.get("gp_total") or {}
        sp = p.get("specialist_total") or {}
        hwd = hwd_sa3.get(sa3_code) or {}
        mort = mort_sa3.get(sa3_code) or {}

        gp_services = gp.get("services")
        gp_fees = gp.get("fees_aud")
        gp_bens = gp.get("benefits_aud")
        gp_oop = (
            round((gp_fees - gp_bens) / gp_services, 2)
            if (gp_services and gp_services > 0 and gp_fees is not None and gp_bens is not None)
            else None
        )

        sp_services = sp.get("services")
        sp_fees = sp.get("fees_aud")
        sp_bens = sp.get("benefits_aud")
        sp_oop = (
            round((sp_fees - sp_bens) / sp_services, 2)
            if (sp_services and sp_services > 0 and sp_fees is not None and sp_bens is not None)
            else None
        )

        erp_sa3 = gp.get("erp") or (phc_erp.get(sa3_code) if isinstance(phc_erp.get(sa3_code), (int, float)) else None) or psum
        gp_per_person = round(gp_services / erp_sa3, 2) if (gp_services and erp_sa3 and erp_sa3 > 0) else None

        gp_fte_rate = hwd.get("gp_fte_per_100k")
        gp_fte_cnt = hwd.get("gp_fte")
        if gp_fte_rate is None and gp_fte_cnt and erp_sa3 and erp_sa3 > 0:
            gp_fte_rate = round((gp_fte_cnt / erp_sa3) * 100000.0, 1)
        elif gp_fte_rate is not None:
            gp_fte_rate = round(float(gp_fte_rate), 1)

        gp_workload = (
            round((gp_services / 52.0) / gp_fte_cnt, 1)
            if (gp_services and gp_fte_cnt and gp_fte_cnt > 0)
            else None
        )

        pad_asr = mort.get("pad_asr_per_100k")
        if pad_asr is not None:
            pad_asr = round(float(pad_asr), 1)

        m = _clean_dict(
            {
                "gp_fte_per_100k": gp_fte_rate,
                "gp_avg_oop_aud": gp_oop,
                "specialist_avg_oop_aud": sp_oop,
                "gp_services_per_person": gp_per_person,
                "gp_visits_per_gp_fte_per_week": gp_workload,
                "pad_asr_per_100k": pad_asr,
            }
        )
        if m:
            sa3_records[sa3_code] = {
                "code": sa3_code,
                "name": name,
                "lat": lat,
                "lon": lon,
                "m": m,
            }
    return sa3_records, sa3_weights


# ---------------------------------------------------------------------------
# 4. Point-level Hospitals & ACARA 2025 Schools
# ---------------------------------------------------------------------------


def load_hospitals_by_division() -> Dict[str, List[Dict[str, Any]]]:
    """Build compact per-division hospital points (with lat/lon + ED/elective wait)."""
    if not HEALTH_ENV_PATH.exists():
        return {}
    hei = json.loads(HEALTH_ENV_PATH.read_text(encoding="utf-8"))
    coords_by_code: Dict[str, Tuple[float, float]] = {}
    if AIHW_UNITS_PATH.exists():
        raw_u = json.loads(AIHW_UNITS_PATH.read_text(encoding="utf-8"))
        units = raw_u.get("result") if isinstance(raw_u, dict) else raw_u
        if isinstance(units, list):
            for u in units:
                if not isinstance(u, dict):
                    continue
                code = str(u.get("code") or "").strip()
                lat = _parse_num(u.get("latitude"))
                lon = _parse_num(u.get("longitude"))
                if code and lat is not None and lon is not None:
                    coords_by_code[code] = (round(lat, 4), round(lon, 4))

    out: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for dkey, rec in (hei.get("by_division_key") or {}).items():
        hosp_obj = rec.get("hospitals") or {}
        for h in hosp_obj.get("list") or hosp_obj.get("items") or []:
            code = str(h.get("code") or "").strip()
            lat = _parse_num(h.get("lat") or h.get("latitude"))
            lon = _parse_num(h.get("lon") or h.get("lng") or h.get("longitude"))
            if (lat is None or lon is None) and code in coords_by_code:
                lat, lon = coords_by_code[code]
            if lat is None or lon is None:
                continue
            item = _clean_dict(
                {
                    "name": h.get("name"),
                    "lat": round(lat, 4),
                    "lon": round(lon, 4),
                    "ed_4hr_pct": h.get("ed_4hr_pct"),
                    "elective_wait_days": h.get("elective_median_wait_days"),
                }
            )
            out[dkey].append(item)
    return dict(out)


def load_schools_by_division() -> Tuple[Dict[str, List[Dict[str, Any]]], int]:
    """Auto-merge ACARA 2025 school points whenever `schools_points_2025.json` is present."""
    if not SCHOOLS_POINTS_PATH.exists():
        return {}, 0
    raw = json.loads(SCHOOLS_POINTS_PATH.read_text(encoding="utf-8"))
    pts = raw if isinstance(raw, list) else (raw.get("schools") or raw.get("points") or [])
    by_div: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    total = 0
    for s in pts:
        if not isinstance(s, dict):
            continue
        dkey = str(s.get("div") or s.get("division_key") or "").strip()
        lat = _parse_num(s.get("lat"))
        lon = _parse_num(s.get("lon") or s.get("lng"))
        if not dkey or lat is None or lon is None:
            continue
        m = _clean_dict(
            {
                "icsea": _parse_num(s.get("icsea")),
                "str_ratio": _parse_num(s.get("str_ratio")),
                "bottom_sea_pct": _parse_num(s.get("bottom_sea_pct")),
            }
        )
        # Round metric numbers cleanly
        if "icsea" in m:
            m["icsea"] = int(round(m["icsea"]))
        if "str_ratio" in m:
            m["str_ratio"] = round(m["str_ratio"], 1)
        if "bottom_sea_pct" in m:
            m["bottom_sea_pct"] = round(m["bottom_sea_pct"], 1)

        enrol = _parse_num(s.get("enrolments"))
        by_div[dkey].append(
            _clean_dict(
                {
                    "name": s.get("name"),
                    "sector": s.get("sector"),
                    "lat": round(lat, 4),
                    "lon": round(lon, 4),
                    "enrolments": int(round(enrol)) if enrol is not None else None,
                    "m": m,
                }
            )
        )
        total += 1
    return dict(by_div), total


def load_fuel_stations_by_division() -> Tuple[Dict[str, List[Dict[str, Any]]], int]:
    """Auto-merge service station points whenever `data/cache/fuel/fuel_points.json` exists."""
    if not FUEL_POINTS_PATH.exists():
        return {}, 0
    raw = json.loads(FUEL_POINTS_PATH.read_text(encoding="utf-8"))
    pts = raw if isinstance(raw, list) else (raw.get("stations") or raw.get("points") or [])
    by_div: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    total = 0
    for st in pts:
        if not isinstance(st, dict):
            continue
        dkey = str(st.get("div") or st.get("division_key") or "").strip()
        lat = _parse_num(st.get("lat"))
        lon = _parse_num(st.get("lon") or st.get("lng"))
        if not dkey or lat is None or lon is None:
            continue
        ulp = _parse_num(st.get("ulp_cpl"))
        margin = _parse_num(st.get("margin_cpl"))
        m = _clean_dict(
            {
                "ulp_cpl": round(ulp, 1) if ulp is not None else None,
                "margin_cpl": round(margin, 1) if margin is not None else None,
            }
        )
        if not m:
            continue
        by_div[dkey].append(
            _clean_dict(
                {
                    "name": st.get("name"),
                    "brand": st.get("brand"),
                    "suburb": st.get("suburb"),
                    "lat": round(lat, 4),
                    "lon": round(lon, 4),
                    "m": m,
                }
            )
        )
        total += 1
    return dict(by_div), total


# ---------------------------------------------------------------------------
# Main compiler
# ---------------------------------------------------------------------------


def _compute_spreads(
    sa2_list: List[Dict[str, Any]],
    poa_list: List[Dict[str, Any]],
    sa3_list: List[Dict[str, Any]],
    school_list: List[Dict[str, Any]],
    fuel_list: List[Dict[str, Any]],
) -> Dict[str, Dict[str, Any]]:
    """Precompute min/max/median within-electorate spread for every supported layer_id."""
    grain_lists = {
        "sa2": sa2_list,
        "poa": poa_list,
        "sa3": sa3_list,
        "school": school_list,
        "fuel": fuel_list,
    }
    spreads: Dict[str, Dict[str, Any]] = {}
    for layer_id, spec in METRIC_GRAIN_MAP.items():
        grain = spec["grain"]
        field = spec["field"]
        items = grain_lists.get(grain) or []
        pts: List[Tuple[float, str]] = []
        for it in items:
            v = (it.get("m") or {}).get(field)
            if v is not None:
                pts.append((float(v), str(it.get("name") or it.get("code") or "")))
        if not pts:
            continue
        pts.sort(key=lambda x: x[0])
        min_v, min_n = pts[0]
        max_v, max_n = pts[-1]
        med_v = round(statistics.median(p[0] for p in pts), 2)
        spreads[layer_id] = {
            "grain": grain,
            "count": len(pts),
            "min": {"name": min_n, "val": min_v},
            "max": {"name": max_n, "val": max_v},
            "median_val": med_v,
        }
    return spreads


def build_subdivision_index() -> Dict[str, Any]:
    divs_meta = json.loads(DIVISIONS_PATH.read_text(encoding="utf-8"))["divisions"]
    div_keys = sorted(divs_meta.keys())

    sa2_weights = json.loads(SA2_WEIGHTS_PATH.read_text(encoding="utf-8"))["weights"]
    poa_weights = json.loads(POA_WEIGHTS_PATH.read_text(encoding="utf-8"))["weights"]

    # 1. SA2 layer
    sa2_centroids = load_sa2_centroids()
    sa2_salm = parse_salm_sa2()
    sa2_erp = parse_erp_sa2()
    sa2_ba, _ba_months = ba.fetch_ba_sa2_csv(force=False)
    sa2_seifa = parse_seifa_sa2()

    sa2_by_div: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    sa2_count_included = 0

    for code, cinfo in sa2_centroids.items():
        wmap = sa2_weights.get(code)
        if not wmap:
            continue
        salm = sa2_salm.get(code) or {}
        erp = sa2_erp.get(code) or {}
        b = sa2_ba.get(code) or {}
        sf = sa2_seifa.get(code) or {}

        pop25 = erp.get("erp_2025")
        g1y = erp.get("erp_growth_1y")
        ba_tot = b.get("total")
        ba_houses = b.get("houses")
        ba_tot_int = int(round(ba_tot)) if ba_tot is not None else None
        app_per_1k = (
            round((ba_tot / pop25) * 1000.0, 2)
            if (ba_tot is not None and pop25 and pop25 >= 200)
            else None
        )
        new_res_per_home = (
            round(g1y / ba_tot, 2)
            if (g1y is not None and g1y > 0 and ba_tot is not None and ba_tot >= 5)
            else None
        )
        hd_share = (
            round(((ba_tot - (ba_houses or 0.0)) / ba_tot) * 100.0, 1)
            if (ba_tot is not None and ba_tot >= 5 and ba_houses is not None)
            else None
        )

        m = _clean_dict(
            {
                "unemployment_rate_pct": salm.get("unemployment_rate_pct"),
                "unemployed_persons": salm.get("unemployed_persons"),
                "labour_force_persons": salm.get("labour_force_persons"),
                "erp_growth_1y": g1y,
                "erp_growth_1y_pct": erp.get("erp_growth_1y_pct"),
                "dwellings_approved_12m": ba_tot_int,
                "approvals_per_1k_residents": app_per_1k,
                "new_residents_per_approved_home": new_res_per_home,
                "higher_density_share_pct": hd_share,
                "seifa_irsad": sf.get("seifa_irsad"),
                "seifa_ieo_minus_ier": sf.get("seifa_ieo_minus_ier"),
            }
        )
        if not m:
            continue
        sa2_count_included += 1

        primary_div = max(wmap.items(), key=lambda kv: kv[1])[0]
        for dkey, sw in wmap.items():
            if dkey not in divs_meta:
                continue
            if sw >= 0.10 or dkey == primary_div:
                sa2_by_div[dkey].append(
                    _clean_dict(
                        {
                            "code": code,
                            "name": cinfo["name"],
                            "lat": cinfo["lat"],
                            "lon": cinfo["lon"],
                            "w": round(sw, 3),
                            "pop": pop25,
                            "m": m,
                        }
                    )
                )

    # 2. Postcode (POA) layer
    poa_centroids = load_poa_centroids()
    poa_dwellings = load_poa_dwellings()
    t25_by_pc, t6_by_pc = il.parse_ato_by_postcode(force=False)
    cer_by_pc = parse_cer_by_postcode()
    bonds_by_pc = parse_open_bonds_by_postcode()

    poa_by_div: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    poa_count_included = 0

    for pc, cinfo in poa_centroids.items():
        wmap = poa_weights.get(pc)
        if not wmap:
            continue
        r25 = t25_by_pc.get(pc) or {}
        r6 = t6_by_pc.get(pc) or {}
        cer = cer_by_pc.get(pc) or {}
        rent26 = bonds_by_pc.get(pc)
        dwellings = poa_dwellings.get(pc)

        taxpayers = int(round(r25["individuals"])) if r25.get("individuals") else None
        med_tax = round(r25["med_taxable"]) if r25.get("med_taxable") is not None else None
        mean_tax = round(r25["avg_taxable"]) if r25.get("avg_taxable") is not None else None
        mean_to_med = (
            round(mean_tax / med_tax, 2)
            if (mean_tax is not None and med_tax and med_tax > 0)
            else None
        )
        med_wk_wage = round(r25["med_salary"] / 52.0, 1) if r25.get("med_salary") is not None else None

        nr_no = r6.get("net_rent_no") or r25.get("net_rent_no") or 0.0
        nr_loss_no = r6.get("net_rent_loss_no") or 0.0
        nr_loss_share = round((nr_loss_no / nr_no) * 100.0, 1) if nr_no >= 10 else None
        avg_nr = round(r25["avg_net_rent"]) if r25.get("avg_net_rent") is not None else None

        help_no = r6.get("help_no") or 0.0
        help_sum = r6.get("help_sum") or 0.0
        help_avg = round(help_sum / help_no) if help_no >= 10 else None
        help_pct = round((help_no / taxpayers) * 100.0, 1) if (taxpayers and taxpayers >= 50 and help_no > 0) else None

        solar_kw = cer.get("solar_kw_total")
        solar_per_tp = (
            round(solar_kw / taxpayers, 2)
            if (solar_kw is not None and taxpayers and taxpayers >= 50)
            else None
        )
        solar_per_dw = (
            round(solar_kw / dwellings, 2)
            if (solar_kw is not None and dwellings is not None and dwellings >= 25)
            else None
        )
        battery_kwh = cer.get("battery_kwh_total")
        battery_kwh_per_dw = (
            round(battery_kwh / dwellings, 2)
            if (battery_kwh is not None and dwellings is not None and dwellings >= 25)
            else None
        )
        battery_wh_per_dw = (
            round((battery_kwh * 1000.0) / dwellings, 1)
            if (battery_kwh is not None and dwellings is not None and dwellings >= 25)
            else None
        )

        local_rent_to_wage = (
            round((rent26 / med_wk_wage) * 100.0, 1)
            if (rent26 is not None and med_wk_wage and med_wk_wage > 0)
            else None
        )
        min_wage_rent_pct = round((rent26 / MIN_WAGE_WEEKLY_AUD) * 100.0, 1) if rent26 is not None else None
        js_rent_pct = round((rent26 / JOBSEEKER_SOLO_WEEKLY_AUD) * 100.0, 1) if rent26 is not None else None

        m = _clean_dict(
            {
                "median_taxable_income_aud": med_tax,
                "mean_taxable_income_aud": mean_tax,
                "mean_to_median_income_ratio": mean_to_med,
                "median_weekly_wage_aud": med_wk_wage,
                "net_rent_loss_share_pct": nr_loss_share,
                "avg_net_rent_aud": avg_nr,
                "help_debt_avg_aud": help_avg,
                "help_debt_holders_pct": help_pct,
                "solar_kw_total": solar_kw,
                "solar_installs": cer.get("solar_installs"),
                "solar_kw_per_taxpayer": solar_per_tp,
                "solar_kw_per_dwelling": solar_per_dw,
                "battery_kwh_total": battery_kwh,
                "battery_kwh_per_dwelling": battery_kwh_per_dw,
                "battery_wh_per_dwelling": battery_wh_per_dw,
                "battery_to_solar_pct": cer.get("battery_to_solar_pct"),
                "median_weekly_rent_2026": rent26,
                "local_rent_to_local_wage_pct": local_rent_to_wage,
                "min_wage_rent_share_pct": min_wage_rent_pct,
                "jobseeker_solo_rent_share_pct": js_rent_pct,
            }
        )
        if not m:
            continue
        poa_count_included += 1

        primary_div = max(wmap.items(), key=lambda kv: kv[1])[0]
        for dkey, sw in wmap.items():
            if dkey not in divs_meta:
                continue
            if sw >= 0.10 or dkey == primary_div:
                poa_by_div[dkey].append(
                    _clean_dict(
                        {
                            "code": pc,
                            "name": f"Postcode {pc}",
                            "lat": cinfo["lat"],
                            "lon": cinfo["lon"],
                            "w": round(sw, 3),
                            "taxpayers": taxpayers,
                            "m": m,
                        }
                    )
                )

    # 3. SA3 layer (Medicare, GP FTE, Avoidable Deaths)
    sa3_records, sa3_weights = build_sa3_data(sa2_centroids, sa2_erp, sa2_weights)
    sa3_by_div: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

    for sa3_code, srec in sa3_records.items():
        wmap = sa3_weights.get(sa3_code) or {}
        if not wmap:
            continue
        primary_div = max(wmap.items(), key=lambda kv: kv[1])[0]
        for dkey, sw in wmap.items():
            if dkey not in divs_meta:
                continue
            if sw >= 0.08 or dkey == primary_div:
                sa3_by_div[dkey].append(
                    {
                        "code": sa3_code,
                        "name": srec["name"],
                        "lat": srec["lat"],
                        "lon": srec["lon"],
                        "w": round(sw, 3),
                        "m": srec["m"],
                    }
                )

    # 4. Point-level Hospitals, ACARA 2025 Schools, & Service Stations
    hospitals_by_div = load_hospitals_by_division()
    schools_by_div, schools_total = load_schools_by_division()
    fuel_by_div, fuel_total = load_fuel_stations_by_division()

    # Active metric_grain_map (include school/fuel layers only when loaded)
    metric_grain_map = {}
    for lid, spec in METRIC_GRAIN_MAP.items():
        if spec["grain"] == "school" and schools_total == 0:
            continue
        if spec["grain"] == "fuel" and fuel_total == 0:
            continue
        metric_grain_map[lid] = spec

    # 5. Assemble by_division_key for all 150 divisions
    by_division_key: Dict[str, Any] = {}
    for dkey in div_keys:
        sa2_list = sorted(sa2_by_div.get(dkey, []), key=lambda x: x.get("pop") or 0, reverse=True)
        poa_list = sorted(poa_by_div.get(dkey, []), key=lambda x: x.get("taxpayers") or 0, reverse=True)
        sa3_list = sorted(sa3_by_div.get(dkey, []), key=lambda x: x.get("w") or 0, reverse=True)
        school_list = sorted(schools_by_div.get(dkey, []), key=lambda x: x.get("enrolments") or 0, reverse=True)
        fuel_list = sorted(fuel_by_div.get(dkey, []), key=lambda x: (x.get("m") or {}).get("ulp_cpl") or 9999.0)
        hosp_list = hospitals_by_div.get(dkey, [])

        spreads = _compute_spreads(sa2_list, poa_list, sa3_list, school_list, fuel_list)

        entry: Dict[str, Any] = {
            "division": divs_meta[dkey]["division"],
            "state": divs_meta[dkey]["state"],
            "sa2": sa2_list,
            "poa": poa_list,
            "sa3": sa3_list,
            "hospitals": hosp_list,
            "spreads": spreads,
        }
        if schools_total > 0:
            entry["schools"] = school_list
        if fuel_total > 0:
            entry["fuel"] = fuel_list
        by_division_key[dkey] = entry

    payload = {
        "generated_at": utc_now_iso(),
        "summary": {
            "divisions_covered": len(by_division_key),
            "sa2_units_indexed": sa2_count_included,
            "poa_units_indexed": poa_count_included,
            "poa_with_open_2026_bonds": len(bonds_by_pc),
            "sa3_units_indexed": len(sa3_records),
            "hospitals_indexed": sum(len(v) for v in hospitals_by_div.values()),
            "schools_indexed": schools_total,
            "fuel_stations_indexed": fuel_total,
            "supported_layer_count": len(metric_grain_map),
        },
        "metric_grain_map": metric_grain_map,
        "by_division_key": by_division_key,
    }

    # Compact JSON (no indentation) keeps file ~2-4 MB on disk and ultra-fast to parse
    compact_text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    atomic_write_text(OUTPUT_PATH, compact_text, encoding="utf-8")
    os.chmod(OUTPUT_PATH, 0o644)
    return payload


def main() -> None:
    res = build_subdivision_index()
    s = res["summary"]
    size_mb = OUTPUT_PATH.stat().st_size / (1024 * 1024)
    print(
        f"[SubdivisionIndex] Wrote {OUTPUT_PATH} ({size_mb:.2f} MB) | "
        f"divs={s['divisions_covered']} | SA2={s['sa2_units_indexed']} | POA={s['poa_units_indexed']} "
        f"(2026 bonds={s['poa_with_open_2026_bonds']}) | SA3={s['sa3_units_indexed']} | "
        f"hospitals={s['hospitals_indexed']} | schools={s['schools_indexed']} | "
        f"layers={s['supported_layer_count']}"
    )
    for k in ("longman", "sydney", "melbourne", "wentworth", "hinkler", "lingiari", "bullwinkel"):
        v = res["by_division_key"][k]
        u = v["spreads"].get("unemployment_rate_pct")
        inc = v["spreads"].get("median_taxable_income_aud")
        gp = v["spreads"].get("gp_avg_oop_aud")
        u_str = f"{u['min']['name']} {u['min']['val']}% -> {u['max']['name']} {u['max']['val']}%" if u else "n/a"
        inc_str = f"{inc['min']['name']} ${inc['min']['val']:,.0f} -> {inc['max']['name']} ${inc['max']['val']:,.0f}" if inc else "n/a"
        gp_str = f"${gp['min']['val']} -> ${gp['max']['val']}" if gp else "n/a"
        print(
            f"  - {k:11s}: SA2={len(v['sa2']):2d}, POA={len(v['poa']):2d}, SA3={len(v['sa3']):2d}, "
            f"hosp={len(v['hospitals']):2d}, sch={len(v.get('schools',[])):2d} | unemp: {u_str} | inc: {inc_str} | gpOOP: {gp_str}"
        )


if __name__ == "__main__":
    main()
