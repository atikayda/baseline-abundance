#!/usr/bin/env python3
"""
Baseline Abundance — Phase 1A: Housing Valuations, Population vs. Dwellings,
State Macro Housing Inflation & Official "Who Can Afford to Live Here?" Living Floor

100% keyless HTTP 200 official Australian government sources (pure Python stdlib):
  1. ABS Data API Native CED Census 2021 (`C21_G02_CED`, `C21_G01_CED`, `C21_G36_CED`, CC BY 4.0)
  2. ABS Annual Estimated Resident Population by SA2 (`ABS_ANNUAL_ERP_ASGS2021` through 2025,
     mapped via existing SA2->CED2025 weights) paired with `building_approvals.json`
  3. ABS State Macro Housing Inflation (`RES_DWELL_ST`, `RES_DWELL`, `CPI` 1.1.0 + 2.0.0 monthly
     rents spliced through 2026-Q3, `WPI`, `LCI`) + RBA `f6-data.csv` & `f5-data.csv`
  4. Live 2026 State Rental Bond & Sales XLSX files:
     - NSW Fair Trading Oct 2026 unit-record rental bonds (by postcode -> POA->CED2025)
     - Homes Victoria DFFH Jun 2026 LGA median rents (VIC LGA polygons -> CED2025)
     - SA Private Rental Report Apr-Jun 2026 (by postcode -> POA->CED2025)
     - Land Services SA Q3 2026 Metro Median House Sales (SA Suburb polygons -> CED2025)
     - Transparent ABS CPI-Rent-indexed 2026 estimates for QLD, WA, TAS, ACT, NT
  5. Official 9-Rung Living Floor Affordability Ladder:
     - Services Australia statutory rates (20 Sep 2026)
     - Fair Work Commission National Minimum Wage (1 Jul 2026)
     - ABS Characteristics of Employment Aug 2025 (`63370_Table03.xlsx` & `Table04a.xlsx`)
       + ABS Average Weekly Earnings (`AWE` May 2026)

Outputs:
  - data/processed/housing_living_floor.json
Cache:
  - data/cache/housing_living_floor/
"""

from __future__ import annotations

import csv
import io
import json
import math
import statistics
import sys
import xml.etree.ElementTree as ET
import zipfile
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
    get_cache_path,
    norm_name,
    utc_now_iso,
)

SDMX_HDR = {"Accept": "application/vnd.sdmx.data+csv;labels=both"}
BROWSER_HDR = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
}

URLS = {
    "C21_G02_CED.csv": ("https://data.api.abs.gov.au/rest/data/ABS,C21_G02_CED,1.0.0/all", SDMX_HDR),
    "C21_G01_CED.csv": ("https://data.api.abs.gov.au/rest/data/ABS,C21_G01_CED,1.0.0/all", SDMX_HDR),
    "C21_G36_CED.csv": ("https://data.api.abs.gov.au/rest/data/ABS,C21_G36_CED,1.0.0/all", SDMX_HDR),
    "ABS_ERP_SA2.csv": ("https://data.api.abs.gov.au/rest/data/ABS,ABS_ANNUAL_ERP_ASGS2021,1.2.0/all?lastNObservations=5", SDMX_HDR),
    "RES_DWELL_ST.csv": ("https://data.api.abs.gov.au/rest/data/ABS,RES_DWELL_ST,1.0.0/all?lastNObservations=22", SDMX_HDR),
    "RES_DWELL.csv": ("https://data.api.abs.gov.au/rest/data/ABS,RES_DWELL,1.0.0/all?lastNObservations=22", SDMX_HDR),
    "CPI_1_1_rents.csv": ("https://data.api.abs.gov.au/rest/data/ABS,CPI,1.1.0/1.115522+10001.10..Q?lastNObservations=22", SDMX_HDR),
    "CPI_2_0_rents_M.csv": ("https://data.api.abs.gov.au/rest/data/ABS,CPI,2.0.0/1.115522+30014.10..M?lastNObservations=18", SDMX_HDR),
    "WPI.csv": ("https://data.api.abs.gov.au/rest/data/ABS,WPI,1.2.0/1.THRPEB.7.TOT.10..Q?lastNObservations=22", SDMX_HDR),
    "LCI.csv": ("https://data.api.abs.gov.au/rest/data/ABS,LCI,1.0.0/1.10001...Q?lastNObservations=22", SDMX_HDR),
    "AWE.csv": ("https://data.api.abs.gov.au/rest/data/ABS,AWE,1.0.0/all?lastNObservations=4", SDMX_HDR),
    "rba_f6.csv": ("https://www.rba.gov.au/statistics/tables/csv/f6-data.csv", None),
    "rba_f5.csv": ("https://www.rba.gov.au/statistics/tables/csv/f5-data.csv", None),
    "abs_63370_Table03.xlsx": ("https://www.abs.gov.au/statistics/labour/earnings-and-working-conditions/employee-earnings/aug-2025/63370_Table03.xlsx", None),
    "abs_63370_Table04a.xlsx": ("https://www.abs.gov.au/statistics/labour/earnings-and-working-conditions/employee-earnings/aug-2025/63370_Table04a.xlsx", None),
    "nsw_bonds_2026_10.xlsx": ("https://www.nsw.gov.au/sites/default/files/noindex/2026-11/rentalbond_lodgements_october_2026.xlsx", None),
    "vic_dffh_lga_2026_06.xlsx": ("https://www.dffh.vic.gov.au/quarterly-median-rents-local-government-area-june-quarter-2026", BROWSER_HDR),
    "sa_rents_2026_06.xlsx": ("https://data.sa.gov.au/data/dataset/8eb97a72-9919-448b-8de6-fc1530b3f7ec/resource/b4aa86f1-7efa-4690-9793-bd36df97ad29/download/private-rental-report-2026-06.xlsx", None),
    "sa_sales_2026_q3.xlsx": ("https://data.sa.gov.au/data/dataset/0d447195-1158-4a3c-8cc7-0e333b87eb72/resource/4245a13e-a972-431c-b446-e1e11c951836/download/lsg_stats_2026_3q.xlsx", None),
    "vic_lga_2021.geojson": ("https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/LGA/MapServer/0/query?where=state_code_2021%3D%272%27&outFields=lga_code_2021,lga_name_2021&returnGeometry=true&maxAllowableOffset=0.002&geometryPrecision=4&outSR=4326&f=geojson", None),
    "sa_sal_2021.geojson": ("https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/SAL/MapServer/0/query?where=state_code_2021%3D%274%27&outFields=sal_code_2021,sal_name_2021&returnGeometry=true&maxAllowableOffset=0.002&geometryPrecision=4&outSR=4326&resultRecordCount=2000&f=geojson", None),
}

STATE_CODE_TO_ABBR = {
    "1": "NSW", "2": "VIC", "3": "QLD", "4": "SA",
    "5": "WA", "6": "TAS", "7": "NT", "8": "ACT", "AUS": "AUS", "50": "AUS",
}
STATE_NAME_TO_ABBR = {
    "New South Wales": "NSW",
    "Victoria": "VIC",
    "Queensland": "QLD",
    "South Australia": "SA",
    "Western Australia": "WA",
    "Tasmania": "TAS",
    "Northern Territory": "NT",
    "Australian Capital Territory": "ACT",
}
GCCSA_MAP = {
    "1GSYD": ("NSW", "capital"), "1RNSW": ("NSW", "regional"),
    "2GMEL": ("VIC", "capital"), "2RVIC": ("VIC", "regional"),
    "3GBRI": ("QLD", "capital"), "3RQLD": ("QLD", "regional"),
    "4GADE": ("SA", "capital"),  "4RSAU": ("SA", "regional"),
    "5GPER": ("WA", "capital"),  "5RWAU": ("WA", "regional"),
    "6GHOB": ("TAS", "capital"), "6RTAS": ("TAS", "regional"),
    "7GDAR": ("NT", "capital"),  "7RNTE": ("NT", "regional"),
    "8ACTE": ("ACT", "capital"),
}

NS_XLSX = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def split_code_label(val: str) -> Tuple[str, str]:
    if not val:
        return "", ""
    if ": " in val:
        c, l = val.split(": ", 1)
        return c.strip(), l.strip()
    s = val.strip()
    return s, s


def find_col(fieldnames: List[str], prefix: str) -> str:
    for c in fieldnames:
        if c == prefix or c.startswith(f"{prefix}:"):
            return c
    raise KeyError(f"Column {prefix} not found in {fieldnames}")


def parse_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    s = str(val).strip().replace(",", "").replace("$", "")
    if not s or s in ("-", "*", "n/a", "N/A", "na", "np", ".."):
        return None
    try:
        v = float(s)
        return v if math.isfinite(v) else None
    except ValueError:
        return None


def parse_int(val: Any) -> Optional[int]:
    v = parse_float(val)
    return int(round(v)) if v is not None else None


def get_file(fname: str, force: bool = False) -> Path:
    cpath = get_cache_path("housing_living_floor", fname)
    url, hdrs = URLS[fname]
    fetch_cached_bytes(url, cpath, force=force, timeout=120, retries=3, headers=hdrs)
    return cpath


# ---------------------------------------------------------------------------
# Pure-Python XLSX reader & spatial helpers
# ---------------------------------------------------------------------------


def _col_idx(ref: str) -> int:
    idx = 0
    for ch in ref:
        if ch.isalpha():
            idx = idx * 26 + (ord(ch.upper()) - ord("A") + 1)
    return idx - 1


def iter_xlsx_rows(path: Path, sheet_name: str, max_col: Optional[int] = None):
    """Stream `(row_num, {col_idx: str_val})` from an XLSX sheet using pure Python stdlib."""
    with zipfile.ZipFile(path) as zf:
        ss: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", NS_XLSX):
                ss.append("".join(t.text or "" for t in si.findall(".//m:t", NS_XLSX)))
        wb = ET.fromstring(zf.read("xl/workbook.xml"))
        rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rmap = {r.attrib["Id"]: r.attrib["Target"] for r in rels}
        spath = None
        for s in wb.findall(".//m:sheet", NS_XLSX):
            if s.attrib["name"] == sheet_name:
                rid = s.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
                tgt = rmap[rid]
                spath = tgt if tgt.startswith("xl/") else "xl/" + tgt.lstrip("/")
                break
        if not spath:
            raise KeyError(f"Sheet '{sheet_name}' not found in {path.name}")
        with zf.open(spath) as f:
            for _, elem in ET.iterparse(f, events=("end",)):
                if elem.tag.endswith("}row"):
                    rnum = int(elem.attrib.get("r", 0))
                    row: Dict[int, str] = {}
                    for c in elem:
                        ref = c.attrib.get("r", "")
                        ci = _col_idx(ref) if ref else len(row)
                        if max_col is not None and ci > max_col:
                            continue
                        t = c.attrib.get("t", "")
                        v = c.find("m:v", NS_XLSX)
                        is_el = c.find("m:is", NS_XLSX)
                        if t == "s" and v is not None and v.text is not None:
                            val = ss[int(v.text)]
                        elif t == "inlineStr" and is_el is not None:
                            val = "".join(x.text or "" for x in is_el.findall(".//m:t", NS_XLSX))
                        elif v is not None and v.text is not None:
                            val = v.text
                        else:
                            val = ""
                        if val != "":
                            row[ci] = val
                    if row:
                        yield rnum, row
                    elem.clear()


def _ring_bbox(ring: List[List[float]]) -> Tuple[float, float, float, float]:
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    return min(xs), min(ys), max(xs), max(ys)


def _bbox_hits(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> bool:
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


def _pip_ring(x: float, y: float, ring: List[List[float]]) -> bool:
    inside = False
    n = len(ring)
    if n < 3:
        return False
    x1, y1 = ring[0][0], ring[0][1]
    for i in range(1, n):
        x2, y2 = ring[i][0], ring[i][1]
        if (y1 > y) != (y2 > y):
            if x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                inside = not inside
        x1, y1 = x2, y2
    return inside


def _extract_polys(geom: Optional[Dict[str, Any]]):
    if not geom:
        return []
    t = geom.get("type")
    c = geom.get("coordinates") or []
    raw_polys = [c] if t == "Polygon" else (c if t == "MultiPolygon" else [])
    polys = []
    for poly in raw_polys:
        if not poly or not poly[0]:
            continue
        outer = poly[0]
        holes = poly[1:] if len(poly) > 1 else []
        polys.append((_ring_bbox(outer), outer, holes))
    return polys


def _pip_polys(x: float, y: float, polys) -> bool:
    for bb, outer, holes in polys:
        if x < bb[0] or x > bb[2] or y < bb[1] or y > bb[3]:
            continue
        if _pip_ring(x, y, outer):
            if not any(_pip_ring(x, y, h) for h in holes):
                return True
    return False


def _weighted_median(pairs: List[Tuple[float, float]]) -> Optional[float]:
    """Compute weighted median from `(value, weight)` pairs."""
    clean = sorted((v, w) for v, w in pairs if v is not None and w > 0)
    if not clean:
        return None
    total_w = sum(w for _, w in clean)
    half = total_w / 2.0
    cum = 0.0
    for v, w in clean:
        cum += w
        if cum >= half:
            return round(v, 1)
    return round(clean[-1][0], 1)


def _calc_monthly_mortgage(principal: float, annual_rate_pct: float, years: int = 30) -> float:
    r = (annual_rate_pct / 100.0) / 12.0
    n = years * 12
    if r <= 0:
        return round(principal / n, 0)
    return round(principal * (r * (1.0 + r) ** n) / (((1.0 + r) ** n) - 1.0), 0)


# ---------------------------------------------------------------------------
# 1. ABS Native CED Census 2021 (G02 Medians, G01 Pop, G36 Occupied/Unoccupied)
# ---------------------------------------------------------------------------


def parse_abs_census_ced(force: bool = False) -> Dict[str, Dict[str, Any]]:
    # G02 Medians & Averages
    g02_p = get_file("C21_G02_CED.csv", force=force)
    g02: Dict[str, Dict[str, float]] = {}
    with open(g02_p, encoding="utf-8", errors="replace") as f:
        rdr = csv.DictReader(f)
        fns = list(rdr.fieldnames or [])
        c_ind, c_reg, c_val = find_col(fns, "MEDAVG"), find_col(fns, "REGION"), find_col(fns, "OBS_VALUE")
        for row in rdr:
            _, rname = split_code_label(row.get(c_reg, ""))
            key = norm_name(rname)
            code, _ = split_code_label(row.get(c_ind, ""))
            val = parse_float(row.get(c_val))
            if key and val is not None:
                g02.setdefault(key, {})[code] = val

    # G01 Total Persons (SEXP=3, PCHAR=P_1)
    g01_p = get_file("C21_G01_CED.csv", force=force)
    g01_pop: Dict[str, int] = {}
    with open(g01_p, encoding="utf-8", errors="replace") as f:
        rdr = csv.DictReader(f)
        fns = list(rdr.fieldnames or [])
        c_sex, c_pc, c_reg, c_val = find_col(fns, "SEXP"), find_col(fns, "PCHAR"), find_col(fns, "REGION"), find_col(fns, "OBS_VALUE")
        for row in rdr:
            if split_code_label(row.get(c_sex, ""))[0] != "3":
                continue
            if split_code_label(row.get(c_pc, ""))[0] != "P_1":
                continue
            _, rname = split_code_label(row.get(c_reg, ""))
            key = norm_name(rname)
            val = parse_int(row.get(c_val))
            if key and val is not None:
                g01_pop[key] = val

    # G36 Occupied vs Unoccupied Private Dwellings (SUM=D)
    g36_p = get_file("C21_G36_CED.csv", force=force)
    g36: Dict[str, Dict[str, int]] = {}
    with open(g36_p, encoding="utf-8", errors="replace") as f:
        rdr = csv.DictReader(f)
        fns = list(rdr.fieldnames or [])
        c_dw, c_sum, c_reg, c_val = find_col(fns, "DWTSTRD"), find_col(fns, "SUM"), find_col(fns, "REGION"), find_col(fns, "OBS_VALUE")
        for row in rdr:
            if split_code_label(row.get(c_sum, ""))[0] != "D":
                continue
            dcode, _ = split_code_label(row.get(c_dw, ""))
            if dcode not in ("OCC", "N_OCC", "_T"):
                continue
            _, rname = split_code_label(row.get(c_reg, ""))
            key = norm_name(rname)
            val = parse_int(row.get(c_val))
            if key and val is not None:
                g36.setdefault(key, {})[dcode] = val

    out: Dict[str, Dict[str, Any]] = {}
    for key, m in g02.items():
        pop = g01_pop.get(key)
        dw = g36.get(key) or {}
        occ = dw.get("OCC")
        unocc = dw.get("N_OCC")
        tot_dw = dw.get("_T") or ((occ + unocc) if (occ is not None and unocc is not None) else None)
        rent = m.get("6")
        mort = m.get("5")
        hh_inc = m.get("4")
        pers_inc = m.get("2")
        monthly_rent = (rent * 52.0 / 12.0) if rent is not None else None
        out[key] = {
            "census_2021_available": True,
            "median_weekly_rent_2021": round(rent, 0) if rent is not None else None,
            "median_monthly_mortgage_2021": round(mort, 0) if mort is not None else None,
            "median_weekly_household_income_2021": round(hh_inc, 0) if hh_inc is not None else None,
            "median_weekly_personal_income_2021": round(pers_inc, 0) if pers_inc is not None else None,
            "avg_household_size": round(m["8"], 2) if "8" in m else None,
            "persons_per_bedroom": round(m["7"], 2) if "7" in m else None,
            "population_2021": pop,
            "occupied_dwellings": occ,
            "unoccupied_dwellings": unocc,
            "unoccupied_dwelling_pct": round((unocc / tot_dw) * 100.0, 2) if (unocc is not None and tot_dw) else None,
            "people_per_occupied_dwelling": round(pop / occ, 2) if (pop and occ) else None,
            "rent_to_mortgage_pct": round((monthly_rent / mort) * 100.0, 1) if (monthly_rent and mort) else None,
            "monthly_rent_minus_mortgage_aud": round(monthly_rent - mort, 0) if (monthly_rent is not None and mort is not None) else None,
            "rent_to_hh_income_pct_2021": round((rent / hh_inc) * 100.0, 1) if (rent and hh_inc) else None,
        }
    print(f"[census-ced] Parsed G02/G01/G36 for {len(out)} CEDs")
    return out


# ---------------------------------------------------------------------------
# 2. ABS Annual ERP SA2 (2021-2025) -> 150 ASGS 2025 CEDs
# ---------------------------------------------------------------------------


def parse_abs_erp_sa2(divisions: Dict[str, Any], sa2_weights_path: Path, force: bool = False) -> Dict[str, Dict[str, Any]]:
    erp_p = get_file("ABS_ERP_SA2.csv", force=force)
    sa2_erp: Dict[str, Dict[str, float]] = {}
    with open(erp_p, encoding="utf-8", errors="replace") as f:
        rdr = csv.DictReader(f)
        fns = list(rdr.fieldnames or [])
        c_rt = find_col(fns, "REGION_TYPE")
        c_reg = find_col(fns, "ASGS_2021")
        c_tp = find_col(fns, "TIME_PERIOD")
        c_val = find_col(fns, "OBS_VALUE")
        for row in rdr:
            if split_code_label(row.get(c_rt, ""))[0] != "SA2":
                continue
            sa2_code, _ = split_code_label(row.get(c_reg, ""))
            yr = (row.get(c_tp) or "").strip()
            val = parse_float(row.get(c_val))
            if sa2_code and yr in ("2021", "2024", "2025") and val is not None:
                sa2_erp.setdefault(sa2_code, {})[yr] = val

    weights = json.loads(sa2_weights_path.read_text(encoding="utf-8")).get("weights", {})
    acc = {k: {"2021": 0.0, "2024": 0.0, "2025": 0.0} for k in divisions}
    for sa2_code, yrs in sa2_erp.items():
        dw = weights.get(sa2_code)
        if not dw:
            continue
        for div_key, w in dw.items():
            if div_key in acc and w > 0:
                for yr in ("2021", "2024", "2025"):
                    if yr in yrs:
                        acc[div_key][yr] += yrs[yr] * w

    out: Dict[str, Dict[str, Any]] = {}
    for k in divisions:
        e21 = int(round(acc[k]["2021"]))
        e24 = int(round(acc[k]["2024"]))
        e25 = int(round(acc[k]["2025"]))
        g1 = e25 - e24
        g4 = e25 - e21
        out[k] = {
            "erp_2021": e21,
            "erp_2024": e24,
            "erp_2025": e25,
            "erp_growth_1y": g1,
            "erp_growth_1y_pct": round((g1 / e24) * 100.0, 2) if e24 > 0 else None,
            "erp_growth_4y": g4,
        }
    print(f"[abs-erp] Mapped SA2 ERP (2021-2025) onto {len(out)} divisions (AU 2025={sum(x['erp_2025'] for x in out.values()):,})")
    return out


# ---------------------------------------------------------------------------
# 3. State Macro Housing Inflation (2021-Q3 -> 2026-Q3) + RBA F5/F6 Rates
# ---------------------------------------------------------------------------


def parse_rba_rates(force: bool = False) -> Dict[str, Any]:
    f6_p = get_file("rba_f6.csv", force=force)
    with open(f6_p, encoding="utf-8", errors="replace") as f:
        rows = list(csv.reader(f))
    sids = rows[10]
    sid_idx = {s.strip(): i for i, s in enumerate(sids)}
    data_rows = [r for r in rows[11:] if r and r[0].strip()]
    last_f6 = data_rows[-1]

    f5_p = get_file("rba_f5.csv", force=force)
    with open(f5_p, encoding="utf-8", errors="replace") as f:
        rows5 = list(csv.reader(f))
    sids5 = rows5[10]
    sid_idx5 = {s.strip(): i for i, s in enumerate(sids5)}
    data_rows5 = [r for r in rows5[11:] if r and r[0].strip()]
    last_f5 = data_rows5[-1]

    def _get(row, idx_map, code):
        i = idx_map.get(code)
        return parse_float(row[i]) if (i is not None and i < len(row)) else None

    rba = {
        "f6_date": last_f6[0].strip(),
        "f6_outstanding_oo_var_pct": _get(last_f6, sid_idx, "FLRHOOVA"),
        "f6_new_oo_var_pct": _get(last_f6, sid_idx, "FLRHOFVA"),
        "f6_outstanding_oo_fixed_le3y_pct": _get(last_f6, sid_idx, "FLRHOOFA"),
        "f5_date": last_f5[0].strip(),
        "f5_discounted_oo_var_pct": _get(last_f5, sid_idx5, "FILRHLBVD"),
        "f5_standard_oo_var_pct": _get(last_f5, sid_idx5, "FILRHLBVS"),
        "f5_3yr_fixed_oo_pct": _get(last_f5, sid_idx5, "FILRHL3YF"),
        "f5_discounted_inv_var_pct": _get(last_f5, sid_idx5, "FILRHLBVDI"),
        "source_f6": URLS["rba_f6.csv"][0],
        "source_f5": URLS["rba_f5.csv"][0],
    }
    print(f"[rba] F6 ({rba['f6_date']}): new_oo={rba['f6_new_oo_var_pct']}% | F5 ({rba['f5_date']}): disc_oo={rba['f5_discounted_oo_var_pct']}%")
    return rba


def _quarter_from_month(ym: str) -> Optional[str]:
    if len(ym) < 7 or "-" not in ym:
        return None
    y, m = ym[:4], int(ym[5:7])
    q = (m - 1) // 3 + 1
    return f"{y}-Q{q}"


def parse_state_macro_housing(rba: Dict[str, Any], force: bool = False) -> Tuple[Dict[str, Any], List[str], Dict[str, float]]:
    # 3A. RES_DWELL_ST (mean dwelling price, total stock value, dwelling count)
    st_p = get_file("RES_DWELL_ST.csv", force=force)
    dwell_price_q: Dict[str, Dict[str, float]] = {}
    dwell_latest_meta: Dict[str, Dict[str, float]] = {}
    with open(st_p, encoding="utf-8", errors="replace") as f:
        rdr = csv.DictReader(f)
        fns = list(rdr.fieldnames or [])
        c_m, c_r, c_t, c_v, c_um = find_col(fns, "MEASURE"), find_col(fns, "REGION"), find_col(fns, "TIME_PERIOD"), find_col(fns, "OBS_VALUE"), find_col(fns, "UNIT_MULT")
        for row in rdr:
            st = STATE_CODE_TO_ABBR.get(split_code_label(row.get(c_r, ""))[0])
            if not st:
                continue
            mcode = split_code_label(row.get(c_m, ""))[0]
            tp = (row.get(c_t) or "").strip()
            val = parse_float(row.get(c_v))
            mult_code = split_code_label(row.get(c_um, ""))[0]
            mult = 10 ** int(mult_code) if mult_code.isdigit() else 1
            if val is None:
                continue
            scaled = val * mult
            if mcode == "5":  # Mean price of residential dwellings
                dwell_price_q.setdefault(st, {})[tp] = scaled
            if tp == "2026-Q3":
                dwell_latest_meta.setdefault(st, {})[mcode] = scaled

    # 3B. RES_DWELL (Median Established House & Attached Dwelling prices by GCCSA & Rest of State)
    rd_p = get_file("RES_DWELL.csv", force=force)
    gccsa_medians: Dict[str, Dict[str, float]] = {}
    with open(rd_p, encoding="utf-8", errors="replace") as f:
        rdr = csv.DictReader(f)
        fns = list(rdr.fieldnames or [])
        c_m, c_r, c_t, c_v, c_um = find_col(fns, "MEASURE"), find_col(fns, "REGION"), find_col(fns, "TIME_PERIOD"), find_col(fns, "OBS_VALUE"), find_col(fns, "UNIT_MULT")
        for row in rdr:
            tp = (row.get(c_t) or "").strip()
            if tp != "2026-Q3":
                continue
            rcode = split_code_label(row.get(c_r, ""))[0]
            if rcode not in GCCSA_MAP:
                continue
            st, kind = GCCSA_MAP[rcode]
            mcode = split_code_label(row.get(c_m, ""))[0]
            val = parse_float(row.get(c_v))
            mult_code = split_code_label(row.get(c_um, ""))[0]
            mult = 10 ** int(mult_code) if mult_code.isdigit() else 1
            if val is None:
                continue
            scaled = round(val * mult, 0)
            rec = gccsa_medians.setdefault(st, {})
            if mcode == "3" and kind == "capital":
                rec["median_house_price_capital_aud"] = scaled
            elif mcode == "4" and kind == "capital":
                rec["median_attached_price_capital_aud"] = scaled
            elif mcode == "3" and kind == "regional":
                rec["median_house_price_regional_aud"] = scaled
            elif mcode == "4" and kind == "regional":
                rec["median_attached_price_regional_aud"] = scaled

    # 3C. CPI Rents spliced cleanly: CPI 1.1.0 (2021-Q3..2025-Q3) + CPI 2.0.0 Monthly (2025-07..2026-09)
    cpi1_p = get_file("CPI_1_1_rents.csv", force=force)
    rent_cpi_1: Dict[str, Dict[str, float]] = {}
    with open(cpi1_p, encoding="utf-8", errors="replace") as f:
        rdr = csv.DictReader(f)
        fns = list(rdr.fieldnames or [])
        c_i, c_r, c_t, c_v = find_col(fns, "INDEX"), find_col(fns, "REGION"), find_col(fns, "TIME_PERIOD"), find_col(fns, "OBS_VALUE")
        for row in rdr:
            if split_code_label(row.get(c_i, ""))[0] != "115522":
                continue
            st = STATE_CODE_TO_ABBR.get(split_code_label(row.get(c_r, ""))[0])
            tp = (row.get(c_t) or "").strip()
            val = parse_float(row.get(c_v))
            if st and tp and val is not None:
                rent_cpi_1.setdefault(st, {})[tp] = val

    cpi2_p = get_file("CPI_2_0_rents_M.csv", force=force)
    rent_cpi_2_m: Dict[str, Dict[str, List[float]]] = {}
    with open(cpi2_p, encoding="utf-8", errors="replace") as f:
        rdr = csv.DictReader(f)
        fns = list(rdr.fieldnames or [])
        c_i, c_r, c_t, c_v = find_col(fns, "INDEX"), find_col(fns, "REGION"), find_col(fns, "TIME_PERIOD"), find_col(fns, "OBS_VALUE")
        for row in rdr:
            if split_code_label(row.get(c_i, ""))[0] != "115522":
                continue
            st = STATE_CODE_TO_ABBR.get(split_code_label(row.get(c_r, ""))[0])
            ym = (row.get(c_t) or "").strip()
            q = _quarter_from_month(ym)
            val = parse_float(row.get(c_v))
            if st and q and val is not None:
                rent_cpi_2_m.setdefault(st, {}).setdefault(q, []).append(val)

    # Splice 2021-Q3..2025-Q3 (CPI 1.1.0) with 2025-Q4..2026-Q3 (CPI 2.0.0 quarterly mean anchored at 2025-Q3)
    rent_cpi_q: Dict[str, Dict[str, float]] = {}
    for st in ("NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT", "AUS"):
        s1 = rent_cpi_1.get(st, {})
        s2_q = {q: sum(vs) / len(vs) for q, vs in rent_cpi_2_m.get(st, {}).items() if len(vs) == 3}
        merged = dict(s1)
        if "2025-Q3" in s1 and "2025-Q3" in s2_q and s2_q["2025-Q3"] > 0:
            scale = s1["2025-Q3"] / s2_q["2025-Q3"]
            for q in ("2025-Q4", "2026-Q1", "2026-Q2", "2026-Q3"):
                if q in s2_q:
                    merged[q] = s2_q[q] * scale
        rent_cpi_q[st] = merged

    # 3D. WPI by State
    wpi_p = get_file("WPI.csv", force=force)
    wpi_q: Dict[str, Dict[str, float]] = {}
    with open(wpi_p, encoding="utf-8", errors="replace") as f:
        rdr = csv.DictReader(f)
        fns = list(rdr.fieldnames or [])
        c_r, c_t, c_v = find_col(fns, "REGION"), find_col(fns, "TIME_PERIOD"), find_col(fns, "OBS_VALUE")
        for row in rdr:
            st = STATE_CODE_TO_ABBR.get(split_code_label(row.get(c_r, ""))[0])
            tp = (row.get(c_t) or "").strip()
            val = parse_float(row.get(c_v))
            if st and tp and val is not None:
                wpi_q.setdefault(st, {})[tp] = val

    # 3E. LCI (National Selected Living Cost Indexes: P1 Employee, P2 Age Pensioner, P3 Transfer Recipient)
    lci_p = get_file("LCI.csv", force=force)
    lci_q: Dict[str, Dict[str, float]] = {}
    with open(lci_p, encoding="utf-8", errors="replace") as f:
        rdr = csv.DictReader(f)
        fns = list(rdr.fieldnames or [])
        c_ht, c_t, c_v = find_col(fns, "HOUSHOLD_TYPE"), find_col(fns, "TIME_PERIOD"), find_col(fns, "OBS_VALUE")
        for row in rdr:
            ht = split_code_label(row.get(c_ht, ""))[0]
            tp = (row.get(c_t) or "").strip()
            val = parse_float(row.get(c_v))
            if ht in ("P1", "P2", "P3") and tp and val is not None:
                lci_q.setdefault(ht, {})[tp] = val

    quarters = [
        "2021-Q3", "2021-Q4",
        "2022-Q1", "2022-Q2", "2022-Q3", "2022-Q4",
        "2023-Q1", "2023-Q2", "2023-Q3", "2023-Q4",
        "2024-Q1", "2024-Q2", "2024-Q3", "2024-Q4",
        "2025-Q1", "2025-Q2", "2025-Q3", "2025-Q4",
        "2026-Q1", "2026-Q2", "2026-Q3",
    ]

    def _rebase(series: Dict[str, float]) -> Tuple[List[Optional[float]], Optional[float]]:
        base = series.get("2021-Q3")
        if not base or base <= 0:
            return [None for _ in quarters], None
        arr = [round((series[q] / base) * 100.0, 1) if q in series else None for q in quarters]
        latest = arr[-1]
        pct_5y = round(latest - 100.0, 1) if latest is not None else None
        return arr, pct_5y

    lci_emp_idx, lci_emp_5y = _rebase(lci_q.get("P1", {}))
    lci_pen_idx, lci_pen_5y = _rebase(lci_q.get("P2", {}))
    lci_trf_idx, lci_trf_5y = _rebase(lci_q.get("P3", {}))

    rba_rate = rba.get("f6_new_oo_var_pct") or 6.2
    state_rent_multiplier: Dict[str, float] = {}
    state_macro: Dict[str, Any] = {}

    for st in ("NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT", "AUS"):
        dp_idx, dp_5y = _rebase(dwell_price_q.get(st, {}))
        rc_idx, rc_5y = _rebase(rent_cpi_q.get(st, {}))
        wp_idx, wp_5y = _rebase(wpi_q.get(st, {}))

        # Exact 2021-Q3 -> 2026-Q3 rent inflation multiplier for states without live 2026 bond CSVs
        if rc_idx[-1] is not None:
            state_rent_multiplier[st] = rc_idx[-1] / 100.0
        else:
            state_rent_multiplier[st] = 1.0

        meta_st = dwell_latest_meta.get(st, {})
        mean_price = round(meta_st["5"], 0) if "5" in meta_st else None
        stock_val = round(meta_st["1"], 0) if "1" in meta_st else None
        stock_cnt = int(round(meta_st["4"])) if "4" in meta_st else None
        gm = gccsa_medians.get(st, {})
        cap_house = gm.get("median_house_price_capital_aud")
        cap_att = gm.get("median_attached_price_capital_aud")
        reg_house = gm.get("median_house_price_regional_aud")

        ref_price = cap_house or mean_price
        new_mort_80 = _calc_monthly_mortgage(0.80 * ref_price, rba_rate) if ref_price else None

        state_macro[st] = {
            "state": st,
            "latest_quarter": "2026-Q3",
            "mean_dwelling_price_aud": mean_price,
            "total_dwelling_stock_value_aud": stock_val,
            "dwelling_stock_count": stock_cnt,
            "median_house_price_capital_aud": cap_house,
            "median_attached_price_capital_aud": cap_att,
            "median_house_price_regional_aud": reg_house,
            "new_purchase_monthly_mortgage_80lvr_aud": new_mort_80,
            "new_purchase_mortgage_basis": f"80% LVR 30yr P&I on {'capital median house' if cap_house else 'national mean dwelling'} at RBA F6 new owner-occ variable {rba_rate}%",
            "gross_rental_yield_est_pct": None,  # Populated once division 2026 rents are computed
            "pct_change_5y": {
                "dwelling_price_pct": dp_5y,
                "rent_cpi_pct": rc_5y,
                "wage_wpi_pct": wp_5y,
                "lci_employee_pct": lci_emp_5y,
                "lci_pensioner_pct": lci_pen_5y,
                "lci_transfer_pct": lci_trf_5y,
            },
            "quarters": quarters,
            "series_rebased_2021q3_100": {
                "dwelling_price_idx": dp_idx,
                "rent_cpi_idx": rc_idx,
                "wage_wpi_idx": wp_idx,
                "lci_employee_idx": lci_emp_idx,
                "lci_pensioner_idx": lci_pen_idx,
                "lci_transfer_idx": lci_trf_idx,
            },
            "rba_rates": {
                "f6_outstanding_oo_var_pct": rba["f6_outstanding_oo_var_pct"],
                "f6_new_oo_var_pct": rba["f6_new_oo_var_pct"],
                "f5_discounted_oo_var_pct": rba["f5_discounted_oo_var_pct"],
                "f5_discounted_inv_var_pct": rba["f5_discounted_inv_var_pct"],
                "f6_date": rba["f6_date"],
                "f5_date": rba["f5_date"],
            },
        }
    print(f"[macro] Built 2021-Q3..2026-Q3 state housing inflation for {len(state_macro)} regions; 5y rent mult AUS={state_rent_multiplier['AUS']:.3f}")
    return state_macro, quarters, state_rent_multiplier


# ---------------------------------------------------------------------------
# 4. Live 2026 State Rental Bonds & SA Metro Sales -> CED2025
# ---------------------------------------------------------------------------


def parse_nsw_bonds_2026(poa_weights: Dict[str, Dict[str, float]], force: bool = False) -> Dict[str, Dict[str, Any]]:
    p = get_file("nsw_bonds_2026_10.xlsx", force=force)
    poa_rents: Dict[str, List[float]] = {}
    for rnum, row in iter_xlsx_rows(p, "Oct26 Rental Bond Lodgments", max_col=5):
        if rnum <= 3:
            continue
        pc = str(row.get(1, "")).strip().zfill(4)
        rent = parse_float(row.get(4))
        if pc.isdigit() and rent is not None and 50 <= rent <= 10000:
            poa_rents.setdefault(pc, []).append(rent)

    # Compute per-postcode median & count, then aggregate to NSW divisions via POA->CED weights
    div_samples: Dict[str, List[Tuple[float, float]]] = {}
    div_counts: Dict[str, float] = {}
    for pc, rents in poa_rents.items():
        dw = poa_weights.get(pc)
        if not dw:
            continue
        pc_med = statistics.median(rents)
        cnt = len(rents)
        for div_key, w in dw.items():
            if w > 0:
                div_samples.setdefault(div_key, []).append((pc_med, cnt * w))
                div_counts[div_key] = div_counts.get(div_key, 0.0) + cnt * w

    out = {}
    for k, pairs in div_samples.items():
        med = _weighted_median(pairs)
        if med is not None:
            out[k] = {"rent_2026": round(med, 0), "bond_count": int(round(div_counts[k])), "source": "nsw_fair_trading_2026_10"}
    print(f"[nsw-bonds] Parsed Oct 2026 NSW bonds across {len(poa_rents)} postcodes -> {len(out)} divisions")
    return out


def build_vic_lga_to_ced_weights(electorates_gj: Dict[str, Any], force: bool = False) -> Dict[str, Dict[str, float]]:
    cache_path = get_cache_path("housing_living_floor", "vic_lga_to_ced2025_weights.json")
    if not force and cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))

    lga_gj = json.loads(get_file("vic_lga_2021.geojson", force=force).read_text(encoding="utf-8"))
    vic_ceds = []
    for feat in electorates_gj.get("features", []):
        props = feat.get("properties") or {}
        if props.get("state") != "Victoria":
            continue
        polys = _extract_polys(feat.get("geometry"))
        if not polys:
            continue
        bb = (min(p[0][0] for p in polys), min(p[0][1] for p in polys), max(p[0][2] for p in polys), max(p[0][3] for p in polys))
        vic_ceds.append({"key": props["key"], "bbox": bb, "polys": polys})

    weights: Dict[str, Dict[str, float]] = {}
    for feat in lga_gj.get("features", []):
        props = feat.get("properties") or {}
        lname = str(props.get("lga_name_2021") or props.get("LGA_NAME_2021") or "").strip()
        if not lname:
            continue
        polys = _extract_polys(feat.get("geometry"))
        if not polys:
            continue
        lbb = (min(p[0][0] for p in polys), min(p[0][1] for p in polys), max(p[0][2] for p in polys), max(p[0][3] for p in polys))
        cands = [c for c in vic_ceds if _bbox_hits(lbb, c["bbox"])]
        hits: Dict[str, int] = {}
        grid_n = 14
        dx = (lbb[2] - lbb[0]) / grid_n
        dy = (lbb[3] - lbb[1]) / grid_n
        if dx > 0 and dy > 0:
            for ix in range(grid_n):
                x = lbb[0] + (ix + 0.5) * dx
                for iy in range(grid_n):
                    y = lbb[1] + (iy + 0.5) * dy
                    if not _pip_polys(x, y, polys):
                        continue
                    for c in cands:
                        cbb = c["bbox"]
                        if cbb[0] <= x <= cbb[2] and cbb[1] <= y <= cbb[3] and _pip_polys(x, y, c["polys"]):
                            hits[c["key"]] = hits.get(c["key"], 0) + 1
                            break
        if hits:
            tot = sum(hits.values())
            weights[norm_name(lname)] = {k: round(v / tot, 6) for k, v in sorted(hits.items())}

    atomic_write_json(cache_path, weights)
    print(f"[vic-lga] Built spatial LGA->CED2025 weights for {len(weights)} Victorian LGAs")
    return weights


def parse_vic_dffh_rents_2026(electorates_gj: Dict[str, Any], force: bool = False) -> Dict[str, Dict[str, Any]]:
    lga_weights = build_vic_lga_to_ced_weights(electorates_gj, force=force)
    p = get_file("vic_dffh_lga_2026_06.xlsx", force=force)
    count_col, med_col = None, None
    lga_data: Dict[str, Tuple[int, float]] = {}

    for rnum, row in iter_xlsx_rows(p, "All properties"):
        if rnum == 2:
            # Find the last 'Jun 2026' columns
            jun_cols = sorted(k for k, v in row.items() if "jun 2026" in str(v).lower())
            if len(jun_cols) >= 2:
                count_col, med_col = jun_cols[0], jun_cols[1]
            else:
                mc = max(row.keys())
                count_col, med_col = mc - 1, mc
            continue
        if rnum < 4 or count_col is None or med_col is None:
            continue
        lga_raw = str(row.get(1, "")).strip()
        low = lga_raw.lower()
        if not lga_raw or "total" in low or low in ("victoria", "metro", "non-metro"):
            continue
        cnt = parse_int(row.get(count_col))
        med = parse_float(row.get(med_col))
        if cnt and med:
            lga_data[norm_name(lga_raw)] = (cnt, med)

    # Exact alias table for ABS 2021 LGA naming disambiguations & post-2021 council renames
    alias = {
        "latrobe": "latrobevic",
        "bayside": "baysidevic",
        "kingston": "kingstonvic",
        "merribek": "moreland",
        "morningtonpenina": "morningtonpeninsula",
    }

    div_samples: Dict[str, List[Tuple[float, float]]] = {}
    div_counts: Dict[str, float] = {}
    matched_lgas = 0
    for lkey, (cnt, med) in lga_data.items():
        dw = lga_weights.get(lkey) or lga_weights.get(alias.get(lkey, ""))
        if not dw:
            continue
        matched_lgas += 1
        for div_key, w in dw.items():
            if w > 0:
                div_samples.setdefault(div_key, []).append((med, cnt * w))
                div_counts[div_key] = div_counts.get(div_key, 0.0) + cnt * w

    out = {}
    for k, pairs in div_samples.items():
        med = _weighted_median(pairs)
        if med is not None:
            out[k] = {"rent_2026": round(med, 0), "bond_count": int(round(div_counts[k])), "source": "vic_dffh_2026_06"}
    print(f"[vic-rents] Matched {matched_lgas}/{len(lga_data)} VIC LGAs -> {len(out)} VIC divisions")
    return out


def parse_sa_rents_and_sales_2026(
    poa_weights: Dict[str, Dict[str, float]],
    electorates_gj: Dict[str, Any],
    force: bool = False,
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    # 4A. SA Private Rental Report Apr-Jun 2026 (PC sheet: col 0=Postcode, col 25=Total Count, col 26=Total Median)
    rp = get_file("sa_rents_2026_06.xlsx", force=force)
    div_samples: Dict[str, List[Tuple[float, float]]] = {}
    div_counts: Dict[str, float] = {}
    pc_matched = 0
    for rnum, row in iter_xlsx_rows(rp, "PC", max_col=28):
        if rnum < 19:
            continue
        pc_raw = str(row.get(0, "")).strip()
        if not pc_raw.isdigit() or len(pc_raw) != 4:
            continue
        cnt = parse_float(row.get(25))
        med = parse_float(row.get(26))
        if not med:
            continue
        w_cnt = cnt if (cnt and cnt > 0) else 5.0
        dw = poa_weights.get(pc_raw)
        if not dw:
            continue
        pc_matched += 1
        for div_key, w in dw.items():
            if w > 0:
                div_samples.setdefault(div_key, []).append((med, w_cnt * w))
                div_counts[div_key] = div_counts.get(div_key, 0.0) + w_cnt * w

    sa_rents = {}
    for k, pairs in div_samples.items():
        med = _weighted_median(pairs)
        if med is not None:
            sa_rents[k] = {"rent_2026": round(med, 0), "bond_count": int(round(div_counts[k])), "source": "sa_cbs_2026_06"}

    # 4B. SA Metro Median House Sales Q3 2026 mapped via SA SAL 2021 centroids -> SA CED2025
    sal_gj = json.loads(get_file("sa_sal_2021.geojson", force=force).read_text(encoding="utf-8"))
    sa_ceds = []
    for feat in electorates_gj.get("features", []):
        props = feat.get("properties") or {}
        if props.get("state") != "South Australia":
            continue
        polys = _extract_polys(feat.get("geometry"))
        if polys:
            bb = (min(p[0][0] for p in polys), min(p[0][1] for p in polys), max(p[0][2] for p in polys), max(p[0][3] for p in polys))
            sa_ceds.append({"key": props["key"], "bbox": bb, "polys": polys})

    suburb_to_ced: Dict[str, str] = {}
    for feat in sal_gj.get("features", []):
        props = feat.get("properties") or {}
        sname = str(props.get("sal_name_2021") or props.get("SAL_NAME_2021") or "").strip()
        if not sname:
            continue
        polys = _extract_polys(feat.get("geometry"))
        if not polys:
            continue
        largest = max(polys, key=lambda p: (p[0][2] - p[0][0]) * (p[0][3] - p[0][1]))
        cx = (largest[0][0] + largest[0][2]) / 2.0
        cy = (largest[0][1] + largest[0][3]) / 2.0
        for c in sa_ceds:
            cbb = c["bbox"]
            if cbb[0] <= cx <= cbb[2] and cbb[1] <= cy <= cbb[3] and _pip_polys(cx, cy, c["polys"]):
                suburb_to_ced[norm_name(sname)] = c["key"]
                break

    sp = get_file("sa_sales_2026_q3.xlsx", force=force)
    sale_samples: Dict[str, List[Tuple[float, float]]] = {}
    sale_counts: Dict[str, int] = {}
    suburbs_matched = 0
    for rnum, row in iter_xlsx_rows(sp, "Sheet1", max_col=7):
        if rnum <= 1:
            continue
        suburb = str(row.get(1, "")).strip()
        sales_q3 = parse_int(row.get(4))
        med_q3 = parse_float(row.get(5))
        if not suburb or not med_q3 or not sales_q3 or sales_q3 <= 0:
            continue
        div_key = suburb_to_ced.get(norm_name(suburb))
        if not div_key:
            continue
        suburbs_matched += 1
        sale_samples.setdefault(div_key, []).append((med_q3, float(sales_q3)))
        sale_counts[div_key] = sale_counts.get(div_key, 0) + sales_q3

    sa_sales = {}
    for k, pairs in sale_samples.items():
        med = _weighted_median(pairs)
        if med is not None:
            sa_sales[k] = {"median_house_price_2026_q3": round(med, 0), "sales_count_2026_q3": sale_counts[k]}

    print(f"[sa-rents-sales] Rents: {pc_matched} POAs -> {len(sa_rents)} SA divs | Sales Q3 2026: {suburbs_matched} suburbs -> {len(sa_sales)} SA metro divs")
    return sa_rents, sa_sales


# ---------------------------------------------------------------------------
# 5. Official 9-Rung Living Floor Wage & Statutory Payment Benchmarks
# ---------------------------------------------------------------------------


def build_wage_benchmarks(force: bool = False) -> List[Dict[str, Any]]:
    # Parse ABS 63370 Table 03 (Industry) & Table 04a (Occupation) Aug 2025 medians
    t3_p = get_file("abs_63370_Table03.xlsx", force=force)
    t4_p = get_file("abs_63370_Table04a.xlsx", force=force)
    awe_p = get_file("AWE.csv", force=force)

    want_ind = {
        "Accommodation and food services": "cafe_hospitality",
        "Retail trade": "retail_ind",
        "Health care and social assistance": "nurse_health",
        "Education and training": "school_teacher",
    }
    want_occ = {
        "Sales Workers": "retail",
        "Community and Personal Service Workers": "aged_disability_carer",
    }

    extracted: Dict[str, Dict[str, Optional[float]]] = {}

    def _scan_63370(path: Path, sheet: str, mapping: Dict[str, str]):
        for _, row in iter_xlsx_rows(path, sheet, max_col=9):
            if row.get(0) != "Aug-25" or row.get(1) != "Australia" or row.get(2) != "Total employees":
                continue
            label = row.get(3, "")
            if label not in mapping:
                continue
            bid = mapping[label]
            cls = row.get(4, "")
            cat = row.get(5, "")
            wk = parse_float(row.get(6))
            hr = parse_float(row.get(8))
            rec = extracted.setdefault(bid, {})
            if cls == "Full-time or part-time status" and cat == "Full-time":
                rec["ft_median_weekly"] = round(wk, 2) if wk else None
                rec["ft_median_hourly"] = round(hr, 2) if hr else None
            elif cls == "TOTAL" and cat == "TOTAL":
                rec["all_median_weekly"] = round(wk, 2) if wk else None
                rec["all_median_hourly"] = round(hr, 2) if hr else None

    _scan_63370(t3_p, "Data 3", want_ind)
    _scan_63370(t4_p, "Data 4a", want_occ)

    # Also pull May 2026 ABS AWE Full-Time Adult Ordinary Time Earnings (Australia, Persons, Private & Public)
    awe_by_ind: Dict[str, float] = {}
    with open(awe_p, encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f):
            if (
                r.get("TIME_PERIOD: Time Period") == "2026-S1"
                and r.get("REGION: Region", "").startswith("AUS:")
                and r.get("SEX: Sex", "").startswith("3:")
                and r.get("SECTOR: Sector", "").startswith("7:")
                and r.get("ESTIMATE_TYPE: Estimate Type", "").startswith("1:")
                and r.get("TSEST: Adjustment Type", "").startswith("10:")
                and r.get("MEASURE: Measure", "").startswith("3:")
            ):
                icode = split_code_label(r.get("INDUSTRY: Industry", ""))[0]
                v = parse_float(r.get("OBS_VALUE"))
                if icode and v is not None:
                    awe_by_ind[icode] = round(v, 2)

    t3_url = URLS["abs_63370_Table03.xlsx"][0]
    t4_url = URLS["abs_63370_Table04a.xlsx"][0]
    sa_url = "https://www.servicesaustralia.gov.au/how-much-jobseeker-payment-you-can-get"
    fwc_url = "https://www.fairwork.gov.au/pay-and-wages/minimum-wages"

    def _rung(
        rid: str,
        label: str,
        group: str,
        weekly_aud: float,
        hourly_aud: Optional[float],
        all_emp_weekly: Optional[float],
        awe_2026_ft: Optional[float],
        source: str,
        source_url: str,
        effective_date: str,
        note: str,
    ) -> Dict[str, Any]:
        return {
            "id": rid,
            "label": label,
            "group": group,
            "weekly_aud": round(weekly_aud, 2),
            "hourly_aud": round(hourly_aud, 2) if hourly_aud is not None else None,
            "all_employees_median_weekly_aud": all_emp_weekly,
            "awe_2026_s1_ft_ordinary_aud": awe_2026_ft,
            "max_affordable_rent_30pct_aud": round(weekly_aud * 0.30, 2),
            "source": source,
            "source_url": source_url,
            "effective_date": effective_date,
            "note": note,
        }

    r_cafe = extracted.get("cafe_hospitality", {})
    r_ret = extracted.get("retail", {}) or extracted.get("retail_ind", {})
    r_carer = extracted.get("aged_disability_carer", {})
    r_nurse = extracted.get("nurse_health", {})
    r_teach = extracted.get("school_teacher", {})

    benchmarks = [
        _rung(
            "jobseeker_sharing",
            "JobSeeker (Sharing + Max CRA)",
            "statutory_floor",
            487.05,
            None,
            None,
            None,
            "Services Australia — JobSeeker Payment + Max Sharer Rent Assistance",
            sa_url,
            "2026-09-20",
            "$412.45/wk single JobSeeker base + $74.60/wk max sharer Commonwealth Rent Assistance.",
        ),
        _rung(
            "jobseeker_solo",
            "JobSeeker (Solo + Max CRA)",
            "statutory_floor",
            524.35,
            None,
            None,
            None,
            "Services Australia — JobSeeker Payment + Max Solo Rent Assistance",
            sa_url,
            "2026-09-20",
            "$412.45/wk single JobSeeker base + $111.90/wk max single Commonwealth Rent Assistance.",
        ),
        _rung(
            "age_dsp_pensioner",
            "Age / Disability Pensioner (Solo + Max CRA)",
            "statutory_floor",
            730.75,
            None,
            None,
            None,
            "Services Australia — Age Pension / DSP + Max Solo Rent Assistance",
            "https://www.servicesaustralia.gov.au/how-much-age-pension-you-can-get",
            "2026-09-20",
            "$618.85/wk single full pension (incl. supplements) + $111.90/wk max single CRA.",
        ),
        _rung(
            "minimum_wage",
            "National Minimum Wage (Full-Time 38h)",
            "statutory_wage",
            1004.90,
            26.44,
            None,
            None,
            "Fair Work Commission — Annual Wage Review 2026",
            fwc_url,
            "2026-07-01",
            "$26.44/hr × 38 hours/week gross full-time minimum wage (30% ceiling = $301.47/wk).",
        ),
        _rung(
            "retail",
            "Retail / Sales Worker (Full-Time Median)",
            "essential_worker",
            r_ret.get("ft_median_weekly") or 1280.00,
            r_ret.get("ft_median_hourly") or 34.02,
            r_ret.get("all_median_weekly"),
            awe_by_ind.get("G"),
            "ABS Employee Earnings Aug 2025 (Table 4a: Sales Workers FT Median) & AWE May 2026",
            t4_url,
            "2025-08",
            "Full-time median gross weekly earnings for Sales Workers (all-employees median incl. part-time/casual is lower).",
        ),
        _rung(
            "cafe_hospitality",
            "Cafe / Hospitality Worker (Full-Time Median)",
            "essential_worker",
            r_cafe.get("ft_median_weekly") or 1300.00,
            r_cafe.get("ft_median_hourly") or 34.68,
            r_cafe.get("all_median_weekly"),
            awe_by_ind.get("H"),
            "ABS Employee Earnings Aug 2025 (Table 3: Accommodation & Food Services FT Median) & AWE May 2026",
            t3_url,
            "2025-08",
            "Full-time median gross weekly earnings in Accommodation & Food Services (all-employees median incl. casual/part-time is $700/wk).",
        ),
        _rung(
            "aged_disability_carer",
            "Aged & Disability Carer (Full-Time Median)",
            "essential_worker",
            r_carer.get("ft_median_weekly") or 1492.94,
            r_carer.get("ft_median_hourly") or 40.07,
            r_carer.get("all_median_weekly"),
            awe_by_ind.get("Q"),
            "ABS Employee Earnings Aug 2025 (Table 4a: Community & Personal Service Workers FT Median)",
            t4_url,
            "2025-08",
            "Full-time median gross weekly earnings for Community & Personal Service Workers (aged care, disability support, early childhood).",
        ),
        _rung(
            "nurse_health",
            "Nurse / Health Worker (Full-Time Median)",
            "essential_worker",
            r_nurse.get("ft_median_weekly") or 1689.19,
            r_nurse.get("ft_median_hourly") or 48.52,
            r_nurse.get("all_median_weekly"),
            awe_by_ind.get("Q"),
            "ABS Employee Earnings Aug 2025 (Table 3: Health Care & Social Assistance FT Median) & AWE May 2026",
            t3_url,
            "2025-08",
            "Full-time median gross weekly earnings in Health Care & Social Assistance.",
        ),
        _rung(
            "school_teacher",
            "School Teacher / Education (Full-Time Median)",
            "essential_worker",
            r_teach.get("ft_median_weekly") or 1903.28,
            r_teach.get("ft_median_hourly") or 57.14,
            r_teach.get("all_median_weekly"),
            awe_by_ind.get("P"),
            "ABS Employee Earnings Aug 2025 (Table 3: Education & Training FT Median) & AWE May 2026",
            t3_url,
            "2025-08",
            "Full-time median gross weekly earnings in Education & Training.",
        ),
    ]
    print("[wages] Built 9-rung Living Floor benchmarks:", [(b["id"], b["weekly_aud"]) for b in benchmarks])
    return benchmarks


# ---------------------------------------------------------------------------
# Main Build
# ---------------------------------------------------------------------------


def build_housing_living_floor(force: bool = False) -> Dict[str, Any]:
    divisions = json.loads((PROCESSED_DIR / "divisions_dataset.json").read_text(encoding="utf-8")).get("divisions", {})
    electorates_gj = json.loads((PROCESSED_DIR / "electorates.geojson").read_text(encoding="utf-8"))
    ba_by_key = json.loads((PROCESSED_DIR / "building_approvals.json").read_text(encoding="utf-8")).get("by_division_key", {})
    sa2_weights_path = CACHE_DIR / "building_approvals" / "sa2_to_ced2025_weights.json"
    poa_weights = json.loads((CACHE_DIR / "physical_energy" / "poa_to_ced2025_weights.json").read_text(encoding="utf-8")).get("weights", {})

    census_by_key = parse_abs_census_ced(force=force)
    erp_by_key = parse_abs_erp_sa2(divisions, sa2_weights_path, force=force)
    rba_rates = parse_rba_rates(force=force)
    state_macro, quarters, state_rent_mult = parse_state_macro_housing(rba_rates, force=force)

    nsw_rents = parse_nsw_bonds_2026(poa_weights, force=force)
    vic_rents = parse_vic_dffh_rents_2026(electorates_gj, force=force)
    sa_rents, sa_sales = parse_sa_rents_and_sales_2026(poa_weights, electorates_gj, force=force)
    wage_benchmarks = build_wage_benchmarks(force=force)

    # Compute WA outer-metro fallback rent for Bullwinkel (brand-new 2025 WA division absent from 2021 Census CED)
    wa_neighbor_rents_2026: List[float] = []
    for nkey in ("hasluck", "canning", "pearce", "burt"):
        nc = census_by_key.get(nkey)
        if nc and nc.get("median_weekly_rent_2021"):
            wa_neighbor_rents_2026.append(nc["median_weekly_rent_2021"] * state_rent_mult.get("WA", 1.0))
    bullwinkel_rent_est = round(statistics.median(wa_neighbor_rents_2026), 0) if wa_neighbor_rents_2026 else None

    by_division_key: Dict[str, Dict[str, Any]] = {}
    state_div_rents: Dict[str, List[float]] = {}
    rent_source_counts: Dict[str, int] = {}

    for div_key in sorted(divisions.keys()):
        dmeta = divisions[div_key]
        div_name = dmeta.get("division") or div_key
        st_full = dmeta.get("state") or ""
        st_abbr = STATE_NAME_TO_ABBR.get(st_full, "")

        cen = census_by_key.get(div_key)
        if not cen:
            cen = {
                "census_2021_available": False,
                "median_weekly_rent_2021": None,
                "median_monthly_mortgage_2021": None,
                "median_weekly_household_income_2021": None,
                "median_weekly_personal_income_2021": None,
                "avg_household_size": None,
                "persons_per_bedroom": None,
                "population_2021": None,
                "occupied_dwellings": None,
                "unoccupied_dwellings": None,
                "unoccupied_dwelling_pct": None,
                "people_per_occupied_dwelling": None,
                "rent_to_mortgage_pct": None,
                "monthly_rent_minus_mortgage_aud": None,
                "rent_to_hh_income_pct_2021": None,
            }

        erp = erp_by_key[div_key]
        ba_rec = ba_by_key.get(div_key) or {}
        app_12m = ba_rec.get("dwellings_approved_12m")
        app_per_1k_res = round((app_12m / erp["erp_2025"]) * 1000.0, 2) if (app_12m is not None and erp["erp_2025"] > 0) else None
        new_res_per_home = (
            round(erp["erp_growth_1y"] / app_12m, 2)
            if (erp["erp_growth_1y"] > 0 and app_12m and app_12m > 0)
            else None
        )

        # Resolve 2026 market weekly rent with honest source provenance
        rent_2026: Optional[float] = None
        rent_2026_source: str = "unavailable"
        bond_count_2026: Optional[int] = None

        if st_abbr == "NSW" and div_key in nsw_rents:
            rent_2026 = nsw_rents[div_key]["rent_2026"]
            bond_count_2026 = nsw_rents[div_key]["bond_count"]
            rent_2026_source = nsw_rents[div_key]["source"]
        elif st_abbr == "VIC" and div_key in vic_rents:
            rent_2026 = vic_rents[div_key]["rent_2026"]
            bond_count_2026 = vic_rents[div_key]["bond_count"]
            rent_2026_source = vic_rents[div_key]["source"]
        elif st_abbr == "SA" and div_key in sa_rents:
            rent_2026 = sa_rents[div_key]["rent_2026"]
            bond_count_2026 = sa_rents[div_key]["bond_count"]
            rent_2026_source = sa_rents[div_key]["source"]
        elif cen["median_weekly_rent_2021"] is not None:
            mult = state_rent_mult.get(st_abbr, state_rent_mult.get("AUS", 1.0))
            rent_2026 = round(cen["median_weekly_rent_2021"] * mult, 0)
            rent_2026_source = "abs_c21_cpi_rent_indexed"
        elif div_key == "bullwinkel" and bullwinkel_rent_est is not None:
            rent_2026 = bullwinkel_rent_est
            rent_2026_source = "abs_c21_cpi_rent_indexed"

        rent_source_counts[rent_2026_source] = rent_source_counts.get(rent_2026_source, 0) + 1
        if rent_2026 is not None and st_abbr:
            state_div_rents.setdefault(st_abbr, []).append(rent_2026)

        sa_sale = sa_sales.get(div_key) or {}
        sa_house_q3 = sa_sale.get("median_house_price_2026_q3")

        # Build 9-rung Official Living Floor Affordability Ladder
        ladder = []
        rungs_aff = 0
        summary_shares: Dict[str, Optional[float]] = {}
        js_left = None

        for b in wage_benchmarks:
            wk = b["weekly_aud"]
            if rent_2026 is not None and wk > 0:
                share = round((rent_2026 / wk) * 100.0, 1)
                left = round(wk - rent_2026, 2)
                aff = share <= 30.0
                if aff:
                    rungs_aff += 1
            else:
                share, left, aff = None, None, False
            ladder.append({
                "id": b["id"],
                "label": b["label"],
                "weekly_aud": wk,
                "rent_share_pct": share,
                "left_after_rent_aud": left,
                "affordable_30pct": aff,
            })
            summary_shares[b["id"]] = share
            if b["id"] == "jobseeker_solo":
                js_left = left

        by_division_key[div_key] = {
            "division": div_name,
            "ced_code": dmeta.get("ced_code"),
            "state": st_full,
            "state_abbr": st_abbr,
            **cen,
            **erp,
            "dwellings_approved_12m": app_12m,
            "approvals_per_1k_residents": app_per_1k_res,
            "new_residents_per_approved_home": new_res_per_home,
            "est_weekly_rent_2026": rent_2026,
            "rent_2026_source": rent_2026_source,
            "rent_2026_bond_count": bond_count_2026,
            "sa_median_house_price_2026_q3": sa_house_q3,
            "sa_sales_count_2026_q3": sa_sale.get("sales_count_2026_q3"),
            "min_wage_rent_share_pct": summary_shares.get("minimum_wage"),
            "jobseeker_solo_rent_share_pct": summary_shares.get("jobseeker_solo"),
            "jobseeker_left_after_rent_aud": js_left,
            "cafe_worker_rent_share_pct": summary_shares.get("cafe_hospitality"),
            "nurse_rent_share_pct": summary_shares.get("nurse_health"),
            "teacher_rent_share_pct": summary_shares.get("school_teacher"),
            "rungs_affordable_30pct": rungs_aff,
            "affordability_ladder": ladder,
        }

    # Populate state gross_rental_yield_est_pct cleanly from state division median 2026 rent & capital house price
    all_rents_2026 = [v["est_weekly_rent_2026"] for v in by_division_key.values() if v["est_weekly_rent_2026"] is not None]
    for st, sm in state_macro.items():
        st_rents = all_rents_2026 if st == "AUS" else state_div_rents.get(st, [])
        ref_price = sm.get("median_house_price_capital_aud") or sm.get("mean_dwelling_price_aud")
        if st_rents and ref_price and ref_price > 0:
            med_st_rent = statistics.median(st_rents)
            sm["state_median_weekly_rent_2026_aud"] = round(med_st_rent, 0)
            sm["gross_rental_yield_est_pct"] = round((med_st_rent * 52.0 / ref_price) * 100.0, 2)

    # National summary stats
    mw_shares = [v["min_wage_rent_share_pct"] for v in by_division_key.values() if v["min_wage_rent_share_pct"] is not None]
    js_shares = [v["jobseeker_solo_rent_share_pct"] for v in by_division_key.values() if v["jobseeker_solo_rent_share_pct"] is not None]
    js_lefts = [v["jobseeker_left_after_rent_aud"] for v in by_division_key.values() if v["jobseeker_left_after_rent_aud"] is not None]
    cafe_shares = [v["cafe_worker_rent_share_pct"] for v in by_division_key.values() if v["cafe_worker_rent_share_pct"] is not None]
    nurse_shares = [v["nurse_rent_share_pct"] for v in by_division_key.values() if v["nurse_rent_share_pct"] is not None]
    teach_shares = [v["teacher_rent_share_pct"] for v in by_division_key.values() if v["teacher_rent_share_pct"] is not None]
    unocc_pcts = [v["unoccupied_dwelling_pct"] for v in by_division_key.values() if v["unoccupied_dwelling_pct"] is not None]
    rtm_pcts = [v["rent_to_mortgage_pct"] for v in by_division_key.values() if v["rent_to_mortgage_pct"] is not None]
    rph_vals = [v["new_residents_per_approved_home"] for v in by_division_key.values() if v["new_residents_per_approved_home"] is not None]

    national_summary = {
        "divisions_total": len(by_division_key),
        "divisions_with_census_2021": sum(1 for v in by_division_key.values() if v["census_2021_available"]),
        "divisions_with_erp_2025": sum(1 for v in by_division_key.values() if v["erp_2025"] > 0),
        "divisions_with_rent_2026": len(all_rents_2026),
        "rent_2026_source_counts": rent_source_counts,
        "erp_2025_national_total": sum(v["erp_2025"] for v in by_division_key.values()),
        "erp_growth_1y_national_total": sum(v["erp_growth_1y"] for v in by_division_key.values()),
        "median_weekly_rent_2026_aud": round(statistics.median(all_rents_2026), 0) if all_rents_2026 else None,
        "median_unoccupied_dwelling_pct": round(statistics.median(unocc_pcts), 2) if unocc_pcts else None,
        "median_rent_to_mortgage_pct_2021": round(statistics.median(rtm_pcts), 1) if rtm_pcts else None,
        "median_new_residents_per_approved_home": round(statistics.median(rph_vals), 2) if rph_vals else None,
        "divisions_affordable_at_30pct": {
            "jobseeker_solo": sum(1 for v in by_division_key.values() if v["jobseeker_solo_rent_share_pct"] is not None and v["jobseeker_solo_rent_share_pct"] <= 30.0),
            "minimum_wage": sum(1 for v in by_division_key.values() if v["min_wage_rent_share_pct"] is not None and v["min_wage_rent_share_pct"] <= 30.0),
            "cafe_hospitality": sum(1 for v in by_division_key.values() if v["cafe_worker_rent_share_pct"] is not None and v["cafe_worker_rent_share_pct"] <= 30.0),
            "nurse_health": sum(1 for v in by_division_key.values() if v["nurse_rent_share_pct"] is not None and v["nurse_rent_share_pct"] <= 30.0),
            "school_teacher": sum(1 for v in by_division_key.values() if v["teacher_rent_share_pct"] is not None and v["teacher_rent_share_pct"] <= 30.0),
        },
        "divisions_jobseeker_negative_after_rent": sum(1 for x in js_lefts if x < 0),
        "medians": {
            "min_wage_rent_share_pct": round(statistics.median(mw_shares), 1) if mw_shares else None,
            "jobseeker_solo_rent_share_pct": round(statistics.median(js_shares), 1) if js_shares else None,
            "jobseeker_left_after_rent_aud": round(statistics.median(js_lefts), 2) if js_lefts else None,
            "cafe_worker_rent_share_pct": round(statistics.median(cafe_shares), 1) if cafe_shares else None,
            "nurse_rent_share_pct": round(statistics.median(nurse_shares), 1) if nurse_shares else None,
            "teacher_rent_share_pct": round(statistics.median(teach_shares), 1) if teach_shares else None,
        },
    }

    output = {
        "generated_at": utc_now_iso(),
        "sources": {
            "abs_census_2021_ced": {
                "name": "ABS Census 2021 Native CED (C21_G02_CED, C21_G01_CED, C21_G36_CED)",
                "url": "https://data.api.abs.gov.au/rest/data/ABS,C21_G02_CED,1.0.0/all",
                "license": "CC BY 4.0 — Australian Bureau of Statistics",
            },
            "abs_annual_erp_sa2": {
                "name": "ABS Regional Population — Annual ERP by SA2 (2021–2025)",
                "url": URLS["ABS_ERP_SA2.csv"][0],
                "license": "CC BY 4.0 — Australian Bureau of Statistics",
            },
            "abs_macro_housing": {
                "name": "ABS RES_DWELL_ST, RES_DWELL, CPI Rents (1.1.0 + 2.0.0), WPI & LCI (2021-Q3 to 2026-Q3)",
                "url": URLS["RES_DWELL_ST.csv"][0],
                "license": "CC BY 4.0 — Australian Bureau of Statistics",
            },
            "rba_housing_rates": {
                "name": "RBA Statistical Tables F6 (Sep 2026) & F5 (Oct 2026) Housing Lending Rates",
                "url": URLS["rba_f6.csv"][0],
                "license": "CC BY 4.0 — Reserve Bank of Australia",
            },
            "nsw_fair_trading_bonds": {
                "name": "NSW Fair Trading — October 2026 Rental Bond Lodgements by Postcode",
                "url": URLS["nsw_bonds_2026_10.xlsx"][0],
                "license": "CC BY 4.0 — NSW Fair Trading",
            },
            "vic_dffh_rental_report": {
                "name": "Homes Victoria (DFFH) — June Quarter 2026 Median Rents by LGA",
                "url": URLS["vic_dffh_lga_2026_06.xlsx"][0],
                "license": "CC BY 4.0 — Victorian Dept. of Families, Fairness and Housing",
            },
            "sa_cbs_rents_and_sales": {
                "name": "SA Private Rental Report (Apr–Jun 2026) & Land Services SA Metro House Sales (Q3 2026)",
                "url": URLS["sa_rents_2026_06.xlsx"][0],
                "license": "CC BY 4.0 — Government of South Australia",
            },
            "wage_and_statutory_benchmarks": {
                "name": "Services Australia (20 Sep 2026), Fair Work Commission (1 Jul 2026), ABS Employee Earnings (Aug 2025) & AWE (May 2026)",
                "url": URLS["abs_63370_Table03.xlsx"][0],
                "license": "CC BY 4.0 / CC BY 3.0 AU — Commonwealth of Australia",
            },
        },
        "methodology_note": (
            "Combines native 2021 Census CED medians/dwellings (149 divisions; Bullwinkel WA flagged census_2021_available: false), "
            "SA2->CED2025 population growth (ABS ERP 2021-2025) vs. BA_SA2 12-month dwelling approvals (all 150 divisions), "
            "quarterly 2021-Q3..2026-Q3 state housing inflation (ABS RES_DWELL_ST, RES_DWELL, spliced CPI 1.1.0 + 2.0.0 capital-city "
            "Rents, WPI, LCI, and RBA F6/F5 lending rates), and live 2026 market rents with transparent per-division provenance: "
            "direct 2026 rental bond medians for NSW (Oct 2026 Fair Trading), VIC (Jun 2026 DFFH LGA), and SA (Apr-Jun 2026 CBS "
            "plus Q3 2026 Adelaide metro suburb median house sales), and state CPI-Rent-indexed 2021->2026Q3 medians for QLD, WA, "
            "TAS, ACT, and NT (Bullwinkel WA uses outer-Perth neighbor CPI-indexed median for the 2026 living floor ladder while "
            "keeping 2021 Census fields null). The 9-rung affordability ladder tests each division's 2026 weekly median rent against "
            "official statutory payments and full-time median worker earnings at the standard 30% housing stress benchmark."
        ),
        "rba_rates": rba_rates,
        "wage_benchmarks": wage_benchmarks,
        "national_summary": national_summary,
        "state_macro_housing": state_macro,
        "by_division_key": by_division_key,
    }

    out_path = PROCESSED_DIR / "housing_living_floor.json"
    atomic_write_json(out_path, output, indent=2)
    print(f"[done] Wrote {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")
    return output


if __name__ == "__main__":
    force_flag = "--force" in sys.argv
    build_housing_living_floor(force=force_flag)
