#!/usr/bin/env python3
"""Ingest 5 Tier-1 keyless national physical & institutional open datasets:

  1. AIHW MyHospitals REST API (CC BY 4.0) — Public hospitals & 2024-25 ED/elective metrics
  2. EPBC Act Referrals Spatial MapServer (CC BY 4.0) — 2023+ federal environmental referrals
  3. National Pollutant Inventory (NPI) Facilities CSV (CC BY 4.0) — Industrial sites & ABNs
  4. ATO Corporate Tax Transparency 2024-25 XLSX (CC BY 3.0 AU) — Entity tax + AusTender ABN joins
  5. OAIC Agency FOI Data 2024-25 XLSX (CC BY 3.0 AU) — Federal agency FOI grant/refusal/charges

Pure Python 3 standard library (zero third-party pip dependencies).

Output:
  data/processed/health_env_integrity.json
Cache:
  data/cache/health_env/
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    CACHE_DIR,
    PROCESSED_DIR,
    atomic_write_json,
    fetch_cached_bytes,
    get_cache_path,
    utc_now_iso,
)

# Verified live keyless URLs (CC BY 4.0 / CC BY 3.0 AU)
AIHW_BASE = "https://myhospitalsapi.aihw.gov.au/api/v1"
EPBC_QUERY_URL = "https://gis.environment.gov.au/gispubmap/rest/services/ogc_services/EPBC_Referrals/MapServer/0/query"
NPI_FACILITIES_URL = (
    "https://data.gov.au/data/dataset/043f58e0-a188-4458-b61c-04e5b540aea4/"
    "resource/f83cdee9-ebcb-4f24-941b-34bb2f0996cf/download/facilities.csv"
)
ATO_TAX_2024_25_URL = (
    "https://data.gov.au/data/dataset/c2524c87-cea4-4636-acac-599a82048a26/"
    "resource/15bf4eaa-7a14-48e9-8a3f-092df32a644e/download/2024-25-corporate-report-of-entity-tax-information.xlsx"
)
OAIC_FOI_2024_25_URL = (
    "https://data.gov.au/data/dataset/b0771c28-09cc-4c4e-9e61-9a96f6e3d040/"
    "resource/f372d955-c5a4-4c60-b2ab-f252092f8978/download/agency-foi-data-202425.xlsx"
)

XLSX_NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
CELL_REF_RE = re.compile(r"^([A-Z]+)(\d+)$")


# ---------------------------------------------------------------------------
# Pure-stdlib XLSX XML reader (accurate sparse-cell column indexing)
# ---------------------------------------------------------------------------


def col_letters_to_idx(letters: str) -> int:
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def read_xlsx_sheets(xlsx_bytes: bytes, target_sheets: Optional[List[str]] = None) -> Dict[str, List[List[str]]]:
    """Parse named sheets from an XLSX archive into 2D string grids preserving empty cells."""
    out: Dict[str, List[List[str]]] = {}
    with zipfile.ZipFile(io.BytesIO(xlsx_bytes)) as zf:
        wb = ET.fromstring(zf.read("xl/workbook.xml"))
        rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rid_map = {el.attrib["Id"]: el.attrib["Target"] for el in rels}

        shared_strings: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            sst = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sst.findall(".//m:si", XLSX_NS):
                shared_strings.append("".join(t.text or "" for t in si.findall(".//m:t", XLSX_NS)))

        for sh in wb.findall(".//m:sheet", XLSX_NS):
            sname = sh.attrib["name"]
            if target_sheets is not None and sname not in target_sheets:
                continue
            rid = sh.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
            tgt = rid_map[rid].lstrip("/")
            if not tgt.startswith("xl/"):
                tgt = "xl/" + tgt
            root = ET.fromstring(zf.read(tgt))
            rows_out: List[List[str]] = []
            for row_el in root.findall(".//m:sheetData/m:row", XLSX_NS):
                row_vals: Dict[int, str] = {}
                max_col = -1
                seq_col = 0
                for c_el in row_el.findall("m:c", XLSX_NS):
                    ref = c_el.attrib.get("r", "")
                    m = CELL_REF_RE.match(ref)
                    cidx = col_letters_to_idx(m.group(1)) if m else seq_col
                    seq_col = cidx + 1
                    ctype = c_el.attrib.get("t")
                    v_el = c_el.find("m:v", XLSX_NS)
                    val = ""
                    if v_el is not None and v_el.text is not None:
                        if ctype == "s":
                            sidx = int(v_el.text)
                            val = shared_strings[sidx] if 0 <= sidx < len(shared_strings) else ""
                        else:
                            val = v_el.text
                    else:
                        is_el = c_el.find("m:is", XLSX_NS)
                        if is_el is not None:
                            val = "".join(t.text or "" for t in is_el.findall(".//m:t", XLSX_NS))
                    row_vals[cidx] = val
                    if cidx > max_col:
                        max_col = cidx
                if max_col >= 0:
                    rows_out.append([row_vals.get(i, "") for i in range(max_col + 1)])
            out[sname] = rows_out
    return out


# ---------------------------------------------------------------------------
# Pure-stdlib spatial helpers (point-in-polygon + polygon intersection)
# ---------------------------------------------------------------------------


def ring_bbox(ring: List[List[float]]) -> Tuple[float, float, float, float]:
    xs = [pt[0] for pt in ring]
    ys = [pt[1] for pt in ring]
    return (min(xs), min(ys), max(xs), max(ys))


def bbox_intersects(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> bool:
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


def point_in_ring(x: float, y: float, ring: List[List[float]]) -> bool:
    inside = False
    n = len(ring)
    if n < 3:
        return False
    x1, y1 = ring[0][0], ring[0][1]
    for i in range(1, n + 1):
        x2, y2 = ring[i % n][0], ring[i % n][1]
        if (y1 > y) != (y2 > y):
            x_int = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < x_int:
                inside = not inside
        x1, y1 = x2, y2
    return inside


def extract_polygons(geom: Optional[Dict[str, Any]]) -> List[Tuple[Tuple[float, float, float, float], List[List[float]], List[List[List[float]]]]]:
    if not geom:
        return []
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    raw_polys = [coords] if gtype == "Polygon" else (coords if gtype == "MultiPolygon" else [])
    polys = []
    for poly in raw_polys:
        if not poly or not poly[0]:
            continue
        outer = poly[0]
        holes = poly[1:] if len(poly) > 1 else []
        polys.append((ring_bbox(outer), outer, holes))
    return polys


def point_in_polys(
    x: float,
    y: float,
    polys: List[Tuple[Tuple[float, float, float, float], List[List[float]], List[List[List[float]]]]],
) -> bool:
    for bb, outer, holes in polys:
        if x < bb[0] or x > bb[2] or y < bb[1] or y > bb[3]:
            continue
        if point_in_ring(x, y, outer):
            if any(point_in_ring(x, y, h) for h in holes):
                continue
            return True
    return False


class DivisionSpatialIndex:
    """Fast pure-Python spatial lookup against the 150 ABS ASGS 2025 CED polygons."""

    def __init__(self, electorates_geojson: Dict[str, Any]) -> None:
        self.ceds: List[Dict[str, Any]] = []
        for feat in electorates_geojson.get("features", []):
            props = feat.get("properties") or {}
            key = props["key"]
            polys = extract_polygons(feat.get("geometry"))
            if not polys:
                continue
            bb = (
                min(p[0][0] for p in polys),
                min(p[0][1] for p in polys),
                max(p[0][2] for p in polys),
                max(p[0][3] for p in polys),
            )
            self.ceds.append({"key": key, "bbox": bb, "polys": polys})

    def lookup_point(self, lng: float, lat: float, nearest_deg: float = 0.08) -> Optional[str]:
        for c in self.ceds:
            bb = c["bbox"]
            if lng < bb[0] or lng > bb[2] or lat < bb[1] or lat > bb[3]:
                continue
            if point_in_polys(lng, lat, c["polys"]):
                return c["key"]
        # Tiny coastal fallback for harbourfront hospitals/facilities slightly outside simplified coastline
        if nearest_deg > 0:
            best_key = None
            best_d2 = nearest_deg * nearest_deg
            for c in self.ceds:
                bb = c["bbox"]
                if lng < bb[0] - nearest_deg or lng > bb[2] + nearest_deg or lat < bb[1] - nearest_deg or lat > bb[3] + nearest_deg:
                    continue
                for _, outer, _ in c["polys"]:
                    step = max(1, len(outer) // 45)
                    for vx, vy in outer[::step]:
                        d2 = (vx - lng) ** 2 + (vy - lat) ** 2
                        if d2 < best_d2:
                            best_d2 = d2
                            best_key = c["key"]
            return best_key
        return None

    def lookup_geometry_divisions(self, geom: Optional[Dict[str, Any]]) -> List[str]:
        """Return all division keys intersecting a GeoJSON Point/Line/Polygon/MultiPolygon."""
        if not geom:
            return []
        gtype = geom.get("type")
        if gtype == "Point":
            c = geom.get("coordinates") or []
            if len(c) >= 2:
                k = self.lookup_point(float(c[0]), float(c[1]))
                return [k] if k else []
            return []

        polys = extract_polygons(geom)
        if not polys:
            return []

        g_bb = (
            min(p[0][0] for p in polys),
            min(p[0][1] for p in polys),
            max(p[0][2] for p in polys),
            max(p[0][3] for p in polys),
        )
        cands = [c for c in self.ceds if bbox_intersects(g_bb, c["bbox"])]
        if not cands:
            return []

        matched: set = set()
        # Sample ring centroids + vertices across the referral geometry
        sample_pts: List[Tuple[float, float]] = []
        for bb, outer, _ in polys:
            cx = sum(p[0] for p in outer) / len(outer)
            cy = sum(p[1] for p in outer) / len(outer)
            sample_pts.append((cx, cy))
            sample_pts.append(((bb[0] + bb[2]) * 0.5, (bb[1] + bb[3]) * 0.5))
            step = max(1, len(outer) // 16)
            for vx, vy in outer[::step]:
                sample_pts.append((vx, vy))

        # Also add a coarse interior grid for large linear/regional energy projects
        if len(cands) > 1:
            dx = (g_bb[2] - g_bb[0]) / 6.0
            dy = (g_bb[3] - g_bb[1]) / 6.0
            if dx > 0 and dy > 0:
                for ix in range(6):
                    px = g_bb[0] + (ix + 0.5) * dx
                    for iy in range(6):
                        py = g_bb[1] + (iy + 0.5) * dy
                        if point_in_polys(px, py, polys):
                            sample_pts.append((px, py))

        for px, py in sample_pts:
            for c in cands:
                if c["key"] in matched:
                    continue
                bb = c["bbox"]
                if px < bb[0] or px > bb[2] or py < bb[1] or py > bb[3]:
                    continue
                if point_in_polys(px, py, c["polys"]):
                    matched.add(c["key"])
                    break

        if not matched and sample_pts:
            # Fallback to nearest division for offshore wind/marine referrals near coast
            k = self.lookup_point(sample_pts[0][0], sample_pts[0][1], nearest_deg=0.35)
            if k:
                matched.add(k)

        return sorted(matched)


def fetch_json_gz(url: str, cache_name: str, force: bool = False, timeout: int = 45) -> Any:
    cpath = get_cache_path("health_env", cache_name)
    raw = fetch_cached_bytes(
        url,
        cpath,
        force=force,
        timeout=timeout,
        retries=3,
        headers={"Accept": "application/json"},
    )
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8", errors="replace"))


def safe_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    s = str(val).strip().replace(",", "").replace("$", "").replace("%", "")
    if not s or s in ("-", "n/a", "N/A", "na", "NA"):
        return None
    try:
        f = float(s)
        return f if math.isfinite(f) else None
    except ValueError:
        return None


def norm_abn(raw: Any) -> str:
    return re.sub(r"\D+", "", str(raw or ""))


# ---------------------------------------------------------------------------
# 1. AIHW MyHospitals REST API (CC BY 4.0)
# ---------------------------------------------------------------------------


def ingest_aihw_hospitals(spatial: DivisionSpatialIndex, force: bool = False) -> Dict[str, Any]:
    print("1/5 Fetching AIHW MyHospitals reporting units & 2024-25 ED/elective measures...")
    units_res = fetch_json_gz(f"{AIHW_BASE}/reporting-units", "aihw_reporting_units.json", force=force)
    units = units_res.get("result", [])
    rm_res = fetch_json_gz(f"{AIHW_BASE}/reported-measures", "aihw_reported_measures.json", force=force)
    rms = rm_res.get("result", [])
    ds_res = fetch_json_gz(f"{AIHW_BASE}/datasets", "aihw_datasets.json", force=force)
    datasets = ds_res.get("result", [])

    # Select authoritative AIHW reported_measure_codes (verified from /api/v1/reported-measures)
    #   MYH-RM0015: MYH0005 All patients departing ED within 4 hours (%)
    #   MYH-RM0300: MYH0036 All patients median ED departure time (minutes)
    #   MYH-RM0037: MYH0010 Urgent (Triage Cat 3) ED patients seen within recommended 30 min (%)
    #   MYH-RM0041: MYH0009 Semi-urgent (Cat 2) elective surgery median wait (days)
    #   MYH-RM0047: MYH0008 Urgent (Cat 1) elective surgery within clinically recommended 30 days (%)
    valid_rms = {rm.get("reported_measure_code") for rm in rms if rm.get("reported_measure_code")}
    desired_rms = {
        "ed_4hr_pct": "MYH-RM0015",
        "ed_median_minutes": "MYH-RM0300",
        "ed_seen_on_time_pct": "MYH-RM0037",
        "elective_median_wait_days": "MYH-RM0041",
        "elective_on_time_pct": "MYH-RM0047",
    }
    rm_codes: Dict[str, str] = {k: v for k, v in desired_rms.items() if v in valid_rms}

    print(f"  AIHW selected reported measures: {rm_codes}")

    # Build dataset_id -> reporting_end_date lookup
    ds_meta: Dict[int, Dict[str, Any]] = {}
    for d in datasets:
        did = d.get("data_set_id")
        if did is not None:
            ds_meta[int(did)] = {
                "start": str(d.get("reporting_start_date") or ""),
                "end": str(d.get("reporting_end_date") or ""),
                "name": str(d.get("data_set_name") or ""),
            }

    # Fetch hospital data-items for each selected reported measure, keeping latest period per hospital
    # metrics_by_hosp[hosp_code][metric_key] = (end_date, value, period_label)
    metrics_by_hosp: Dict[str, Dict[str, Tuple[str, float, str]]] = defaultdict(dict)
    for metric_key, rm_code in rm_codes.items():
        di_res = fetch_json_gz(
            f"{AIHW_BASE}/reported-measures/{rm_code}/data-items",
            f"aihw_di_{metric_key}_{rm_code}.json",
            force=force,
            timeout=60,
        )
        items = di_res.get("result", [])
        for it in items:
            rus = it.get("reporting_unit_summary") or {}
            if (rus.get("reporting_unit_type") or {}).get("reporting_unit_type_code") != "H":
                continue
            hcode = rus.get("reporting_unit_code")
            val = safe_float(it.get("value"))
            if not hcode or val is None:
                continue
            if it.get("suppressions"):
                continue
            did = it.get("data_set_id")
            meta = ds_meta.get(int(did), {}) if did is not None else {}
            end_date = meta.get("end", "")
            start_date = meta.get("start", "")
            period = f"{start_date[:4]}-{end_date[2:4]}" if (len(start_date) >= 4 and len(end_date) >= 4) else end_date
            prev = metrics_by_hosp[hcode].get(metric_key)
            if prev is None or end_date > prev[0]:
                metrics_by_hosp[hcode][metric_key] = (end_date, val, period)

    # Map open public hospitals to the 150 divisions
    by_div: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    mapped_count = 0
    unmapped_count = 0
    with_ed = 0
    with_es = 0

    for u in units:
        if (u.get("reporting_unit_type") or {}).get("reporting_unit_type_code") != "H":
            continue
        if u.get("closed") or u.get("private"):
            continue
        lat = safe_float(u.get("latitude"))
        lng = safe_float(u.get("longitude"))
        if lat is None or lng is None:
            unmapped_count += 1
            continue
        div_key = spatial.lookup_point(lng, lat)
        if not div_key:
            unmapped_count += 1
            continue

        hcode = u.get("reporting_unit_code", "")
        hname = u.get("reporting_unit_name", "")
        lhn = ""
        phn = ""
        state = ""
        for m in u.get("mapped_reporting_units") or []:
            mru = m.get("mapped_reporting_unit") or {}
            tcode = (mru.get("reporting_unit_type") or {}).get("reporting_unit_type_code")
            if tcode == "LHN":
                lhn = mru.get("reporting_unit_name", "")
            elif tcode == "PHN":
                phn = mru.get("reporting_unit_name", "")
            elif tcode == "S":
                state = mru.get("reporting_unit_code", "")

        mdata = metrics_by_hosp.get(hcode, {})
        ed4 = mdata.get("ed_4hr_pct")
        ed_med = mdata.get("ed_median_minutes")
        ed_ontime = mdata.get("ed_seen_on_time_pct")
        es_med = mdata.get("elective_median_wait_days")
        es_ontime = mdata.get("elective_on_time_pct")
        periods = [x[2] for x in (ed4, ed_med, ed_ontime, es_med, es_ontime) if x and x[2]]
        period = max(periods) if periods else None

        if ed4 or ed_ontime or ed_med:
            with_ed += 1
        if es_med or es_ontime:
            with_es += 1

        mapped_count += 1
        by_div[div_key].append(
            {
                "code": hcode,
                "name": hname,
                "lhn": lhn,
                "phn": phn,
                "state": state,
                "lat": round(lat, 5),
                "lng": round(lng, 5),
                "ed_4hr_pct": round(ed4[1], 1) if ed4 else None,
                "ed_median_minutes": round(ed_med[1], 0) if ed_med else None,
                "ed_seen_on_time_pct": round(ed_ontime[1], 1) if ed_ontime else None,
                "elective_median_wait_days": round(es_med[1], 1) if es_med else None,
                "elective_on_time_pct": round(es_ontime[1], 1) if es_ontime else None,
                "reporting_period": period,
                "myhospitals_url": f"https://www.aihw.gov.au/reports-data/myhospitals/hospital/{hcode}",
            }
        )

    # Sort hospitals within each division: those with ED/ES data first, then alphabetically
    for div_key, items in by_div.items():
        items.sort(
            key=lambda h: (
                0 if (h["ed_4hr_pct"] is not None or h["elective_median_wait_days"] is not None) else 1,
                h["name"],
            )
        )

    print(f"  -> Mapped {mapped_count} open public hospitals ({with_ed} with ED metrics, {with_es} with elective surgery metrics; {unmapped_count} unmapped)")
    return {
        "by_div": by_div,
        "mapped_count": mapped_count,
        "with_ed": with_ed,
        "with_es": with_es,
        "rm_codes": rm_codes,
    }


# ---------------------------------------------------------------------------
# 2. EPBC Act Spatial Referrals (CC BY 4.0)
# ---------------------------------------------------------------------------


def classify_epbc_category(raw_cat: str, name: str) -> str:
    c = (raw_cat or "").lower()
    n = (name or "").lower()
    if "renewable" in c or any(w in n for w in ("wind farm", "solar farm", "battery", "bess", "transmission line", "pumped hydro", "renewable", "offshore wind", "interconnector", "substation", "hydrogen")):
        return "Renewable Energy / Grid"
    if "residential" in c or "commercial development" in c or any(w in n for w in ("residential", "housing", "subdivision", "precinct", "masterplan", "urban development", "mixed use")):
        return "Housing / Urban Development"
    if "mining" in c or "non-renewable" in c or "exploration" in c or any(w in n for w in ("coal mine", "gas project", "lng", "petroleum", "quarry", "gold mine", "iron ore", "mine expansion", "oil and gas")):
        return "Mining / Fossil Fuels"
    if "transport" in c or "water management" in c or "telecommunications" in c or "waste" in c or any(w in n for w in ("highway", "motorway", "rail", "bypass", "airport", "port ", "dam ", "pipeline", "bridge", "road upgrade")):
        return "Transport / Infrastructure"
    return "Other"


def ingest_epbc_referrals(spatial: DivisionSpatialIndex, force: bool = False) -> Dict[str, Any]:
    print("2/5 Fetching EPBC Act spatial referrals (YEAR >= 2023)...")
    params = urlencode(
        {
            "where": "YEAR >= 2023",
            "outFields": "REFERENCE_NUMBER,NAME,YEAR,CATEGORY,STATUS_DESCRIPTION,REFERRAL_DECISION,STAGE_NAME,PRIMARY_JURISDICTION",
            "returnGeometry": "true",
            "maxAllowableOffset": "0.01",
            "geometryPrecision": "4",
            "outSR": "4326",
            "orderByFields": "YEAR DESC, OBJECTID DESC",
            "f": "geojson",
        }
    )
    geo = fetch_json_gz(f"{EPBC_QUERY_URL}?{params}", "epbc_referrals_2023plus.geojson", force=force, timeout=60)
    feats = geo.get("features") or []

    by_div: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    nat_cats: Counter = Counter()
    mapped_unique = 0
    years: List[int] = []

    for feat in feats:
        props = feat.get("properties") or {}
        ref_no = str(props.get("REFERENCE_NUMBER") or "").strip()
        name = str(props.get("NAME") or "").strip()
        yr_raw = safe_float(props.get("YEAR"))
        yr = int(yr_raw) if yr_raw else None
        if yr:
            years.append(yr)
        raw_cat = str(props.get("CATEGORY") or "").strip()
        cls = classify_epbc_category(raw_cat, name)
        status = str(props.get("STATUS_DESCRIPTION") or "").strip()
        decision = str(props.get("REFERRAL_DECISION") or "").strip()
        stage = str(props.get("STAGE_NAME") or "").strip()

        div_keys = spatial.lookup_geometry_divisions(feat.get("geometry"))
        if not div_keys:
            continue
        mapped_unique += 1
        nat_cats[cls] += 1
        rec = {
            "reference_number": ref_no,
            "name": name,
            "year": yr,
            "category": cls,
            "raw_category": raw_cat,
            "status": status,
            "decision": decision,
            "stage": stage,
            "portal_url": "https://epbcpublicportal.environment.gov.au/all-referrals/",
        }
        for dk in div_keys:
            by_div[dk].append(rec)

    window = f"{min(years)}–{max(years)}" if years else "2023–present"
    print(f"  -> Intersected {mapped_unique}/{len(feats)} EPBC referrals ({window}) across {len(by_div)} divisions; categories={dict(nat_cats)}")
    return {
        "by_div": by_div,
        "total_fetched": len(feats),
        "mapped_unique": mapped_unique,
        "window": window,
        "by_category": dict(nat_cats),
    }


# ---------------------------------------------------------------------------
# 3. National Pollutant Inventory (NPI) Facilities CSV (CC BY 4.0)
# ---------------------------------------------------------------------------


def ingest_npi_facilities(spatial: DivisionSpatialIndex, force: bool = False) -> Dict[str, Any]:
    print("3/5 Fetching National Pollutant Inventory (NPI) facilities.csv...")
    cpath = get_cache_path("health_env", "npi_facilities.csv")
    raw = fetch_cached_bytes(NPI_FACILITIES_URL, cpath, force=force, timeout=60, retries=3)
    text = raw.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))

    # Deduplicate by facility_id (keep latest report / single unique entry per physical facility)
    by_div_facs: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_div_inds: Dict[str, Counter] = defaultdict(Counter)
    seen_ids: set = set()
    mapped = 0
    unmapped = 0

    for row in reader:
        fid = (row.get("facility_id") or "").strip()
        if fid and fid in seen_ids:
            continue
        if fid:
            seen_ids.add(fid)

        lat = safe_float(row.get("latitude"))
        lng = safe_float(row.get("longitude"))
        if lat is None or lng is None:
            unmapped += 1
            continue
        div_key = spatial.lookup_point(lng, lat)
        if not div_key:
            unmapped += 1
            continue

        mapped += 1
        ind = (row.get("primary_anzsic_class_name") or "Unspecified industry").strip()
        by_div_inds[div_key][ind] += 1
        by_div_facs[div_key].append(
            {
                "facility_id": fid,
                "facility_name": (row.get("facility_name") or "").strip(),
                "business_name": (row.get("registered_business_name") or "").strip(),
                "abn": norm_abn(row.get("abn")),
                "suburb": (row.get("suburb") or "").strip(),
                "postcode": (row.get("postcode") or "").strip(),
                "industry": ind,
                "lat": round(lat, 5),
                "lng": round(lng, 5),
            }
        )

    print(f"  -> Mapped {mapped} unique NPI facilities across {len(by_div_facs)} divisions ({unmapped} unmapped)")
    return {
        "by_div_facs": by_div_facs,
        "by_div_inds": by_div_inds,
        "mapped_count": mapped,
    }


# ---------------------------------------------------------------------------
# 4. ATO Corporate Tax Transparency 2024-25 XLSX + AusTender ABN Cross-Match
# ---------------------------------------------------------------------------


def collect_austender_suppliers() -> Tuple[Dict[str, Dict[str, Any]], set]:
    """Gather all AusTender supplier ABNs from money_and_da.json + cached AusTender pages if present."""
    suppliers: Dict[str, Dict[str, Any]] = {}
    overlap_abns: set = set()

    money_path = PROCESSED_DIR / "money_and_da.json"
    if money_path.exists():
        m = json.loads(money_path.read_text(encoding="utf-8"))
        at = m.get("austender") or {}
        for ov in at.get("donor_supplier_overlaps") or []:
            abn = norm_abn(ov.get("supplier_abn"))
            if len(abn) == 11:
                overlap_abns.add(abn)
                suppliers[abn] = {
                    "austender_supplier_name": ov.get("entity_name") or "",
                    "contract_count": int(ov.get("austender_contract_count") or 0),
                    "total_value_aud": float(ov.get("austender_total_value_aud") or 0.0),
                    "agencies": list(ov.get("austender_agencies") or []),
                    "aec_donor_overlap": True,
                    "aec_total_disclosed_aud": float(ov.get("aec_total_disclosed_aud") or 0.0),
                    "aec_parties": list(ov.get("aec_parties") or []),
                }
        for cn in at.get("top_contracts") or []:
            abn = norm_abn(cn.get("supplier_abn"))
            if len(abn) != 11:
                continue
            if abn not in suppliers:
                suppliers[abn] = {
                    "austender_supplier_name": cn.get("supplier_name") or "",
                    "contract_count": 0,
                    "total_value_aud": 0.0,
                    "agencies": [],
                    "aec_donor_overlap": abn in overlap_abns,
                    "aec_total_disclosed_aud": 0.0,
                    "aec_parties": [],
                }
            if not suppliers[abn]["aec_donor_overlap"]:
                suppliers[abn]["contract_count"] += 1
                suppliers[abn]["total_value_aud"] += float(cn.get("value_aud") or 0.0)
                ag = cn.get("agency")
                if ag and ag not in suppliers[abn]["agencies"]:
                    suppliers[abn]["agencies"].append(ag)

    # Also scan cached AusTender OCDS release pages (read-only) to cover all 2,510 contracts cleanly
    austender_cache = CACHE_DIR / "money" / "austender"
    if austender_cache.exists():
        cached_agg: Dict[str, Dict[str, Any]] = {}
        for p in sorted(austender_cache.glob("*.json")):
            try:
                doc = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            releases = doc.get("releases") if isinstance(doc, dict) else (doc if isinstance(doc, list) else [])
            if not isinstance(releases, list):
                continue
            for rel in releases:
                if not isinstance(rel, dict):
                    continue
                buyer = (rel.get("buyer") or {}).get("name") or ""
                parties = rel.get("parties") or []
                sup_abn = ""
                sup_name = ""
                for pt in parties:
                    roles = pt.get("roles") or []
                    if "supplier" in roles:
                        sup_name = pt.get("name") or ""
                        ident = pt.get("identifier") or {}
                        abn_cand = norm_abn(ident.get("id"))
                        if len(abn_cand) == 11:
                            sup_abn = abn_cand
                            break
                        for add_id in pt.get("additionalIdentifiers") or []:
                            abn_cand = norm_abn(add_id.get("id"))
                            if len(abn_cand) == 11:
                                sup_abn = abn_cand
                                break
                if not sup_abn:
                    continue
                val = 0.0
                for c in rel.get("contracts") or []:
                    val += safe_float((c.get("value") or {}).get("amount")) or 0.0
                if val == 0.0:
                    for a in rel.get("awards") or []:
                        val += safe_float((a.get("value") or {}).get("amount")) or 0.0
                rec = cached_agg.setdefault(
                    sup_abn,
                    {
                        "austender_supplier_name": sup_name,
                        "contract_count": 0,
                        "total_value_aud": 0.0,
                        "agencies": set(),
                    },
                )
                rec["contract_count"] += 1
                rec["total_value_aud"] += val
                if buyer:
                    rec["agencies"].add(buyer)

        for abn, rec in cached_agg.items():
            existing = suppliers.get(abn)
            if existing and existing.get("aec_donor_overlap"):
                # Keep authoritative overlap totals/AEC links
                continue
            suppliers[abn] = {
                "austender_supplier_name": rec["austender_supplier_name"],
                "contract_count": rec["contract_count"],
                "total_value_aud": round(rec["total_value_aud"], 2),
                "agencies": sorted(rec["agencies"])[:8],
                "aec_donor_overlap": abn in overlap_abns,
                "aec_total_disclosed_aud": existing["aec_total_disclosed_aud"] if existing else 0.0,
                "aec_parties": existing["aec_parties"] if existing else [],
            }

    return suppliers, overlap_abns


def ingest_ato_tax_transparency(force: bool = False) -> Dict[str, Any]:
    print("4/5 Fetching ATO Corporate Tax Transparency 2024-25 XLSX & matching AusTender ABNs...")
    cpath = get_cache_path("health_env", "ato_corporate_tax_2024_25.xlsx")
    raw = fetch_cached_bytes(ATO_TAX_2024_25_URL, cpath, force=force, timeout=60, retries=3)
    sheets = read_xlsx_sheets(raw, target_sheets=["Income tax details", "PRRT details"])

    inc_rows = sheets.get("Income tax details") or []
    prrt_rows = sheets.get("PRRT details") or []
    if not inc_rows:
        raise RuntimeError("Missing 'Income tax details' sheet in ATO Corporate Tax Transparency XLSX")

    # Parse PRRT payable by ABN
    prrt_by_abn: Dict[str, float] = {}
    for r in prrt_rows[1:]:
        if len(r) < 3:
            continue
        abn = norm_abn(r[1])
        val = safe_float(r[2]) or 0.0
        if len(abn) == 11 and val > 0:
            prrt_by_abn[abn] = prrt_by_abn.get(abn, 0.0) + val

    # Parse corporate income tax rows (filter to 2024-25 primary rows, also note late lodgements)
    entities: List[Dict[str, Any]] = []
    by_abn: Dict[str, Dict[str, Any]] = {}
    for r in inc_rows[1:]:
        if len(r) < 5:
            continue
        name = (r[0] or "").strip()
        abn = norm_abn(r[1])
        if not name or len(abn) != 11:
            continue
        tot_inc = safe_float(r[2]) or 0.0
        taxable_inc = safe_float(r[3]) or 0.0
        tax_pay = safe_float(r[4]) or 0.0
        inc_year = (r[5] or "2024-25").strip() if len(r) > 5 else "2024-25"
        ent = {
            "entity_name": name,
            "abn": abn,
            "income_year": inc_year,
            "total_income_aud": round(tot_inc, 2),
            "taxable_income_aud": round(taxable_inc, 2),
            "tax_payable_aud": round(tax_pay, 2),
            "prrt_payable_aud": round(prrt_by_abn.get(abn, 0.0), 2),
        }
        entities.append(ent)
        # Prefer 2024-25 row if an ABN appears twice (e.g., late 2023-24 + 2024-25)
        prev = by_abn.get(abn)
        if prev is None or (inc_year == "2024-25" and prev["income_year"] != "2024-25"):
            by_abn[abn] = ent

    primary_entities = [e for e in entities if e["income_year"] == "2024-25"] or entities
    zero_tax = [e for e in primary_entities if e["tax_payable_aud"] <= 0.0]
    total_income = sum(e["total_income_aud"] for e in primary_entities)
    total_taxable = sum(e["taxable_income_aud"] for e in primary_entities)
    total_tax_payable = sum(e["tax_payable_aud"] for e in primary_entities)
    zero_tax_pct = round(100.0 * len(zero_tax) / len(primary_entities), 1) if primary_entities else 0.0

    # Strictly verified ABN join against AusTender suppliers & AEC overlaps
    austender_suppliers, _ = collect_austender_suppliers()
    abn_matches: List[Dict[str, Any]] = []
    for abn, sup in austender_suppliers.items():
        ato = by_abn.get(abn)
        if not ato:
            continue
        eff_rate = (
            round(100.0 * ato["tax_payable_aud"] / ato["total_income_aud"], 2)
            if ato["total_income_aud"] > 0
            else 0.0
        )
        abn_matches.append(
            {
                "abn": abn,
                "ato_entity_name": ato["entity_name"],
                "austender_supplier_name": sup["austender_supplier_name"],
                "income_year": ato["income_year"],
                "total_income_aud": ato["total_income_aud"],
                "taxable_income_aud": ato["taxable_income_aud"],
                "tax_payable_aud": ato["tax_payable_aud"],
                "prrt_payable_aud": ato["prrt_payable_aud"],
                "tax_to_income_pct": eff_rate,
                "austender_contract_count": sup["contract_count"],
                "austender_total_value_aud": round(sup["total_value_aud"], 2),
                "austender_agencies": sup["agencies"],
                "aec_donor_overlap": bool(sup["aec_donor_overlap"]),
                "aec_total_disclosed_aud": sup["aec_total_disclosed_aud"],
                "aec_parties": sup["aec_parties"],
                "ato_source_url": "https://data.gov.au/data/dataset/corporate-transparency",
            }
        )

    abn_matches.sort(key=lambda x: (-x["austender_total_value_aud"], -x["total_income_aud"]))
    top_zero_tax = sorted(zero_tax, key=lambda x: -x["total_income_aud"])[:25]

    print(
        f"  -> Parsed {len(primary_entities):,} ATO 2024-25 entities ({len(zero_tax):,} with $0 tax payable = {zero_tax_pct}%), "
        f"{len(abn_matches)} exact ABN matches with AusTender suppliers"
    )
    return {
        "income_year": "2024-25",
        "source_url": "https://data.gov.au/data/dataset/corporate-transparency",
        "dataset_download_url": ATO_TAX_2024_25_URL,
        "license": "CC BY 3.0 AU — Australian Taxation Office",
        "note": (
            "Covers corporate tax entities reporting total income of $100M+ in ATO 2024-25 returns (cut-off 1 Aug 2026). "
            "Per ATO guidance, $0 income tax payable can arise from capital deductions, prior-year losses, or accounting/tax "
            "timing differences and is presented strictly as factual public tax disclosure alongside AusTender ABN records."
        ),
        "summary": {
            "entities_2024_25": len(primary_entities),
            "entities_total_rows": len(entities),
            "entities_zero_tax": len(zero_tax),
            "zero_tax_share_pct": zero_tax_pct,
            "total_income_aud": round(total_income, 2),
            "total_taxable_income_aud": round(total_taxable, 2),
            "total_tax_payable_aud": round(total_tax_payable, 2),
            "prrt_entities_count": len(prrt_by_abn),
            "prrt_payable_aud": round(sum(prrt_by_abn.values()), 2),
            "austender_abn_matches_count": len(abn_matches),
        },
        "austender_abn_matches": abn_matches[:40],
        "top_zero_tax_by_income": top_zero_tax,
    }


# ---------------------------------------------------------------------------
# 5. OAIC Agency FOI Data 2024-25 XLSX (CC BY 3.0 AU)
# ---------------------------------------------------------------------------


def ingest_oaic_foi(force: bool = False) -> Dict[str, Any]:
    print("5/5 Fetching OAIC Agency FOI Data 2024-25 XLSX...")
    cpath = get_cache_path("health_env", "oaic_agency_foi_2024_25.xlsx")
    raw = fetch_cached_bytes(OAIC_FOI_2024_25_URL, cpath, force=force, timeout=60, retries=3)
    sheets = read_xlsx_sheets(
        raw,
        target_sheets=["Request numbers", "Action on requests", "Charges", "Requests top 20", "Determined top 20"],
    )

    # Parse full-agency tables cleanly by locating header columns dynamically
    req_rows = sheets.get("Request numbers") or []
    act_rows = sheets.get("Action on requests") or []
    chg_rows = sheets.get("Charges") or []

    def is_portfolio_banner(row: List[str]) -> bool:
        """OAIC sheets insert portfolio divider rows where every cell repeats the portfolio name."""
        if not row or not row[0].strip():
            return True
        non_empty = [c.strip() for c in row[1:6] if c.strip()]
        if non_empty and all(c == row[0].strip() for c in non_empty):
            return True
        if row[0].strip().lower() in ("agency", "total", "grand total", "all agencies", "p"):
            return True
        return False

    # Inspect Request numbers header: find 'Requests received from applicant' T column
    # Row 0 has merged section titles, Row 1 has P / O / T sub-headers
    req_total_col = 6  # default fallback: col 0=Agency, 1-3=On Hand (P,O,T), 4-6=Received (P,O,T)
    if len(req_rows) >= 2:
        r0, r1 = req_rows[0], req_rows[1]
        for idx in range(1, min(len(r0), len(r1))):
            if "received from applicant" in (r0[idx] or "").lower() and (r1[idx] or "").strip().upper() == "T":
                req_total_col = idx
                break

    agencies: Dict[str, Dict[str, Any]] = {}
    for row in req_rows[2:]:
        if is_portfolio_banner(row):
            continue
        name = row[0].strip()
        if not name or name.lower().startswith("total"):
            continue
        rec_val = safe_float(row[req_total_col]) if req_total_col < len(row) else None
        if rec_val is None:
            continue
        agencies[name] = {
            "agency": name,
            "requests_received": int(round(rec_val)),
            "requests_determined": 0,
            "granted_in_full": 0,
            "granted_in_part": 0,
            "refused": 0,
            "charges_collected_aud": 0.0,
        }

    # Parse Action on requests: Granted in Full (T), Granted in Part (T), Access refused (T), Total determined (T)
    gf_col, gp_col, ref_col, det_col = 3, 7, 11, None
    if len(act_rows) >= 2:
        r0, r1 = act_rows[0], act_rows[1]
        for idx in range(1, min(len(r0), len(r1))):
            h0 = (r0[idx] or "").lower()
            h1 = (r1[idx] or "").strip().upper()
            if "granted in full" in h0 and h1 == "T":
                gf_col = idx
            elif "granted in part" in h0 and h1 == "T":
                gp_col = idx
            elif "refused" in h0 and h1 == "T":
                ref_col = idx
            elif ("total" in h0 and "determin" in h0) and h1 == "T":
                det_col = idx

    for row in act_rows[2:]:
        if is_portfolio_banner(row):
            continue
        name = row[0].strip()
        if not name or name.lower().startswith("total"):
            continue
        gf = int(round(safe_float(row[gf_col]) or 0.0)) if gf_col < len(row) else 0
        gp = int(round(safe_float(row[gp_col]) or 0.0)) if gp_col < len(row) else 0
        rf = int(round(safe_float(row[ref_col]) or 0.0)) if ref_col < len(row) else 0
        det = int(round(safe_float(row[det_col]) or 0.0)) if (det_col is not None and det_col < len(row)) else (gf + gp + rf)
        if det == 0 and (gf + gp + rf) > 0:
            det = gf + gp + rf
        ent = agencies.setdefault(
            name,
            {
                "agency": name,
                "requests_received": 0,
                "requests_determined": 0,
                "granted_in_full": 0,
                "granted_in_part": 0,
                "refused": 0,
                "charges_collected_aud": 0.0,
            },
        )
        ent["granted_in_full"] = gf
        ent["granted_in_part"] = gp
        ent["refused"] = rf
        ent["requests_determined"] = det

    # Parse Charges: Total charges collected ($) T column
    chg_col = None
    if len(chg_rows) >= 2:
        r0, r1 = chg_rows[0], chg_rows[1]
        for idx in range(1, min(len(r0), len(r1))):
            h0 = (r0[idx] or "").lower()
            h1 = (r1[idx] or "").strip().upper()
            if "charges collected" in h0 and h1 == "T":
                chg_col = idx
                break
        if chg_col is None:
            for idx in range(len(r0) - 1, 0, -1):
                if "collected" in (r0[idx] or "").lower():
                    chg_col = idx
                    break

    if chg_col is not None:
        for row in chg_rows[2:]:
            if is_portfolio_banner(row):
                continue
            name = row[0].strip()
            if name in agencies and chg_col < len(row):
                val = safe_float(row[chg_col])
                if val is not None:
                    agencies[name]["charges_collected_aud"] = round(val, 2)

    # Compute rates & national totals across all agencies
    agency_list: List[Dict[str, Any]] = []
    tot_req = 0
    tot_det = 0
    tot_gf = 0
    tot_gp = 0
    tot_rf = 0
    tot_chg = 0.0

    for ent in agencies.values():
        det = ent["requests_determined"]
        gf = ent["granted_in_full"]
        gp = ent["granted_in_part"]
        rf = ent["refused"]
        # Use gf+gp+rf as denominator for grant/refusal split (matching OAIC Determined top 20)
        denom = gf + gp + rf
        gf_pct = round(100.0 * gf / denom, 1) if denom > 0 else None
        gp_pct = round(100.0 * gp / denom, 1) if denom > 0 else None
        rf_pct = round(100.0 * rf / denom, 1) if denom > 0 else None

        tot_req += ent["requests_received"]
        tot_det += denom
        tot_gf += gf
        tot_gp += gp
        tot_rf += rf
        tot_chg += ent["charges_collected_aud"]

        agency_list.append(
            {
                "agency": ent["agency"],
                "requests_received": ent["requests_received"],
                "requests_determined": denom,
                "granted_in_full": gf,
                "granted_in_part": gp,
                "refused": rf,
                "granted_in_full_pct": gf_pct,
                "granted_in_part_pct": gp_pct,
                "refused_pct": rf_pct,
                "charges_collected_aud": round(ent["charges_collected_aud"], 2),
            }
        )

    agency_list.sort(key=lambda x: (-x["requests_received"], -x["requests_determined"], x["agency"]))
    top_agencies = [a for a in agency_list if a["requests_received"] > 0 or a["requests_determined"] > 0][:35]

    nat_gf_pct = round(100.0 * tot_gf / tot_det, 1) if tot_det > 0 else 0.0
    nat_gp_pct = round(100.0 * tot_gp / tot_det, 1) if tot_det > 0 else 0.0
    nat_rf_pct = round(100.0 * tot_rf / tot_det, 1) if tot_det > 0 else 0.0

    print(
        f"  -> Parsed {len(agency_list)} OAIC agencies (2024-25): {tot_req:,} requests received, "
        f"{tot_det:,} determined ({nat_gf_pct}% granted in full, {nat_rf_pct}% refused), ${tot_chg:,.0f} charges collected"
    )
    return {
        "financial_year": "2024-25",
        "source_url": "https://data.gov.au/data/dataset/freedom-of-information-statistics",
        "dataset_download_url": OAIC_FOI_2024_25_URL,
        "license": "CC BY 3.0 AU — Office of the Australian Information Commissioner",
        "national_summary": {
            "agencies_reporting": len(agency_list),
            "requests_received": tot_req,
            "requests_determined": tot_det,
            "granted_in_full": tot_gf,
            "granted_in_part": tot_gp,
            "refused": tot_rf,
            "granted_in_full_pct": nat_gf_pct,
            "granted_in_part_pct": nat_gp_pct,
            "refused_pct": nat_rf_pct,
            "charges_collected_aud": round(tot_chg, 2),
        },
        "by_agency": top_agencies,
    }


def avg_non_null(vals: List[Optional[float]]) -> Optional[float]:
    clean = [v for v in vals if v is not None]
    return round(sum(clean) / len(clean), 1) if clean else None


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest AIHW, EPBC, NPI, ATO Tax Transparency, and OAIC FOI.")
    parser.add_argument("--force", action="store_true", help="Re-download all upstream files bypassing cache.")
    args = parser.parse_args()

    electorates_geojson = json.loads((PROCESSED_DIR / "electorates.geojson").read_text(encoding="utf-8"))
    divisions_meta = (json.loads((PROCESSED_DIR / "divisions_dataset.json").read_text(encoding="utf-8"))).get("divisions") or {}
    spatial = DivisionSpatialIndex(electorates_geojson)

    aihw = ingest_aihw_hospitals(spatial, force=args.force)
    epbc = ingest_epbc_referrals(spatial, force=args.force)
    npi = ingest_npi_facilities(spatial, force=args.force)
    ato = ingest_ato_tax_transparency(force=args.force)
    oaic = ingest_oaic_foi(force=args.force)

    by_division_key: Dict[str, Dict[str, Any]] = {}
    divs_with_hosp = 0
    divs_with_epbc = 0
    divs_with_npi = 0

    for div_key, meta in sorted(divisions_meta.items()):
        h_items = aihw["by_div"].get(div_key, [])
        if h_items:
            divs_with_hosp += 1

        e_items = epbc["by_div"].get(div_key, [])
        if e_items:
            divs_with_epbc += 1
        e_cats = dict(Counter(x["category"] for x in e_items))

        n_facs = npi["by_div_facs"].get(div_key, [])
        if n_facs:
            divs_with_npi += 1
        n_top_ind = [{"industry": ind, "count": cnt} for ind, cnt in npi["by_div_inds"].get(div_key, Counter()).most_common(5)]

        by_division_key[div_key] = {
            "division": meta.get("division", div_key),
            "ced_code": meta.get("ced_code", ""),
            "state": meta.get("state", ""),
            "hospitals": {
                "count": len(h_items),
                "ed_4hr_pct_avg": avg_non_null([h["ed_4hr_pct"] for h in h_items]),
                "ed_seen_on_time_pct_avg": avg_non_null([h["ed_seen_on_time_pct"] for h in h_items]),
                "elective_median_wait_days_avg": avg_non_null([h["elective_median_wait_days"] for h in h_items]),
                "items": h_items[:15],
            },
            "epbc_referrals": {
                "count": len(e_items),
                "category_counts": e_cats,
                "items": e_items[:25],
            },
            "npi_facilities": {
                "facility_count": len(n_facs),
                "top_industries": n_top_ind,
                "sample_facilities": n_facs[:15],
            },
        }

    output = {
        "generated_at": utc_now_iso(),
        "sources": {
            "aihw_myhospitals": {
                "name": "AIHW MyHospitals Public REST API",
                "url": "https://www.aihw.gov.au/reports-data/myhospitals",
                "api": f"{AIHW_BASE}/reporting-units",
                "license": "CC BY 4.0 — Australian Institute of Health and Welfare",
                "reported_measures_used": aihw["rm_codes"],
            },
            "epbc_referrals": {
                "name": "EPBC Act Referrals Spatial Database (DCCEEW)",
                "url": "https://epbcpublicportal.environment.gov.au/",
                "api": EPBC_QUERY_URL,
                "license": "CC BY 4.0 — DCCEEW / Commonwealth of Australia",
                "window": epbc["window"],
            },
            "npi_facilities": {
                "name": "National Pollutant Inventory (NPI) Facilities",
                "url": "https://data.gov.au/data/dataset/npi",
                "download": NPI_FACILITIES_URL,
                "license": "CC BY 4.0 — DCCEEW / Commonwealth of Australia",
            },
            "ato_corporate_tax": {
                "name": "ATO Corporate Tax Transparency 2024-25",
                "url": "https://data.gov.au/data/dataset/corporate-transparency",
                "download": ATO_TAX_2024_25_URL,
                "license": "CC BY 3.0 AU — Australian Taxation Office",
            },
            "oaic_foi": {
                "name": "OAIC Agency FOI Statistics 2024-25",
                "url": "https://data.gov.au/data/dataset/freedom-of-information-statistics",
                "download": OAIC_FOI_2024_25_URL,
                "license": "CC BY 3.0 AU — Office of the Australian Information Commissioner",
            },
        },
        "national_summary": {
            "total_divisions": len(by_division_key),
            "divisions_with_hospitals": divs_with_hosp,
            "public_hospitals_mapped": aihw["mapped_count"],
            "hospitals_with_ed_metrics": aihw["with_ed"],
            "hospitals_with_elective_metrics": aihw["with_es"],
            "epbc_referrals_window": epbc["window"],
            "epbc_referrals_mapped": epbc["mapped_unique"],
            "divisions_with_epbc_referrals": divs_with_epbc,
            "epbc_by_category": epbc["by_category"],
            "npi_facilities_mapped": npi["mapped_count"],
            "divisions_with_npi_facilities": divs_with_npi,
            "ato_income_year": ato["income_year"],
            "ato_entities_count": ato["summary"]["entities_2024_25"],
            "ato_zero_tax_count": ato["summary"]["entities_zero_tax"],
            "ato_zero_tax_share_pct": ato["summary"]["zero_tax_share_pct"],
            "ato_austender_abn_matches_count": ato["summary"]["austender_abn_matches_count"],
            "oaic_foi_financial_year": oaic["financial_year"],
            "oaic_foi_total_requests": oaic["national_summary"]["requests_received"],
            "oaic_foi_granted_in_full_pct": oaic["national_summary"]["granted_in_full_pct"],
            "oaic_foi_refused_pct": oaic["national_summary"]["refused_pct"],
            "oaic_foi_charges_collected_aud": oaic["national_summary"]["charges_collected_aud"],
        },
        "by_division_key": by_division_key,
        "ato_tax_transparency": ato,
        "oaic_foi": oaic,
    }

    out_path = PROCESSED_DIR / "health_env_integrity.json"
    atomic_write_json(out_path, output, indent=2)
    size_kb = out_path.stat().st_size / 1024.0
    print(f"Wrote {out_path} ({size_kb:,.1f} KB) covering all {len(by_division_key)} divisions.")


if __name__ == "__main__":
    main()
