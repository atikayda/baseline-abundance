#!/usr/bin/env python3
"""
Build data/processed/medicare_health.json

All-150-electorate primary healthcare access, GP workforce density & workload,
Medicare out-of-pocket gap fees, preventable/avoidable mortality outcomes, and
age-correlation analysis built exclusively from official AIHW, DoHDA & ABS primary datasets:

  1. AIHW Medicare-subsidised GP, allied health & specialist health care across local areas (2024-25, SA3, CC BY 4.0)
     - GP & Specialist average out-of-pocket gap fees ($/visit), annual OOP/patient, Medicare fee coverage (%)
     - GP attendances per person, GP Chronic Disease Management Plans, GP & Allied Mental Health services
  2. Department of Health, Disability and Ageing — National Health Workforce Dataset (NHWDS 2025, SA3, CC BY 4.0)
     - Employed Specialist GPs (Primary Speciality = General practice) by main-job ASGS 2021 SA3
     - Headcount, Total FTE, Clinical FTE, Weekly Clinical Hours -> Clinical GPs per 100k,
       Residents per Clinical GP FTE, and Weekly Medicare GP Visits per Clinical GP FTE
  3. AIHW Mortality Over Regions and Time (MORT) SA3 Books (2020-2024, SA3, CC BY 4.0)
     - Potentially Avoidable Deaths (PAD) age-standardised rate per 100,000 (preventable + treatable <75)
     - Premature mortality (<75) ASR, Potential Years of Life Lost (PYLL <75 / 1,000),
       All-cause ASR & rate ratio vs. Australia, Crude mortality rate, Median age at death
  4. ABS Census 2021 CED Demographics (C21_G02_CED median age & C21_G01_CED 11 age bands -> avg age & % 65+)
     with AIHW 2024-25 SA3 age-band fallback for Bullwinkel WA (created after 2021 Census).

Spatial mapping:
  Exact 2025 ABS SA2 Estimated Resident Population (ABS_ERP_SA2.csv) combined with
  deterministic SA2 -> ASGS 2025 CED overlap weights (sa2_to_ced2025_weights.json),
  aggregated by SA3 prefix (sa2_code[:5]) into population-weighted SA3 -> CED2025 weights
  across all 340 SA3s and all 150 Commonwealth Electoral Divisions.
"""

from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import statistics
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"
CACHE_DIR = ROOT / "data" / "cache" / "medicare_health"
OUTPUT_PATH = PROCESSED_DIR / "medicare_health.json"
HWD_GP_CSV_PATH = CACHE_DIR / "hwd_gp_sa3.csv"

SA2_WEIGHTS_PATH = ROOT / "data" / "cache" / "building_approvals" / "sa2_to_ced2025_weights.json"
SA2_ERP_PATH = ROOT / "data" / "cache" / "housing_living_floor" / "ABS_ERP_SA2.csv"
C21_G02_PATH = ROOT / "data" / "cache" / "housing_living_floor" / "C21_G02_CED.csv"
C21_G01_PATH = ROOT / "data" / "cache" / "housing_living_floor" / "C21_G01_CED.csv"

AIHW_PHC019_URL = "https://www.aihw.gov.au/getmedia/a395607b-91b5-411d-983c-27a0b79feaf7/aihw-phc-019-csv-file-2324-2425.zip"
AIHW_MORT_SA3_URL = "https://www.aihw.gov.au/getmedia/97ee0593-c7b6-4ba0-ac5b-9fc6a09025bd/AIHW-PHE-229-MORT_SA3_2020_2024.xlsx"

UA = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
}

# Midpoints for ABS Census G01 11 age bands (standard demographic midpoints; 85+ midpoint = 89.0)
G01_AGE_MIDPOINTS = {
    "0_4": 2.5,
    "5_14": 10.0,
    "15_19": 17.5,
    "20_24": 22.5,
    "25_34": 30.0,
    "35_44": 40.0,
    "45_54": 50.0,
    "55_64": 60.0,
    "65_74": 70.0,
    "75_84": 80.0,
    "85_OV": 89.0,
}

# Midpoints for AIHW PHC 019 4 broad age bands (used only as fallback for Bullwinkel WA)
SA3_AGE_MIDPOINTS = {
    "0-24": 12.5,
    "25-44": 35.0,
    "45-64": 55.0,
    "65+": 75.0,
}


def norm_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower().strip())


def to_float(val: Any) -> float | None:
    try:
        if val is None:
            return None
        s = str(val).strip().replace(",", "").replace("$", "")
        if not s or s.lower() in ("n.p.", "np", "na", "n/a", "..", "-", "null"):
            return None
        return float(s)
    except (TypeError, ValueError):
        return None


def ensure_cached(fname: str, url: str) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    dest = CACHE_DIR / fname
    if dest.exists() and dest.stat().st_size > 1000:
        return dest
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=90) as resp:
        dest.write_bytes(resp.read())
    return dest


def pearson_r(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) != len(ys) or len(xs) < 5:
        return None
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if dx == 0 or dy == 0:
        return None
    return round(num / (dx * dy), 3)


def build_sa3_to_ced_weights() -> tuple[dict[str, dict[str, float]], dict[str, dict[str, float]]]:
    """
    Build population-weighted SA3 -> CED2025 weights from sa2_to_ced2025_weights.json + ABS_ERP_SA2.csv (2025).
    Returns:
      - sa3_pop_in_div[sa3][div_key] = estimated 2025 population of sa3 residing in div_key
      - sa3_share_in_div[sa3][div_key] = fraction of sa3 population in div_key (sums to 1.0 per SA3)
    """
    sa2_weights = json.loads(SA2_WEIGHTS_PATH.read_text(encoding="utf-8"))["weights"]

    # Load 2025 SA2 ERP
    sa2_erp: dict[str, float] = {}
    with SA2_ERP_PATH.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if not (r.get("REGION_TYPE: Geography Level") or "").startswith("SA2"):
                continue
            if (r.get("TIME_PERIOD: Time Period") or "").strip() != "2025":
                continue
            sa2_code = (r.get("ASGS_2021: Region") or "").split(":", 1)[0].strip()
            val = to_float(r.get("OBS_VALUE"))
            if sa2_code and val is not None and val >= 0:
                sa2_erp[sa2_code] = val

    sa3_pop_in_div: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for sa2_code, div_map in sa2_weights.items():
        sa3_code = sa2_code[:5]
        pop = sa2_erp.get(sa2_code, 1.0)  # fallback weight 1.0 if unpopulated industrial/park SA2
        for div_key, frac in div_map.items():
            sa3_pop_in_div[sa3_code][div_key] += pop * float(frac)

    sa3_share_in_div: dict[str, dict[str, float]] = {}
    for sa3_code, dmap in sa3_pop_in_div.items():
        tot = sum(dmap.values())
        if tot > 0:
            sa3_share_in_div[sa3_code] = {dk: v / tot for dk, v in dmap.items()}

    return dict(sa3_pop_in_div), sa3_share_in_div


def parse_aihw_phc019_2425(zip_path: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, float]], dict[str, str]]:
    """
    Parse 2024-25 SA3 Medicare data from AIHW PHC 019 CSV zip.
    Returns:
      - sa3_medicare[sa3_code][service_key][measure_key] = float
      - sa3_age_pops[sa3_code][age_band] = ERP (from GP attendances rows)
      - sa3_name_to_code[lower_name] = sa3_code (all 340 ASGS 2021 SA3s)
    """
    WANTED_SERVICES = {
        "GP attendances (total)": "gp_total",
        "Specialist attendances (total)": "specialist_total",
        "GP Chronic Disease Management Plan": "gp_chronic_plan",
        "GP Mental Health": "gp_mental_health",
        "Allied Health subtotal - Mental Health Care": "allied_mental_health",
    }
    WANTED_MEASURES = {
        "Estimated resident population": "erp",
        "No. patients": "patients",
        "No. services": "services",
        "Total Medicare benefits paid ($)": "benefits_aud",
        "Total provider fees ($)": "fees_aud",
        "Services per 100 people": "services_per_100",
        "Percentage of people who had the service (%)": "pct_had_service",
    }

    sa3_data: dict[str, dict[str, dict[str, float]]] = defaultdict(lambda: defaultdict(dict))
    sa3_age_pops: dict[str, dict[str, float]] = defaultdict(dict)
    sa3_name_to_code: dict[str, str] = {}

    with zipfile.ZipFile(zip_path) as zf:
        with zf.open("aihw-phc-19-csv_file_2425.csv") as f:
            for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", errors="replace")):
                if r.get("GeographicUnit") != "SA3":
                    continue
                sa3 = (r.get("GeographicCode") or "").strip()
                sa3_name = (r.get("GeographicAreaName") or "").strip()
                if sa3 and sa3_name:
                    sa3_name_to_code[sa3_name.lower()] = sa3
                svc_key = WANTED_SERVICES.get(r.get("Service", ""))
                if not svc_key:
                    continue
                m_key = WANTED_MEASURES.get(r.get("MeasureName", ""))
                if not m_key:
                    continue
                demo = (r.get("DemographicGroup") or "").strip()
                val = to_float(r.get("MeasureValue"))
                if val is None or not sa3:
                    continue
                if demo == "All persons":
                    sa3_data[sa3][svc_key][m_key] = val
                elif svc_key == "gp_total" and m_key == "erp" and demo in SA3_AGE_MIDPOINTS:
                    sa3_age_pops[sa3][demo] = val

    return dict(sa3_data), dict(sa3_age_pops), sa3_name_to_code


def ensure_hwd_gp_csv(force_refresh: bool = False) -> Path | None:
    if HWD_GP_CSV_PATH.exists() and HWD_GP_CSV_PATH.stat().st_size > 1000 and not force_refresh:
        return HWD_GP_CSV_PATH
    if os.environ.get("HWDHEALTH_USER") and os.environ.get("HWDHEALTH_PASS"):
        from fetch_hwd_gps import fetch_gp_sa3_csv
        return fetch_gp_sa3_csv()
    return HWD_GP_CSV_PATH if HWD_GP_CSV_PATH.exists() else None


def parse_hwd_gp_sa3(csv_path: Path | None, sa3_name_to_code: dict[str, str]) -> tuple[dict[str, dict[str, float]], str | None, dict[str, float]]:
    """
    Parse NHWDS General Practitioners by ASGS 2021 SA3 from HWD CSV export.
    Returns:
      - sa3_gps[sa3_code] = {headcount, fte_total, fte_clinical, hours_total, hours_clinical}
      - year_str (e.g. "2025")
      - hwd_totals (from the official Total row if present)
    """
    if not csv_path or not csv_path.exists():
        return {}, None, {}

    METRIC_MAP = {
        "Number of Practitioners": "headcount",
        "FTE Total": "fte_total",
        "FTE Clinical": "fte_clinical",
        "Hours Total": "hours_total",
        "Hours Clinical": "hours_clinical",
    }

    sa3_gps: dict[str, dict[str, float]] = defaultdict(dict)
    hwd_totals: dict[str, float] = {}
    year_str: str | None = None

    with csv_path.open(encoding="utf-8-sig", errors="replace") as f:
        reader = csv.reader(f)
        in_data = False
        for r in reader:
            if len(r) >= 6 and r[0] == "Year" and r[3] == "ASGS 2021":
                in_data = True
                continue
            if not in_data or len(r) < 6:
                continue
            yr, _spec, _wf, sa3_name, metric, val_s = r[:6]
            if yr and yr.strip().isdigit():
                year_str = yr.strip()
            m_key = METRIC_MAP.get(metric.strip())
            val = to_float(val_s)
            if not m_key or val is None:
                continue
            name_clean = sa3_name.strip()
            if name_clean.lower() == "total":
                hwd_totals[m_key] = val
                continue
            code = sa3_name_to_code.get(name_clean.lower())
            if code:
                sa3_gps[code][m_key] = val

    return dict(sa3_gps), year_str, hwd_totals


def parse_aihw_mort_sa3(xlsx_path: Path) -> dict[str, dict[str, Any]]:
    """
    Parse AIHW MORT SA3 Table 1 (Persons columns AL..BB, 2020-2024).
    Pools 2020-2024 counts and population-weights 5-year age-standardised rates per SA3
    for rock-solid statistical stability across rural/regional SA3s.
    """
    ns = {
        "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
        "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    }
    col_re = re.compile(r"^([A-Z]+)")

    with zipfile.ZipFile(xlsx_path) as zf:
        wb = ET.fromstring(zf.read("xl/workbook.xml"))
        rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rmap = {el.attrib["Id"]: el.attrib["Target"] for el in rels}
        target = None
        for sh in wb.findall(".//m:sheet", ns):
            if sh.attrib.get("name") == "Table 1":
                rid = sh.attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
                target = "xl/" + rmap[rid].lstrip("/")
                break
        if not target:
            raise RuntimeError("Table 1 not found in AIHW MORT SA3 workbook")

        ss: list[str] = []
        sroot = ET.fromstring(zf.read("xl/sharedStrings.xml"))
        for si in sroot.findall("m:si", ns):
            ss.append("".join(t.text or "" for t in si.findall(".//m:t", ns)))

        # Accumulate Persons columns AL..BB per SA3 across 2020..2024
        # AL=Reference (SA310102), AM=Name, AN=Year, AO=Total deaths, AP=Population,
        # AQ=Crude rate, AR=ASR, AS=Rate ratio, AT=Median age at death,
        # AU=Premature deaths, AV=Premature % total, AW=Premature ASR,
        # AX=PYLL, AY=PYLL rate/1k, AZ=PAD, BA=PAD % premature, BB=PAD ASR
        acc: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        root = ET.fromstring(zf.read(target))
        for row in root.findall(".//m:sheetData/m:row", ns):
            cells: dict[str, str] = {}
            for c in row.findall("m:c", ns):
                ref = c.attrib.get("r", "")
                m = col_re.match(ref)
                if not m:
                    continue
                col = m.group(1)
                if col < "AL" or len(col) < 2:
                    continue
                t = c.attrib.get("t")
                v = c.find("m:v", ns)
                if v is None:
                    continue
                cells[col] = ss[int(v.text)] if t == "s" else (v.text or "")

            sa3_ref = cells.get("AL", "").strip()
            if not sa3_ref.startswith("SA3") or len(sa3_ref) != 8:
                continue
            sa3 = sa3_ref[3:]
            yr = cells.get("AN", "").strip()
            if yr not in ("2020", "2021", "2022", "2023", "2024"):
                continue

            pop = to_float(cells.get("AP"))
            if not pop or pop <= 0:
                continue

            d = acc[sa3]
            d["pop_sum"] += pop
            d["years_count"] += 1

            for col, key in (
                ("AO", "deaths_sum"),
                ("AU", "premature_deaths_sum"),
                ("AX", "pyll_sum"),
                ("AZ", "pad_deaths_sum"),
            ):
                val = to_float(cells.get(col))
                if val is not None:
                    d[key] += val
                    d[key + "_pop"] += pop

            for col, key in (
                ("AQ", "crude_rate"),
                ("AR", "all_cause_asr"),
                ("AS", "rate_ratio"),
                ("AT", "median_age_death"),
                ("AW", "premature_asr"),
                ("AY", "pyll_rate"),
                ("BB", "pad_asr"),
            ):
                val = to_float(cells.get(col))
                if val is not None:
                    d[key + "_wsum"] += val * pop
                    d[key + "_wpop"] += pop

    out: dict[str, dict[str, Any]] = {}
    for sa3, d in acc.items():
        if d["pop_sum"] <= 0:
            continue
        def wavg(k: str) -> float | None:
            wp = d.get(k + "_wpop", 0.0)
            return (d[k + "_wsum"] / wp) if wp > 0 else None

        prem_tot = d.get("premature_deaths_sum", 0.0)
        pad_tot = d.get("pad_deaths_sum", 0.0)
        out[sa3] = {
            "pop_avg": d["pop_sum"] / max(1.0, d["years_count"]),
            "deaths_5y": d.get("deaths_sum", 0.0),
            "premature_deaths_5y": prem_tot,
            "pad_deaths_5y": pad_tot,
            "pad_pct_of_premature": (pad_tot / prem_tot * 100.0) if prem_tot > 0 else None,
            "crude_rate": wavg("crude_rate"),
            "all_cause_asr": wavg("all_cause_asr"),
            "rate_ratio": wavg("rate_ratio"),
            "median_age_death": wavg("median_age_death"),
            "premature_asr": wavg("premature_asr"),
            "pyll_rate": wavg("pyll_rate"),
            "pad_asr": wavg("pad_asr"),
        }
    return out


def parse_ced_age_demographics(div_keys: set[str]) -> dict[str, dict[str, Any]]:
    """
    Parse native ABS 2021 Census median age (C21_G02_CED) and 11 age bands (C21_G01_CED)
    to compute exact median_age_years, avg_age_est_years, and pct_aged_65_plus per electorate.
    """
    med_age: dict[str, float] = {}
    with C21_G02_PATH.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if not (r.get("MEDAVG: Median/Average") or "").startswith("1:"):
                continue
            reg = (r.get("REGION: Region") or "").split(":", 1)[-1].strip()
            k = norm_key(reg)
            val = to_float(r.get("OBS_VALUE"))
            if k in div_keys and val is not None:
                med_age[k] = val

    age_bands: dict[str, dict[str, float]] = defaultdict(dict)
    with C21_G01_PATH.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if not (r.get("SEXP: Sex") or "").startswith("3:"):
                continue
            pchar = (r.get("PCHAR: Selected person characteristic") or "").split(":", 1)[0].strip()
            if pchar not in G01_AGE_MIDPOINTS:
                continue
            reg = (r.get("REGION: Region") or "").split(":", 1)[-1].strip()
            k = norm_key(reg)
            val = to_float(r.get("OBS_VALUE"))
            if k in div_keys and val is not None:
                age_bands[k][pchar] = val

    out: dict[str, dict[str, Any]] = {}
    for k in div_keys:
        bands = age_bands.get(k, {})
        tot = sum(bands.values())
        avg_age = None
        pct_65 = None
        if tot > 0:
            avg_age = sum(cnt * G01_AGE_MIDPOINTS[b] for b, cnt in bands.items()) / tot
            pop_65 = bands.get("65_74", 0.0) + bands.get("75_84", 0.0) + bands.get("85_OV", 0.0)
            pct_65 = (pop_65 / tot) * 100.0
        out[k] = {
            "median_age_years": med_age.get(k),
            "avg_age_est_years": round(avg_age, 1) if avg_age is not None else None,
            "pct_aged_65_plus": round(pct_65, 1) if pct_65 is not None else None,
            "age_source": "abs_census_2021_ced" if (med_age.get(k) is not None and avg_age is not None) else None,
        }
    return out


def run(force_refresh_hwd: bool = False) -> dict[str, Any]:
    phc_zip = ensure_cached("aihw_phc019_2324_2425.zip", AIHW_PHC019_URL)
    mort_xlsx = ensure_cached("aihw_mort_sa3_2020_2024.xlsx", AIHW_MORT_SA3_URL)
    hwd_csv = ensure_hwd_gp_csv(force_refresh=force_refresh_hwd)

    divisions_meta = json.loads((PROCESSED_DIR / "divisions_dataset.json").read_text(encoding="utf-8"))["divisions"]
    mobility_by_div = json.loads((PROCESSED_DIR / "mobility_waits.json").read_text(encoding="utf-8"))["by_division_key"]
    div_keys = set(divisions_meta.keys())

    sa3_pop_in_div, sa3_share_in_div = build_sa3_to_ced_weights()
    sa3_medicare, sa3_age_pops, sa3_name_to_code = parse_aihw_phc019_2425(phc_zip)
    sa3_gps, hwd_year, hwd_totals = parse_hwd_gp_sa3(hwd_csv, sa3_name_to_code)
    sa3_mort = parse_aihw_mort_sa3(mort_xlsx)
    ced_age = parse_ced_age_demographics(div_keys)

    # Aggregate Medicare counts, GP Workforce counts & Mortality rates from SA3 -> all 150 divisions
    div_med_acc: dict[str, dict[str, dict[str, float]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
    div_gp_wf_acc: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    div_age_fallback: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    div_mort_acc: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    div_sa3_counts: dict[str, set[str]] = defaultdict(set)

    for sa3, dshares in sa3_share_in_div.items():
        # Medicare counts (strictly additive via SA3 share in division)
        m_sa3 = sa3_medicare.get(sa3)
        if m_sa3:
            for div_key, share in dshares.items():
                if div_key not in div_keys or share <= 0:
                    continue
                div_sa3_counts[div_key].add(sa3)
                for svc_key, measures in m_sa3.items():
                    for mk in ("erp", "patients", "services", "benefits_aud", "fees_aud"):
                        val = measures.get(mk)
                        if val is not None:
                            div_med_acc[div_key][svc_key][mk] += val * share
                for band, pop in sa3_age_pops.get(sa3, {}).items():
                    div_age_fallback[div_key][band] += pop * share

        # NHWDS GP workforce counts (strictly additive via SA3 share in division)
        g_sa3 = sa3_gps.get(sa3)
        if g_sa3:
            for div_key, share in dshares.items():
                if div_key not in div_keys or share <= 0:
                    continue
                for gk in ("headcount", "fte_total", "fte_clinical", "hours_total", "hours_clinical"):
                    val = g_sa3.get(gk)
                    if val is not None:
                        div_gp_wf_acc[div_key][gk] += val * share

        # Mortality (additive counts + population-weighted rates via sa3_pop_in_div)
        mo = sa3_mort.get(sa3)
        if mo:
            for div_key, share in dshares.items():
                if div_key not in div_keys or share <= 0:
                    continue
                pop_w = sa3_pop_in_div[sa3][div_key]
                acc = div_mort_acc[div_key]
                for ck in ("deaths_5y", "premature_deaths_5y", "pad_deaths_5y"):
                    acc[ck] += mo[ck] * share
                for rk in ("crude_rate", "all_cause_asr", "rate_ratio", "median_age_death", "premature_asr", "pyll_rate", "pad_asr"):
                    val = mo.get(rk)
                    if val is not None and pop_w > 0:
                        acc[rk + "_wsum"] += val * pop_w
                        acc[rk + "_wpop"] += pop_w

    by_division_key: dict[str, dict[str, Any]] = {}

    # National totals & correlation arrays
    nat_gp_services = 0.0
    nat_gp_patients = 0.0
    nat_gp_fees = 0.0
    nat_gp_benefits = 0.0
    nat_gp_erp = 0.0
    nat_gp_headcount = 0.0
    nat_gp_fte_total = 0.0
    nat_gp_fte_clinical = 0.0
    nat_gp_hours_clinical = 0.0
    nat_spec_services = 0.0
    nat_spec_patients = 0.0
    nat_spec_fees = 0.0
    nat_spec_benefits = 0.0
    nat_pad_5y = 0.0
    nat_prem_5y = 0.0
    nat_deaths_5y = 0.0

    # Lists for correlations & medians
    corr_rows: list[dict[str, float | None]] = []

    for dk in sorted(div_keys):
        meta = divisions_meta[dk]
        gp = div_med_acc[dk].get("gp_total", {})
        sp = div_med_acc[dk].get("specialist_total", {})
        ch = div_med_acc[dk].get("gp_chronic_plan", {})
        mh = div_med_acc[dk].get("gp_mental_health", {})
        amh = div_med_acc[dk].get("allied_mental_health", {})
        gwf = div_gp_wf_acc[dk]
        mo = div_mort_acc[dk]

        gp_erp = gp.get("erp", 0.0)
        gp_svc = gp.get("services", 0.0)
        gp_pat = gp.get("patients", 0.0)
        gp_fees = gp.get("fees_aud", 0.0)
        gp_ben = gp.get("benefits_aud", 0.0)
        gp_oop_tot = max(0.0, gp_fees - gp_ben)

        gp_hc = gwf.get("headcount", 0.0)
        gp_fte_tot = gwf.get("fte_total", 0.0)
        gp_fte_clin = gwf.get("fte_clinical", 0.0)
        gp_hrs_clin = gwf.get("hours_clinical", 0.0)

        sp_svc = sp.get("services", 0.0)
        sp_pat = sp.get("patients", 0.0)
        sp_fees = sp.get("fees_aud", 0.0)
        sp_ben = sp.get("benefits_aud", 0.0)
        sp_oop_tot = max(0.0, sp_fees - sp_ben)

        nat_gp_erp += gp_erp
        nat_gp_services += gp_svc
        nat_gp_patients += gp_pat
        nat_gp_fees += gp_fees
        nat_gp_benefits += gp_ben
        nat_gp_headcount += gp_hc
        nat_gp_fte_total += gp_fte_tot
        nat_gp_fte_clinical += gp_fte_clin
        nat_gp_hours_clinical += gp_hrs_clin
        nat_spec_services += sp_svc
        nat_spec_patients += sp_pat
        nat_spec_fees += sp_fees
        nat_spec_benefits += sp_ben

        nat_deaths_5y += mo.get("deaths_5y", 0.0)
        nat_prem_5y += mo.get("premature_deaths_5y", 0.0)
        nat_pad_5y += mo.get("pad_deaths_5y", 0.0)

        gp_svc_per_person = round(gp_svc / gp_erp, 2) if gp_erp > 0 else None
        gp_seen_pct = round((gp_pat / gp_erp) * 100.0, 1) if gp_erp > 0 else None
        gp_avg_oop = round(gp_oop_tot / gp_svc, 2) if gp_svc > 0 else None
        gp_annual_oop_pat = round(gp_oop_tot / gp_pat, 1) if gp_pat > 0 else None
        gp_medicare_cov = round((gp_ben / gp_fees) * 100.0, 1) if gp_fees > 0 else None

        gp_hc_per_100k = round((gp_hc / gp_erp) * 100_000.0, 1) if (gp_erp > 0 and gp_hc > 0) else None
        gp_fte_per_100k = round((gp_fte_clin / gp_erp) * 100_000.0, 1) if (gp_erp > 0 and gp_fte_clin > 0) else None
        residents_per_gp_fte = int(round(gp_erp / gp_fte_clin)) if (gp_erp > 0 and gp_fte_clin > 0) else None
        gp_visits_per_fte_wk = round((gp_svc / gp_fte_clin) / 52.0, 1) if (gp_svc > 0 and gp_fte_clin > 0) else None
        avg_clin_hrs_per_gp = round(gp_hrs_clin / gp_hc, 1) if (gp_hrs_clin > 0 and gp_hc > 0) else None

        sp_svc_per_100 = round((sp_svc / gp_erp) * 100.0, 1) if gp_erp > 0 else None
        sp_avg_oop = round(sp_oop_tot / sp_svc, 2) if sp_svc > 0 else None
        sp_annual_oop_pat = round(sp_oop_tot / sp_pat, 1) if sp_pat > 0 else None
        sp_medicare_cov = round((sp_ben / sp_fees) * 100.0, 1) if sp_fees > 0 else None

        chronic_per_100 = round((ch.get("services", 0.0) / gp_erp) * 100.0, 1) if gp_erp > 0 else None
        gp_mh_per_100 = round((mh.get("services", 0.0) / gp_erp) * 100.0, 1) if gp_erp > 0 else None
        allied_mh_per_100 = round((amh.get("services", 0.0) / gp_erp) * 100.0, 1) if gp_erp > 0 else None

        def mw(rk: str, dec: int = 1) -> float | None:
            wp = mo.get(rk + "_wpop", 0.0)
            return round(mo[rk + "_wsum"] / wp, dec) if wp > 0 else None

        pad_asr = mw("pad_asr", 1)
        prem_asr = mw("premature_asr", 1)
        all_cause_asr = mw("all_cause_asr", 1)
        crude_mort = mw("crude_rate", 1)
        mort_ratio = mw("rate_ratio", 2)
        pyll_rate = mw("pyll_rate", 1)
        med_age_death = mw("median_age_death", 1)
        prem_tot = mo.get("premature_deaths_5y", 0.0)
        pad_tot = mo.get("pad_deaths_5y", 0.0)
        pad_pct_prem = round((pad_tot / prem_tot) * 100.0, 1) if prem_tot > 0 else None

        # Age profile (Census 2021 native CED; SA3 4-band fallback for Bullwinkel WA)
        age_info = dict(ced_age[dk])
        if age_info["avg_age_est_years"] is None:
            fb = div_age_fallback.get(dk, {})
            fb_tot = sum(fb.values())
            if fb_tot > 0:
                est_avg = sum(cnt * SA3_AGE_MIDPOINTS[b] for b, cnt in fb.items()) / fb_tot
                age_info["avg_age_est_years"] = round(est_avg, 1)
                age_info["pct_aged_65_plus"] = round((fb.get("65+", 0.0) / fb_tot) * 100.0, 1)
                age_info["median_age_years"] = round(est_avg, 1)
                age_info["age_source"] = "aihw_sa3_2024_25_age_bands"

        irsad = mobility_by_div.get(dk, {}).get("seifa", {}).get("irsad_score")

        by_division_key[dk] = {
            "division": meta["division"],
            "ced_code": meta.get("ced_code"),
            "state": meta["state"],
            "sa3s_mapped": len(div_sa3_counts.get(dk, set())),
            # Age profile
            "median_age_years": age_info["median_age_years"],
            "avg_age_est_years": age_info["avg_age_est_years"],
            "pct_aged_65_plus": age_info["pct_aged_65_plus"],
            "age_source": age_info["age_source"],
            # GP Workforce Supply & Workload (NHWDS 2025 SA3, employed specialist GPs)
            "gp_headcount": int(round(gp_hc)) if gp_hc > 0 else None,
            "gp_fte_total": round(gp_fte_tot, 1) if gp_fte_tot > 0 else None,
            "gp_fte_clinical": round(gp_fte_clin, 1) if gp_fte_clin > 0 else None,
            "gp_hours_clinical_weekly": round(gp_hrs_clin, 1) if gp_hrs_clin > 0 else None,
            "gp_headcount_per_100k": gp_hc_per_100k,
            "gp_fte_per_100k": gp_fte_per_100k,
            "residents_per_gp_fte": residents_per_gp_fte,
            "gp_visits_per_gp_fte_per_week": gp_visits_per_fte_wk,
            "avg_clinical_hours_per_gp": avg_clin_hrs_per_gp,
            # Medicare GP & Specialist Gaps (2024-25 AIHW SA3)
            "gp_services_per_person": gp_svc_per_person,
            "gp_seen_pct": gp_seen_pct,
            "gp_avg_oop_aud": gp_avg_oop,
            "gp_annual_oop_per_patient_aud": gp_annual_oop_pat,
            "gp_medicare_coverage_pct": gp_medicare_cov,
            "gp_chronic_mgmt_per_100": chronic_per_100,
            "gp_mental_health_per_100": gp_mh_per_100,
            "specialist_services_per_100": sp_svc_per_100,
            "specialist_avg_oop_aud": sp_avg_oop,
            "specialist_annual_oop_per_patient_aud": sp_annual_oop_pat,
            "specialist_medicare_coverage_pct": sp_medicare_cov,
            "allied_mental_health_per_100": allied_mh_per_100,
            # Mortality & Poor Health Outcomes (2020-2024 AIHW MORT SA3)
            "pad_asr_per_100k": pad_asr,
            "pad_deaths_5y_est": int(round(pad_tot)),
            "pad_pct_of_premature": pad_pct_prem,
            "premature_asr_per_100k": prem_asr,
            "pyll_rate_per_1k": pyll_rate,
            "all_cause_asr_per_100k": all_cause_asr,
            "mortality_rate_ratio_vs_aus": mort_ratio,
            "crude_mortality_per_100k": crude_mort,
            "median_age_at_death_years": med_age_death,
        }

        corr_rows.append({
            "avg_age": age_info["avg_age_est_years"],
            "median_age": age_info["median_age_years"],
            "pct_65": age_info["pct_aged_65_plus"],
            "crude_mort": crude_mort,
            "all_cause_asr": all_cause_asr,
            "pad_asr": pad_asr,
            "gp_oop": gp_avg_oop,
            "spec_oop": sp_avg_oop,
            "gp_visits": gp_svc_per_person,
            "gp_fte_100k": gp_fte_per_100k,
            "gp_workload": gp_visits_per_fte_wk,
            "chronic_plans": chronic_per_100,
            "irsad": float(irsad) if irsad is not None else None,
        })

    def pair_corr(k1: str, k2: str) -> dict[str, Any]:
        pts = [(r[k1], r[k2]) for r in corr_rows if r[k1] is not None and r[k2] is not None]
        r_val = pearson_r([p[0] for p in pts], [p[1] for p in pts])
        return {"r": r_val, "n": len(pts)}

    correlations = {
        "avg_age_vs_crude_mortality": pair_corr("avg_age", "crude_mort"),
        "avg_age_vs_all_cause_asr": pair_corr("avg_age", "all_cause_asr"),
        "avg_age_vs_pad_asr": pair_corr("avg_age", "pad_asr"),
        "avg_age_vs_gp_attendances": pair_corr("avg_age", "gp_visits"),
        "avg_age_vs_chronic_plans": pair_corr("avg_age", "chronic_plans"),
        "avg_age_vs_gp_oop_gap": pair_corr("avg_age", "gp_oop"),
        "seifa_irsad_vs_pad_asr": pair_corr("irsad", "pad_asr"),
        "seifa_irsad_vs_gp_oop_gap": pair_corr("irsad", "gp_oop"),
        "gp_oop_gap_vs_pad_asr": pair_corr("gp_oop", "pad_asr"),
        "spec_oop_gap_vs_pad_asr": pair_corr("spec_oop", "pad_asr"),
        "gp_fte_per_100k_vs_pad_asr": pair_corr("gp_fte_100k", "pad_asr"),
        "gp_fte_per_100k_vs_gp_oop_gap": pair_corr("gp_fte_100k", "gp_oop"),
        "gp_fte_per_100k_vs_avg_age": pair_corr("gp_fte_100k", "avg_age"),
        "gp_fte_per_100k_vs_seifa_irsad": pair_corr("gp_fte_100k", "irsad"),
        "gp_workload_vs_pad_asr": pair_corr("gp_workload", "pad_asr"),
        "gp_workload_vs_gp_oop_gap": pair_corr("gp_workload", "gp_oop"),
    }

    def med_of(field: str, dec: int = 1) -> float | None:
        vals = [v[field] for v in by_division_key.values() if v.get(field) is not None]
        return round(statistics.median(vals), dec) if vals else None

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sources": [
            {
                "id": "aihw_phc019_2425",
                "name": "AIHW Medicare-subsidised GP, allied health & specialist health care across local areas (2024–25, SA3)",
                "url": "https://www.aihw.gov.au/reports/primary-health-care/medicare-subsidised-gp-allied-health-specialist/data",
                "download_url": AIHW_PHC019_URL,
                "license": "CC BY 4.0 — Australian Institute of Health and Welfare",
            },
            {
                "id": "dohda_nhwds_gp_sa3",
                "name": f"Department of Health, Disability and Ageing — National Health Workforce Dataset (NHWDS {hwd_year or '2025'}, Specialist GPs by ASGS 2021 SA3)",
                "url": "https://hwd.health.gov.au/resources/information/datatool.html",
                "license": "CC BY 4.0 — Department of Health, Disability and Ageing (Health Workforce Data)",
            },
            {
                "id": "aihw_mort_sa3_2020_2024",
                "name": "AIHW Mortality Over Regions and Time (MORT) Books — SA3 (2020–2024)",
                "url": "https://www.aihw.gov.au/reports/life-expectancy-deaths/mort-books/contents/mort-books",
                "download_url": AIHW_MORT_SA3_URL,
                "license": "CC BY 4.0 — Australian Institute of Health and Welfare",
            },
            {
                "id": "abs_c21_g01_g02_ced",
                "name": "ABS 2021 Census CED Age Structure & Median Age (C21_G01_CED, C21_G02_CED)",
                "url": "https://data.api.abs.gov.au/",
                "license": "CC BY 4.0 — Australian Bureau of Statistics",
            },
        ],
        "methodology_note": (
            "- **Medicare out-of-pocket gaps (`aihw-phc-19`, FY 2024–25):** Across all **340** SA3s, average patient out-of-pocket gap per visit equals `(Total provider fees − Total Medicare benefits paid) ÷ No. services` across all Medicare-subsidised visits (including bulk-billed $0 visits), paired with `Medicare fee coverage (%) = Benefits ÷ Fees`. Mapped onto all **150** ASGS 2025 divisions using 2025 SA2 ERP × `sa2_to_ced2025_weights.json` aggregated by SA3 prefix (`sa2_code[:5]`).\n"
            f"- **GP workforce density & workload (`NHWDS {hwd_year or '2025'}`, DoHDA):** Counts employed Specialist General Practitioners (`Primary Speciality = General practice`, `Workforce Status = Employed in Australia working in registered profession`) across all **335** populated ASGS 2021 SA3s (`Number of Practitioners`, `FTE Total`, `FTE Clinical`, `Hours Clinical`; 1.0 FTE = 40 hrs/week). Apportioned to all **150** divisions via the same 2025 SA3 → CED2025 weights. **Important caveat:** NHWDS locates GPs by **primary practice SA3** (workplace) and covers vocationally registered specialist GPs (excluding GP registrars still in training), whereas AIHW Medicare visits are counted by **patient residence SA3** — so CBD and regional-hub electorates naturally show higher GP density and lower apparent visits-per-GP-FTE when neighbouring residents commute in for care.\n"
            "- **Age-adjusted health outcomes (`AIHW MORT SA3`, 2020–2024):** Pools 5 years of SA3 mortality data for stability. **Potentially Avoidable Deaths (PAD)** and **Premature Mortality (<75)** are **age-standardised rates per 100,000** (`ASR`), removing retirement-age distortion so divisions with older populations are not misclassified as having worse health systems.\n"
            "- **Age correlation check:** Pairs native ABS Census 2021 median age (`C21_G02_CED`), estimated mean age (`C21_G01_CED` 11 age bands), and `% aged 65+` (using AIHW 2024–25 SA3 age bands for Bullwinkel WA) against both crude and age-standardised mortality to separate demographic age from preventable health disparities."
        ),
        "national_summary": {
            "divisions_covered": len(by_division_key),
            "medicare_year": "2024–25",
            "nhwds_year": hwd_year or "2025",
            "mort_window": "2020–2024",
            "gp_headcount_total": int(round(hwd_totals.get("headcount", nat_gp_headcount))),
            "gp_fte_total": round(hwd_totals.get("fte_total", nat_gp_fte_total), 1),
            "gp_fte_clinical_total": round(hwd_totals.get("fte_clinical", nat_gp_fte_clinical), 1),
            "gp_fte_per_100k": round((nat_gp_fte_clinical / nat_gp_erp) * 100_000.0, 1) if (nat_gp_erp and nat_gp_fte_clinical) else None,
            "residents_per_gp_fte": int(round(nat_gp_erp / nat_gp_fte_clinical)) if (nat_gp_erp and nat_gp_fte_clinical) else None,
            "gp_visits_per_gp_fte_per_week": round((nat_gp_services / nat_gp_fte_clinical) / 52.0, 1) if (nat_gp_services and nat_gp_fte_clinical) else None,
            "median_division_gp_fte_per_100k": med_of("gp_fte_per_100k", 1),
            "median_division_gp_visits_per_fte_week": med_of("gp_visits_per_gp_fte_per_week", 1),
            "gp_services_total": int(round(nat_gp_services)),
            "gp_services_per_person": round(nat_gp_services / nat_gp_erp, 2) if nat_gp_erp else None,
            "gp_avg_oop_aud": round(max(0.0, nat_gp_fees - nat_gp_benefits) / nat_gp_services, 2) if nat_gp_services else None,
            "gp_annual_oop_per_patient_aud": round(max(0.0, nat_gp_fees - nat_gp_benefits) / nat_gp_patients, 1) if nat_gp_patients else None,
            "gp_medicare_coverage_pct": round((nat_gp_benefits / nat_gp_fees) * 100.0, 1) if nat_gp_fees else None,
            "specialist_avg_oop_aud": round(max(0.0, nat_spec_fees - nat_spec_benefits) / nat_spec_services, 2) if nat_spec_services else None,
            "specialist_annual_oop_per_patient_aud": round(max(0.0, nat_spec_fees - nat_spec_benefits) / nat_spec_patients, 1) if nat_spec_patients else None,
            "specialist_medicare_coverage_pct": round((nat_spec_benefits / nat_spec_fees) * 100.0, 1) if nat_spec_fees else None,
            "median_division_gp_avg_oop_aud": med_of("gp_avg_oop_aud", 2),
            "median_division_specialist_avg_oop_aud": med_of("specialist_avg_oop_aud", 2),
            "median_division_pad_asr_per_100k": med_of("pad_asr_per_100k", 1),
            "median_division_premature_asr_per_100k": med_of("premature_asr_per_100k", 1),
            "median_division_avg_age_years": med_of("avg_age_est_years", 1),
            "pad_deaths_5y_total": int(round(nat_pad_5y)),
            "premature_deaths_5y_total": int(round(nat_prem_5y)),
            "all_deaths_5y_total": int(round(nat_deaths_5y)),
            "pad_pct_of_premature": round((nat_pad_5y / nat_prem_5y) * 100.0, 1) if nat_prem_5y else None,
        },
        "correlations": correlations,
        "by_division_key": by_division_key,
    }

    OUTPUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    res = run(force_refresh_hwd="--refresh-hwd" in sys.argv)
    ns = res["national_summary"]
    c = res["correlations"]
    print(f"[Medicare & Health Outcomes] {ns['divisions_covered']}/150 divisions -> {OUTPUT_PATH}")
    print(
        f"  GP Workforce (NHWDS {ns['nhwds_year']}): {ns['gp_headcount_total']:,} specialist GPs | "
        f"{ns['gp_fte_clinical_total']:,.1f} Clinical FTE ({ns['gp_fte_per_100k']}/100k, "
        f"1 GP FTE per {ns['residents_per_gp_fte']:,} residents) | "
        f"avg {ns['gp_visits_per_gp_fte_per_week']} Medicare visits/GP FTE/week"
    )
    print(
        f"  GP (2024-25): {ns['gp_services_per_person']} visits/person | avg OOP ${ns['gp_avg_oop_aud']}/visit "
        f"(${ns['gp_annual_oop_per_patient_aud']}/patient/yr) | Medicare covers {ns['gp_medicare_coverage_pct']}% of GP fees"
    )
    print(
        f"  Specialists (2024-25): avg OOP ${ns['specialist_avg_oop_aud']}/visit "
        f"(${ns['specialist_annual_oop_per_patient_aud']}/patient/yr) | Medicare covers {ns['specialist_medicare_coverage_pct']}% of specialist fees"
    )
    print(
        f"  MORT (2020-2024): median PAD ASR = {ns['median_division_pad_asr_per_100k']}/100k | "
        f"{ns['pad_pct_of_premature']}% of <75 deaths potentially avoidable ({ns['pad_deaths_5y_total']:,} over 5 yrs)"
    )
    print("  Correlations across 150 divisions (Pearson r):")
    for k, v in c.items():
        print(f"    {k:34s}: r = {v['r']:+.3f} (n={v['n']})")

    # Print extremes
    divs = list(res["by_division_key"].values())
    top_gp_fte = sorted(divs, key=lambda x: x["gp_fte_per_100k"] or 0, reverse=True)[:5]
    low_gp_fte = sorted(divs, key=lambda x: x["gp_fte_per_100k"] or 9999)[:5]
    top_workload = sorted(divs, key=lambda x: x["gp_visits_per_gp_fte_per_week"] or 0, reverse=True)[:5]
    low_workload = sorted(divs, key=lambda x: x["gp_visits_per_gp_fte_per_week"] or 9999)[:5]
    print("  Highest Clinical GPs / 100k:", [(d["division"], d["state"], d["gp_fte_per_100k"], f"hc={d['gp_headcount']}") for d in top_gp_fte])
    print("  Lowest  Clinical GPs / 100k:", [(d["division"], d["state"], d["gp_fte_per_100k"], f"hc={d['gp_headcount']}") for d in low_gp_fte])
    print("  Highest GP Workload (visits/FTE/wk):", [(d["division"], d["state"], d["gp_visits_per_gp_fte_per_week"]) for d in top_workload])
    print("  Lowest  GP Workload (visits/FTE/wk):", [(d["division"], d["state"], d["gp_visits_per_gp_fte_per_week"]) for d in low_workload])


if __name__ == "__main__":
    main()
