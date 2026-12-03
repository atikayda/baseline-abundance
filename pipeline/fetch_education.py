#!/usr/bin/env python3
"""
Education & Schools pipeline across all 150 ASGS 2025 Commonwealth Electoral Divisions.

Combines three open, primary Australian public datasets (pure Python stdlib):
1. ACARA 2025 School Profile + School Location (~9,755 schools, CC BY 4.0)
   Mapped to all 150 ASGS 2025 divisions via point-in-polygon against electorates.geojson.
   Also writes compact per-school coordinates/metrics to data/cache/education/schools_points_2025.json
   for the sub-division heat-map compiler.
2. ABS Census 2021 Education Suite (C21_G15_CED, C21_G16_CED, C21_G49_CED, plus C21_G01_CED
   for the aged-15+ denominator; CC BY 4.0) across 149/150 divisions (Bullwinkel WA null).
3. Productivity Commission Report on Government Services (RoGS) 2026 Part B —
   Section 4 (School Education) and Section 3 (ECEC) state/territory benchmarks (CC BY 4.0).

Output:
- data/processed/education.json (0644)
- data/cache/education/schools_points_2025.json (0644)
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import os
import re
import statistics
import sys
import xml.etree.ElementTree as ET
import zipfile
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

# ---------------------------------------------------------------------------
# Upstream URLs (all direct, keyless, CC BY 4.0)
# ---------------------------------------------------------------------------

ACARA_PROFILE_URL = (
    "https://dataandreporting.blob.core.windows.net/anrdataportal/"
    "Data-Access-Program/School%20Profile%202025.xlsx"
)
ACARA_LOCATION_URL = (
    "https://dataandreporting.blob.core.windows.net/anrdataportal/"
    "Data-Access-Program/School%20Location%202025.xlsx"
)
ACARA_PORTAL_URL = "https://www.acara.edu.au/contact-us/acara-data-access"

ABS_SDMX_HEADERS = {"Accept": "application/vnd.sdmx.data+csv;labels=both"}
ABS_G15_URL = "https://data.api.abs.gov.au/rest/data/ABS,C21_G15_CED,1.0.0/all"
ABS_G16_URL = "https://data.api.abs.gov.au/rest/data/ABS,C21_G16_CED,1.0.0/all"
ABS_G49_URL = "https://data.api.abs.gov.au/rest/data/ABS,C21_G49_CED,1.0.0/all"
ABS_G01_URL = "https://data.api.abs.gov.au/rest/data/ABS,C21_G01_CED,1.0.0/all"

ROGS_SCHOOLS_URL = (
    "https://assets.pc.gov.au/2026-06/"
    "rogs-202606-partb-section4-school-education-dataset.csv"
)
ROGS_ECEC_URL = (
    "https://assets.pc.gov.au/2026-06/"
    "rogs-202606-partb-section3-ecec-dataset.csv"
)
ROGS_PORTAL_URL = (
    "https://www.pc.gov.au/ongoing/report-on-government-services/2026/child-care-education-and-training"
)

STATE_NAME_TO_CODE = {
    "New South Wales": "NSW",
    "Victoria": "VIC",
    "Queensland": "QLD",
    "South Australia": "SA",
    "Western Australia": "WA",
    "Tasmania": "TAS",
    "Northern Territory": "NT",
    "Australian Capital Territory": "ACT",
}

ROGS_JURISDICTION_COLS = {
    "NSW": "NSW",
    "VIC": "Vic",
    "QLD": "Qld",
    "WA": "WA",
    "SA": "SA",
    "TAS": "Tas",
    "ACT": "ACT",
    "NT": "NT",
    "AUS": "Aust",
}

COL_REF_RE = re.compile(r"^([A-Z]+)")


# ---------------------------------------------------------------------------
# Pure-Python stdlib helpers (XLSX reader, numeric parsing, point-in-polygon)
# ---------------------------------------------------------------------------


def _col_index(col_letters: str) -> int:
    idx = 0
    for ch in col_letters:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def read_xlsx_sheet(xlsx_bytes: bytes, target_sheet: str) -> List[List[str]]:
    """Read a single worksheet from an XLSX workbook using stdlib zipfile + ElementTree."""
    ns_main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    ns_rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

    with zipfile.ZipFile(io.BytesIO(xlsx_bytes)) as zf:
        shared_strings: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall(f"{{{ns_main}}}si"):
                parts = [t.text or "" for t in si.iter(f"{{{ns_main}}}t")]
                shared_strings.append("".join(parts))

        wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
        rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rel_map = {
            rel.attrib["Id"]: rel.attrib["Target"]
            for rel in rels_root
            if "Id" in rel.attrib and "Target" in rel.attrib
        }

        sheet_target: Optional[str] = None
        for sheet_el in wb_root.findall(f".//{{{ns_main}}}sheet"):
            name = sheet_el.attrib.get("name", "")
            rid = sheet_el.attrib.get(f"{{{ns_rel}}}id", "")
            if name == target_sheet and rid in rel_map:
                tgt = rel_map[rid].lstrip("/")
                if not tgt.startswith("xl/"):
                    tgt = "xl/" + tgt
                sheet_target = tgt
                break

        if not sheet_target:
            raise ValueError(f"Worksheet {target_sheet!r} not found in workbook")

        rows: List[List[str]] = []
        with zf.open(sheet_target) as fh:
            for event, elem in ET.iterparse(fh, events=("end",)):
                if elem.tag != f"{{{ns_main}}}row":
                    continue
                row_vals: List[str] = []
                for c in elem.findall(f"{{{ns_main}}}c"):
                    ref = c.attrib.get("r", "")
                    m = COL_REF_RE.match(ref)
                    col_i = _col_index(m.group(1)) if m else len(row_vals)
                    while len(row_vals) <= col_i:
                        row_vals.append("")
                    ctype = c.attrib.get("t", "")
                    val = ""
                    if ctype == "s":
                        v_el = c.find(f"{{{ns_main}}}v")
                        if v_el is not None and v_el.text is not None:
                            s_idx = int(v_el.text)
                            if 0 <= s_idx < len(shared_strings):
                                val = shared_strings[s_idx]
                    elif ctype == "inlineStr":
                        parts = [t.text or "" for t in c.iter(f"{{{ns_main}}}t")]
                        val = "".join(parts)
                    else:
                        v_el = c.find(f"{{{ns_main}}}v")
                        if v_el is not None and v_el.text is not None:
                            val = v_el.text
                    row_vals[col_i] = val.strip()
                if any(v != "" for v in row_vals):
                    rows.append(row_vals)
                elem.clear()
        return rows


def safe_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    s = str(val).strip().replace(",", "")
    if not s or s.lower() in ("na", "n/a", "np", "..", "-", "null", "none"):
        return None
    try:
        v = float(s)
        return None if (math.isnan(v) or math.isinf(v)) else v
    except ValueError:
        return None


def safe_int(val: Any) -> Optional[int]:
    f = safe_float(val)
    return int(round(f)) if f is not None else None


def split_code_label(val: str) -> Tuple[str, str]:
    if ": " in val:
        code, label = val.split(": ", 1)
        return code.strip(), label.strip()
    return val.strip(), val.strip()


def _ring_bbox(ring: List[List[float]]) -> Tuple[float, float, float, float]:
    xs = [pt[0] for pt in ring]
    ys = [pt[1] for pt in ring]
    return min(xs), min(ys), max(xs), max(ys)


def _point_in_ring(lon: float, lat: float, ring: List[List[float]]) -> bool:
    inside = False
    n = len(ring)
    if n < 3:
        return False
    x1, y1 = ring[0][0], ring[0][1]
    for i in range(1, n + 1):
        x2, y2 = ring[i % n][0], ring[i % n][1]
        if (y1 > lat) != (y2 > lat):
            x_int = x1 + (lat - y1) * (x2 - x1) / (y2 - y1)
            if lon < x_int:
                inside = not inside
        x1, y1 = x2, y2
    return inside


def _point_to_segment_dist_sq(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float
) -> float:
    dx = x2 - x1
    dy = y2 - y1
    if dx == 0.0 and dy == 0.0:
        return (px - x1) ** 2 + (py - y1) ** 2
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))
    cx = x1 + t * dx
    cy = y1 + t * dy
    return (px - cx) ** 2 + (py - cy) ** 2


class ElectorateLocator:
    """Fast pure-Python point-in-polygon and nearest-boundary locator for ASGS 2025 CEDs."""

    def __init__(self, geojson_path: Path) -> None:
        gj = json.loads(geojson_path.read_text(encoding="utf-8"))
        self.divisions: Dict[str, Dict[str, Any]] = {}
        self._polys: List[Tuple[str, Tuple[float, float, float, float], List[List[List[float]]]]] = []

        for feat in gj.get("features", []):
            props = feat.get("properties") or {}
            key = str(props.get("key") or norm_name(props.get("division", "")))
            div_name = str(props.get("division") or "")
            state_full = str(props.get("state") or "")
            state_code = STATE_NAME_TO_CODE.get(state_full, state_full)
            ced_code = str(props.get("ced_code") or "")
            self.divisions[key] = {
                "key": key,
                "division": div_name,
                "state": state_code,
                "state_name": state_full,
                "ced_code": ced_code,
            }
            geom = feat.get("geometry") or {}
            gtype = geom.get("type")
            coords = geom.get("coordinates") or []
            poly_list: List[List[List[List[float]]]] = []
            if gtype == "Polygon":
                poly_list = [coords]
            elif gtype == "MultiPolygon":
                poly_list = coords
            for poly in poly_list:
                if not poly or not poly[0]:
                    continue
                bbox = _ring_bbox(poly[0])
                self._polys.append((key, bbox, poly))

    def locate(self, lon: float, lat: float) -> Optional[str]:
        for key, (minx, miny, maxx, maxy), poly in self._polys:
            if lon < minx or lon > maxx or lat < miny or lat > maxy:
                continue
            if not _point_in_ring(lon, lat, poly[0]):
                continue
            in_hole = False
            for hole in poly[1:]:
                if _point_in_ring(lon, lat, hole):
                    in_hole = True
                    break
            if not in_hole:
                return key
        return None

    def nearest(self, lon: float, lat: float, state_code: Optional[str] = None) -> Tuple[Optional[str], float]:
        """Nearest boundary vertex/segment fallback (returns key and approx km distance)."""
        best_key: Optional[str] = None
        best_d2 = float("inf")
        for key, (minx, miny, maxx, maxy), poly in self._polys:
            if state_code and self.divisions[key]["state"] != state_code:
                continue
            # Quick bbox distance lower bound
            dx = 0.0 if minx <= lon <= maxx else (minx - lon if lon < minx else lon - maxx)
            dy = 0.0 if miny <= lat <= maxy else (miny - lat if lat < miny else lat - maxy)
            if dx * dx + dy * dy >= best_d2:
                continue
            outer = poly[0]
            for i in range(len(outer) - 1):
                d2 = _point_to_segment_dist_sq(
                    lon, lat, outer[i][0], outer[i][1], outer[i + 1][0], outer[i + 1][1]
                )
                if d2 < best_d2:
                    best_d2 = d2
                    best_key = key
        # Approximate km at mid-Australia latitude (~111 km/deg)
        dist_km = math.sqrt(best_d2) * 111.0 if best_key is not None else float("inf")
        return best_key, dist_km


# ---------------------------------------------------------------------------
# Pillar 1: ACARA 2025 School Profile + School Location
# ---------------------------------------------------------------------------


def ingest_acara_2025(
    locator: ElectorateLocator, force: bool = False
) -> Tuple[Dict[str, Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    prof_path = get_cache_path("education", "acara_school_profile_2025.xlsx")
    loc_path = get_cache_path("education", "acara_school_location_2025.xlsx")

    prof_bytes = fetch_cached_bytes(ACARA_PROFILE_URL, prof_path, force=force, timeout=120)
    loc_bytes = fetch_cached_bytes(ACARA_LOCATION_URL, loc_path, force=force, timeout=120)

    prof_rows = read_xlsx_sheet(prof_bytes, "SchoolProfile 2025")
    loc_rows = read_xlsx_sheet(loc_bytes, "SchoolLocations 2025")

    ph = {h: i for i, h in enumerate(prof_rows[0])}
    lh = {h: i for i, h in enumerate(loc_rows[0])}

    def get_col(row: List[str], idx_map: Dict[str, int], name: str) -> str:
        idx = idx_map.get(name)
        return row[idx] if (idx is not None and idx < len(row)) else ""

    # Index locations by ACARA SML ID (prefer Head Campus / Single Entity if ever duplicated)
    loc_by_id: Dict[str, List[str]] = {}
    for row in loc_rows[1:]:
        sid = get_col(row, lh, "ACARA SML ID")
        if not sid:
            continue
        ct = get_col(row, lh, "Campus Type")
        if sid not in loc_by_id or "Head" in ct or "Single" in ct:
            loc_by_id[sid] = row

    schools_by_div: Dict[str, List[Dict[str, Any]]] = {k: [] for k in locator.divisions}
    school_points: List[Dict[str, Any]] = []

    match_stats = {
        "profile_schools_total": 0,
        "location_campuses_total": len(loc_rows) - 1,
        "matched_point_in_polygon": 0,
        "matched_acara_ced_fallback": 0,
        "matched_nearest_boundary_fallback": 0,
        "unmatched": 0,
    }

    for row in prof_rows[1:]:
        sid = get_col(row, ph, "ACARA SML ID")
        if not sid:
            continue
        match_stats["profile_schools_total"] += 1

        loc_row = loc_by_id.get(sid)
        lat = safe_float(get_col(loc_row, lh, "Latitude")) if loc_row else None
        lon = safe_float(get_col(loc_row, lh, "Longitude")) if loc_row else None
        acara_ced_name = get_col(loc_row, lh, "Commonwealth Electoral Division Name") if loc_row else ""
        state_code = get_col(row, ph, "State").upper()

        div_key: Optional[str] = None
        if lat is not None and lon is not None:
            div_key = locator.locate(lon, lat)
            if div_key:
                match_stats["matched_point_in_polygon"] += 1

        if not div_key and acara_ced_name:
            cand = norm_name(acara_ced_name)
            if cand in locator.divisions:
                div_key = cand
                match_stats["matched_acara_ced_fallback"] += 1

        if not div_key and lat is not None and lon is not None:
            near_key, dist_km = locator.nearest(lon, lat, state_code=state_code if state_code in STATE_NAME_TO_CODE.values() else None)
            if not near_key:
                near_key, dist_km = locator.nearest(lon, lat, state_code=None)
            if near_key and dist_km < 50.0:
                div_key = near_key
                match_stats["matched_nearest_boundary_fallback"] += 1

        if not div_key:
            match_stats["unmatched"] += 1
            continue

        sector = get_col(row, ph, "School Sector")
        school_name = get_col(row, ph, "School Name")
        icsea = safe_float(get_col(row, ph, "ICSEA"))
        bottom_sea = safe_float(get_col(row, ph, "Bottom SEA Quarter (%)"))
        top_sea = safe_float(get_col(row, ph, "Top SEA Quarter (%)"))
        fte_enrol = safe_float(get_col(row, ph, "Full Time Equivalent Enrolments"))
        tot_enrol = safe_float(get_col(row, ph, "Total Enrolments"))
        enrol_fte = fte_enrol if (fte_enrol is not None and fte_enrol > 0) else (tot_enrol or 0.0)
        fte_teach = safe_float(get_col(row, ph, "Full Time Equivalent Teaching Staff"))
        indig_pct = safe_float(get_col(row, ph, "Indigenous Enrolments (%)"))
        lbote_pct = safe_float(get_col(row, ph, "Language Background Other Than English - Yes (%)"))

        str_ratio = (
            round(enrol_fte / fte_teach, 2)
            if (enrol_fte and enrol_fte > 0 and fte_teach and fte_teach > 0)
            else None
        )

        rec = {
            "sml_id": sid,
            "name": school_name,
            "sector": sector,
            "school_type": get_col(row, ph, "School Type"),
            "icsea": int(round(icsea)) if icsea is not None else None,
            "bottom_sea_pct": bottom_sea,
            "top_sea_pct": top_sea,
            "enrolments_fte": enrol_fte,
            "fte_teaching_staff": fte_teach,
            "str_ratio": str_ratio,
            "indigenous_pct": indig_pct,
            "lbote_pct": lbote_pct,
            "lat": round(lat, 4) if lat is not None else None,
            "lon": round(lon, 4) if lon is not None else None,
        }
        schools_by_div[div_key].append(rec)

        if lat is not None and lon is not None:
            school_points.append(
                {
                    "div": div_key,
                    "lat": round(lat, 4),
                    "lon": round(lon, 4),
                    "name": school_name,
                    "sector": sector,
                    "icsea": rec["icsea"],
                    "enrolments": int(round(enrol_fte)) if enrol_fte else 0,
                    "str_ratio": str_ratio,
                    "bottom_sea_pct": round(bottom_sea, 1) if bottom_sea is not None else None,
                }
            )

    def weighted_mean(items: List[Dict[str, Any]], field: str, digits: int = 1) -> Optional[float]:
        num = 0.0
        den = 0.0
        for s in items:
            v = s.get(field)
            w = s.get("enrolments_fte") or 0.0
            if v is not None and w > 0:
                num += v * w
                den += w
        if den <= 0:
            return None
        return round(num / den, digits)

    def calc_str(items: List[Dict[str, Any]]) -> Optional[float]:
        enr = 0.0
        tch = 0.0
        for s in items:
            e = s.get("enrolments_fte") or 0.0
            t = s.get("fte_teaching_staff") or 0.0
            if e > 0 and t > 0:
                enr += e
                tch += t
        if tch <= 0:
            return None
        return round(enr / tch, 2)

    div_acara: Dict[str, Dict[str, Any]] = {}
    all_schools_flat: List[Dict[str, Any]] = []

    for key in sorted(locator.divisions):
        slist = schools_by_div[key]
        all_schools_flat.extend(slist)

        govt = [s for s in slist if s["sector"] == "Government"]
        cath = [s for s in slist if s["sector"] == "Catholic"]
        indep = [s for s in slist if s["sector"] == "Independent"]
        non_govt = [s for s in slist if s["sector"] != "Government"]

        tot_enr = sum(s["enrolments_fte"] for s in slist)
        govt_enr = sum(s["enrolments_fte"] for s in govt)
        non_govt_enr = sum(s["enrolments_fte"] for s in non_govt)

        w_icsea = weighted_mean(slist, "icsea", 1)
        g_icsea = weighted_mean(govt, "icsea", 1)
        ng_icsea = weighted_mean(non_govt, "icsea", 1)
        icsea_gap = (
            round(ng_icsea - g_icsea, 1)
            if (g_icsea is not None and ng_icsea is not None)
            else None
        )

        icsea_candidates = [
            s for s in slist if s["icsea"] is not None and (s["enrolments_fte"] or 0) > 0
        ]
        min_school = None
        max_school = None
        if icsea_candidates:
            s_min = min(icsea_candidates, key=lambda s: (s["icsea"], -(s["enrolments_fte"] or 0)))
            s_max = max(icsea_candidates, key=lambda s: (s["icsea"], s["enrolments_fte"] or 0))
            min_school = {
                "name": s_min["name"],
                "sector": s_min["sector"],
                "icsea": s_min["icsea"],
                "enrolments": int(round(s_min["enrolments_fte"])),
            }
            max_school = {
                "name": s_max["name"],
                "sector": s_max["sector"],
                "icsea": s_max["icsea"],
                "enrolments": int(round(s_max["enrolments_fte"])),
            }

        div_acara[key] = {
            "school_count": len(slist),
            "govt_school_count": len(govt),
            "catholic_school_count": len(cath),
            "independent_school_count": len(indep),
            "total_enrolments_fte": round(tot_enr, 1),
            "govt_enrolments_fte": round(govt_enr, 1),
            "non_govt_enrolments_fte": round(non_govt_enr, 1),
            "govt_enrolment_share_pct": round((govt_enr / tot_enr) * 100.0, 1) if tot_enr > 0 else None,
            "non_govt_enrolment_share_pct": round((non_govt_enr / tot_enr) * 100.0, 1) if tot_enr > 0 else None,
            "weighted_mean_icsea": w_icsea,
            "govt_mean_icsea": g_icsea,
            "non_govt_mean_icsea": ng_icsea,
            "icsea_sector_gap": icsea_gap,
            "bottom_sea_quarter_pct": weighted_mean(slist, "bottom_sea_pct", 1),
            "govt_bottom_sea_quarter_pct": weighted_mean(govt, "bottom_sea_pct", 1),
            "non_govt_bottom_sea_quarter_pct": weighted_mean(non_govt, "bottom_sea_pct", 1),
            "top_sea_quarter_pct": weighted_mean(slist, "top_sea_pct", 1),
            "student_teacher_ratio_all": calc_str(slist),
            "student_teacher_ratio_govt": calc_str(govt),
            "student_teacher_ratio_non_govt": calc_str(non_govt),
            "indigenous_student_pct": weighted_mean(slist, "indigenous_pct", 1),
            "lbote_student_pct": weighted_mean(slist, "lbote_pct", 1),
            "icsea_min_school": min_school,
            "icsea_max_school": max_school,
        }

    # National ACARA summary
    govt_all = [s for s in all_schools_flat if s["sector"] == "Government"]
    cath_all = [s for s in all_schools_flat if s["sector"] == "Catholic"]
    indep_all = [s for s in all_schools_flat if s["sector"] == "Independent"]
    non_govt_all = [s for s in all_schools_flat if s["sector"] != "Government"]
    tot_enr_all = sum(s["enrolments_fte"] for s in all_schools_flat)
    govt_enr_all = sum(s["enrolments_fte"] for s in govt_all)
    ng_enr_all = sum(s["enrolments_fte"] for s in non_govt_all)
    nat_g_icsea = weighted_mean(govt_all, "icsea", 1)
    nat_ng_icsea = weighted_mean(non_govt_all, "icsea", 1)

    national_acara = {
        "match_stats": match_stats,
        "schools_mapped": len(all_schools_flat),
        "govt_school_count": len(govt_all),
        "catholic_school_count": len(cath_all),
        "independent_school_count": len(indep_all),
        "total_enrolments_fte": round(tot_enr_all, 1),
        "govt_enrolments_fte": round(govt_enr_all, 1),
        "non_govt_enrolments_fte": round(ng_enr_all, 1),
        "govt_enrolment_share_pct": round((govt_enr_all / tot_enr_all) * 100.0, 1) if tot_enr_all else None,
        "non_govt_enrolment_share_pct": round((ng_enr_all / tot_enr_all) * 100.0, 1) if tot_enr_all else None,
        "weighted_mean_icsea": weighted_mean(all_schools_flat, "icsea", 1),
        "govt_mean_icsea": nat_g_icsea,
        "non_govt_mean_icsea": nat_ng_icsea,
        "icsea_sector_gap": (
            round(nat_ng_icsea - nat_g_icsea, 1)
            if (nat_g_icsea is not None and nat_ng_icsea is not None)
            else None
        ),
        "bottom_sea_quarter_pct": weighted_mean(all_schools_flat, "bottom_sea_pct", 1),
        "govt_bottom_sea_quarter_pct": weighted_mean(govt_all, "bottom_sea_pct", 1),
        "non_govt_bottom_sea_quarter_pct": weighted_mean(non_govt_all, "bottom_sea_pct", 1),
        "top_sea_quarter_pct": weighted_mean(all_schools_flat, "top_sea_pct", 1),
        "student_teacher_ratio_all": calc_str(all_schools_flat),
        "student_teacher_ratio_govt": calc_str(govt_all),
        "student_teacher_ratio_non_govt": calc_str(non_govt_all),
        "indigenous_student_pct": weighted_mean(all_schools_flat, "indigenous_pct", 1),
        "lbote_student_pct": weighted_mean(all_schools_flat, "lbote_pct", 1),
    }

    return div_acara, school_points, national_acara


# ---------------------------------------------------------------------------
# Pillar 2: ABS Census 2021 Education Suite (G15, G16, G49 + G01 aged 15+)
# ---------------------------------------------------------------------------


def ingest_abs_census_education(
    locator: ElectorateLocator, force: bool = False
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Any]]:
    g15_path = get_cache_path("education", "abs_c21_g15_ced.csv")
    g16_path = get_cache_path("education", "abs_c21_g16_ced.csv")
    g49_path = get_cache_path("education", "abs_c21_g49_ced.csv")

    g15_raw = fetch_cached_bytes(ABS_G15_URL, g15_path, force=force, timeout=120, headers=ABS_SDMX_HEADERS)
    g16_raw = fetch_cached_bytes(ABS_G16_URL, g16_path, force=force, timeout=120, headers=ABS_SDMX_HEADERS)
    g49_raw = fetch_cached_bytes(ABS_G49_URL, g49_path, force=force, timeout=120, headers=ABS_SDMX_HEADERS)

    # Reuse already-cached C21_G01_CED if available, otherwise fetch into education cache
    shared_g01 = CACHE_DIR / "housing_living_floor" / "C21_G01_CED.csv"
    edu_g01 = get_cache_path("education", "abs_c21_g01_ced.csv")
    if not force and shared_g01.exists() and shared_g01.stat().st_size > 1000:
        g01_raw = shared_g01.read_bytes()
    else:
        g01_raw = fetch_cached_bytes(ABS_G01_URL, edu_g01, force=force, timeout=120, headers=ABS_SDMX_HEADERS)

    def find_col(fieldnames: List[str], prefix: str) -> str:
        for fn in fieldnames:
            if fn == prefix or fn.startswith(prefix + ":"):
                return fn
        raise KeyError(f"Column starting with {prefix!r} not found in {fieldnames}")

    # G01: Persons aged 15+ = P_1 (Total persons) - 0_4 - 5_14
    g01_by_key: Dict[str, Dict[str, int]] = {}
    reader = csv.DictReader(io.StringIO(g01_raw.decode("utf-8-sig")))
    sex_col = find_col(reader.fieldnames, "SEXP")
    pchar_col = find_col(reader.fieldnames, "PCHAR")
    reg_col = find_col(reader.fieldnames, "REGION")
    for row in reader:
        if split_code_label(row[sex_col])[0] != "3":
            continue
        pc, _ = split_code_label(row[pchar_col])
        if pc not in ("P_1", "0_4", "5_14"):
            continue
        _, reg_label = split_code_label(row[reg_col])
        dk = norm_name(reg_label)
        val = safe_int(row["OBS_VALUE"])
        if val is not None:
            g01_by_key.setdefault(dk, {})[pc] = val

    # G15: Educational institution attendance (Persons)
    g15_by_key: Dict[str, Dict[str, int]] = {}
    reader = csv.DictReader(io.StringIO(g15_raw.decode("utf-8-sig")))
    sex_col = find_col(reader.fieldnames, "SEXP")
    ty_col = find_col(reader.fieldnames, "TYSTAP")
    reg_col = find_col(reader.fieldnames, "REGION")
    for row in reader:
        if split_code_label(row[sex_col])[0] != "3":
            continue
        tc, _ = split_code_label(row[ty_col])
        if tc not in ("10", "4", "5"):
            continue
        _, reg_label = split_code_label(row[reg_col])
        dk = norm_name(reg_label)
        val = safe_int(row["OBS_VALUE"])
        if val is not None:
            g15_by_key.setdefault(dk, {})[tc] = val

    # G16: Highest year of school completed (Persons, AGEP=_T)
    g16_by_key: Dict[str, Dict[str, int]] = {}
    reader = csv.DictReader(io.StringIO(g16_raw.decode("utf-8-sig")))
    sex_col = find_col(reader.fieldnames, "SEXP")
    age_col = find_col(reader.fieldnames, "AGEP")
    hscp_col = find_col(reader.fieldnames, "HSCP")
    reg_col = find_col(reader.fieldnames, "REGION")
    for row in reader:
        if split_code_label(row[sex_col])[0] != "3":
            continue
        if split_code_label(row[age_col])[0] != "_T":
            continue
        hc, _ = split_code_label(row[hscp_col])
        if hc not in ("1", "_N", "_T"):
            continue
        _, reg_label = split_code_label(row[reg_col])
        dk = norm_name(reg_label)
        val = safe_int(row["OBS_VALUE"])
        if val is not None:
            g16_by_key.setdefault(dk, {})[hc] = val

    # G49: Non-school qualification level of education (Persons, AGEP=_T)
    g49_by_key: Dict[str, Dict[str, int]] = {}
    reader = csv.DictReader(io.StringIO(g49_raw.decode("utf-8-sig")))
    sex_col = find_col(reader.fieldnames, "SEXP")
    age_col = find_col(reader.fieldnames, "AGEP")
    q_col = find_col(reader.fieldnames, "QALLP")
    reg_col = find_col(reader.fieldnames, "REGION")
    for row in reader:
        if split_code_label(row[sex_col])[0] != "3":
            continue
        if split_code_label(row[age_col])[0] != "_T":
            continue
        qc, _ = split_code_label(row[q_col])
        if qc not in ("1", "2", "3", "4", "51", "_N", "_T"):
            continue
        _, reg_label = split_code_label(row[reg_col])
        dk = norm_name(reg_label)
        val = safe_int(row["OBS_VALUE"])
        if val is not None:
            g49_by_key.setdefault(dk, {})[qc] = val

    div_census: Dict[str, Dict[str, Any]] = {}
    matched = 0
    missing: List[str] = []
    nat_yr12 = 0
    nat_yr12_stated = 0
    nat_bach = 0
    nat_tafe = 0
    nat_pop15 = 0
    nat_pre = 0
    nat_tafe_att = 0
    nat_uni_att = 0

    for key in sorted(locator.divisions):
        g15 = g15_by_key.get(key)
        g16 = g16_by_key.get(key)
        g49 = g49_by_key.get(key)
        g01 = g01_by_key.get(key)

        if not g15 or not g16 or not g49:
            missing.append(key)
            div_census[key] = {
                "census_2021_available": False,
                "year12_completion_pct": None,
                "bachelor_plus_pct": None,
                "tafe_cert_diploma_pct": None,
                "preschool_enrolment_count": None,
                "tafe_attending_count": None,
                "uni_attending_count": None,
            }
            continue

        matched += 1
        yr12 = g16.get("1", 0)
        g16_tot = g16.get("_T", 0)
        g16_ns = g16.get("_N", 0)
        yr12_stated = max(0, g16_tot - g16_ns)
        yr12_pct = round((yr12 / yr12_stated) * 100.0, 1) if yr12_stated > 0 else None

        if g01 and "P_1" in g01:
            pop_15plus = max(0, g01["P_1"] - g01.get("0_4", 0) - g01.get("5_14", 0))
        else:
            pop_15plus = g16_tot

        bach_plus = g49.get("1", 0) + g49.get("2", 0) + g49.get("3", 0)
        tafe_cert_dip = g49.get("4", 0) + g49.get("51", 0)

        bach_pct = round((bach_plus / pop_15plus) * 100.0, 1) if pop_15plus > 0 else None
        tafe_pct = round((tafe_cert_dip / pop_15plus) * 100.0, 1) if pop_15plus > 0 else None

        pre_cnt = g15.get("10", 0)
        tafe_att = g15.get("4", 0)
        uni_att = g15.get("5", 0)

        nat_yr12 += yr12
        nat_yr12_stated += yr12_stated
        nat_bach += bach_plus
        nat_tafe += tafe_cert_dip
        nat_pop15 += pop_15plus
        nat_pre += pre_cnt
        nat_tafe_att += tafe_att
        nat_uni_att += uni_att

        div_census[key] = {
            "census_2021_available": True,
            "year12_completion_pct": yr12_pct,
            "bachelor_plus_pct": bach_pct,
            "tafe_cert_diploma_pct": tafe_pct,
            "preschool_enrolment_count": pre_cnt,
            "tafe_attending_count": tafe_att,
            "uni_attending_count": uni_att,
        }

    national_census = {
        "divisions_with_census_2021": matched,
        "divisions_missing_census_2021": missing,
        "year12_completion_pct": round((nat_yr12 / nat_yr12_stated) * 100.0, 1) if nat_yr12_stated else None,
        "bachelor_plus_pct": round((nat_bach / nat_pop15) * 100.0, 1) if nat_pop15 else None,
        "tafe_cert_diploma_pct": round((nat_tafe / nat_pop15) * 100.0, 1) if nat_pop15 else None,
        "preschool_enrolment_count": nat_pre,
        "tafe_attending_count": nat_tafe_att,
        "uni_attending_count": nat_uni_att,
    }
    return div_census, national_census


# ---------------------------------------------------------------------------
# Pillar 3: Productivity Commission RoGS 2026 Part B (Schools + ECEC)
# ---------------------------------------------------------------------------


def ingest_rogs_2026(force: bool = False) -> Dict[str, Dict[str, Any]]:
    sch_path = get_cache_path("education", "rogs_2026_partb_sec4_schools.csv")
    ecec_path = get_cache_path("education", "rogs_2026_partb_sec3_ecec.csv")

    sch_raw = fetch_cached_bytes(ROGS_SCHOOLS_URL, sch_path, force=force, timeout=120)
    ecec_raw = fetch_cached_bytes(ROGS_ECEC_URL, ecec_path, force=force, timeout=120)

    benchmarks: Dict[str, Dict[str, Any]] = {
        st: {
            "jurisdiction": st,
            "expenditure_year": "2023-24",
            "retention_year": "2025",
            "ecec_year": "2025",
            "govt_per_student_aud": None,
            "govt_per_student_federal_aud": None,
            "govt_per_student_state_aud": None,
            "non_govt_per_student_aud": None,
            "non_govt_per_student_federal_aud": None,
            "non_govt_per_student_state_aud": None,
            "all_schools_per_student_aud": None,
            "year12_retention_pct": None,
            "year12_retention_indigenous_pct": None,
            "preschool_enrolment_pct": None,
            "childcare_50hr_weekly_cost_aud": None,
            "ecec_govt_exp_per_child_aud": None,
        }
        for st in ROGS_JURISDICTION_COLS
    }

    def set_row_vals(row: Dict[str, str], field: str, as_int: bool = False) -> None:
        for st, col in ROGS_JURISDICTION_COLS.items():
            v = safe_float(row.get(col))
            if v is not None:
                benchmarks[st][field] = int(round(v)) if as_int else round(v, 1)

    # Parse Section 4: Schools
    for row in csv.DictReader(io.StringIO(sch_raw.decode("utf-8-sig"))):
        tn = row.get("Table_Number", "")
        yr = row.get("Year", "")
        if tn == "4A.32" and yr == "2023-24" and row.get("School_Level") == "All school levels":
            sec = row.get("School_Sector", "")
            d6 = row.get("Description6", "")
            if sec == "Government schools":
                if d6 == "Australian; state and territory government expenditure":
                    set_row_vals(row, "govt_per_student_aud", as_int=True)
                elif d6 == "Australian Government payments":
                    set_row_vals(row, "govt_per_student_federal_aud", as_int=True)
                elif d6 == "State and territory government expenditure":
                    set_row_vals(row, "govt_per_student_state_aud", as_int=True)
            elif sec == "Non-government schools":
                if d6 == "Australian; state and territory government expenditure":
                    set_row_vals(row, "non_govt_per_student_aud", as_int=True)
                elif d6 == "Australian Government payments":
                    set_row_vals(row, "non_govt_per_student_federal_aud", as_int=True)
                elif d6 == "State and territory government expenditure":
                    set_row_vals(row, "non_govt_per_student_state_aud", as_int=True)
            elif sec == "All schools" and d6 == "Australian; state and territory government expenditure":
                set_row_vals(row, "all_schools_per_student_aud", as_int=True)

        elif (
            tn == "4A.25"
            and yr == "2025"
            and row.get("School_Sector") == "All schools"
            and row.get("Year_Level") == "Year 7/8 to Year 12"
            and row.get("Sex") == "All people"
            and row.get("Remoteness") == "All areas"
        ):
            ind = row.get("Indigenous_Status", "")
            d5 = row.get("Description5", "")
            if ind == "All people" and d5 == "All full-time students":
                set_row_vals(row, "year12_retention_pct", as_int=False)
            elif ind == "Aboriginal and Torres Strait Islander people" and "full-time students" in d5:
                set_row_vals(row, "year12_retention_indigenous_pct", as_int=False)

    # Parse Section 3: ECEC
    for row in csv.DictReader(io.StringIO(ecec_raw.decode("utf-8-sig"))):
        tn = row.get("Table_Number", "")
        yr = row.get("Year", "")
        if (
            tn == "3A.11"
            and yr == "2025"
            and row.get("Unit") == "%"
            and row.get("Description1", "").startswith("Proportion of children enrolled in a preschool program")
            and row.get("Description2") == "All children enrolled in preschool program"
        ):
            set_row_vals(row, "preschool_enrolment_pct", as_int=False)
        elif (
            tn == "3A.22"
            and yr == "2025"
            and row.get("Description2") == "Centre based day care"
            and row.get("Description3") == "All areas"
            and row.get("Unit") == "$/week"
        ):
            set_row_vals(row, "childcare_50hr_weekly_cost_aud", as_int=True)
        elif (
            tn == "3A.41"
            and yr == "2024-25"
            and row.get("Unit") == "$"
            and row.get("Description1", "").startswith("Australian; state and territory recurrent government")
        ):
            set_row_vals(row, "ecec_govt_exp_per_child_aud", as_int=True)

    return benchmarks


# ---------------------------------------------------------------------------
# Assemble final output
# ---------------------------------------------------------------------------


def run(force: bool = False) -> Dict[str, Any]:
    electorates_path = PROCESSED_DIR / "electorates.geojson"
    locator = ElectorateLocator(electorates_path)

    div_acara, school_points, nat_acara = ingest_acara_2025(locator, force=force)
    div_census, nat_census = ingest_abs_census_education(locator, force=force)
    state_benchmarks = ingest_rogs_2026(force=force)

    # Save compact school points cache for the sub-division gradient compiler
    points_path = get_cache_path("education", "schools_points_2025.json")
    atomic_write_json(points_path, school_points, indent=None)
    os.chmod(points_path, 0o644)

    by_division_key: Dict[str, Dict[str, Any]] = {}
    for key in sorted(locator.divisions):
        meta = locator.divisions[key]
        rec = {
            "division": meta["division"],
            "state": meta["state"],
            "ced_code": meta["ced_code"],
        }
        rec.update(div_acara[key])
        rec.update(div_census[key])
        by_division_key[key] = rec

    def med_of(field: str, digits: int = 1) -> Optional[float]:
        vals = [
            v[field]
            for v in by_division_key.values()
            if isinstance(v.get(field), (int, float))
        ]
        return round(statistics.median(vals), digits) if vals else None

    national_summary = {
        "divisions_total": len(by_division_key),
        "divisions_with_schools": sum(
            1 for v in by_division_key.values() if v["school_count"] > 0
        ),
        **nat_acara,
        "census_2021": nat_census,
        "medians": {
            "weighted_mean_icsea": med_of("weighted_mean_icsea", 1),
            "govt_mean_icsea": med_of("govt_mean_icsea", 1),
            "non_govt_mean_icsea": med_of("non_govt_mean_icsea", 1),
            "icsea_sector_gap": med_of("icsea_sector_gap", 1),
            "govt_enrolment_share_pct": med_of("govt_enrolment_share_pct", 1),
            "bottom_sea_quarter_pct": med_of("bottom_sea_quarter_pct", 1),
            "student_teacher_ratio_all": med_of("student_teacher_ratio_all", 2),
            "student_teacher_ratio_govt": med_of("student_teacher_ratio_govt", 2),
            "student_teacher_ratio_non_govt": med_of("student_teacher_ratio_non_govt", 2),
            "year12_completion_pct": med_of("year12_completion_pct", 1),
            "bachelor_plus_pct": med_of("bachelor_plus_pct", 1),
            "tafe_cert_diploma_pct": med_of("tafe_cert_diploma_pct", 1),
        },
    }

    payload: Dict[str, Any] = {
        "generated_at": utc_now_iso(),
        "sources": [
            {
                "id": "acara_2025",
                "name": "ACARA — School Profile 2025 & School Location 2025",
                "url": ACARA_PORTAL_URL,
                "profile_url": ACARA_PROFILE_URL,
                "location_url": ACARA_LOCATION_URL,
                "license": "CC BY 4.0 — Australian Curriculum, Assessment and Reporting Authority (ACARA)",
            },
            {
                "id": "abs_census_2021_edu",
                "name": "ABS 2021 Census CED Education Suite (C21_G15_CED, C21_G16_CED, C21_G49_CED, C21_G01_CED)",
                "url": "https://data.api.abs.gov.au/",
                "license": "CC BY 4.0 — Australian Bureau of Statistics",
            },
            {
                "id": "pc_rogs_2026_partb",
                "name": "Productivity Commission — Report on Government Services (RoGS) 2026 Part B (Schools & ECEC)",
                "url": ROGS_PORTAL_URL,
                "schools_csv_url": ROGS_SCHOOLS_URL,
                "ecec_csv_url": ROGS_ECEC_URL,
                "license": "CC BY 4.0 — Productivity Commission",
            },
        ],
        "methodology_note": (
            f"- **Schools & ICSEA (`ACARA 2025`):** Joins `School Profile 2025` ({nat_acara['match_stats']['profile_schools_total']:,} schools) with `School Location 2025` ({nat_acara['match_stats']['location_campuses_total']:,} campuses) on `ACARA SML ID`. Each school is assigned to an ASGS 2025 Commonwealth Electoral Division via point-in-polygon against `electorates.geojson` ({nat_acara['match_stats']['matched_point_in_polygon']:,} direct polygon matches, {nat_acara['match_stats']['matched_acara_ced_fallback']:,} ACARA CED-name fallbacks, {nat_acara['match_stats']['matched_nearest_boundary_fallback']:,} coastal nearest-boundary fallbacks).\n"
            "- **Electorate school averages:** `weighted_mean_icsea`, `govt_mean_icsea`, `non_govt_mean_icsea`, SEA quarter shares, Indigenous %, and LBOTE % are weighted by `Full Time Equivalent Enrolments` across reporting schools. `icsea_sector_gap` equals `non_govt_mean_icsea − govt_mean_icsea`. `student_teacher_ratio_*` equals `sum(FTE Enrolments) ÷ sum(FTE Teaching Staff)` across schools reporting both fields.\n"
            "- **Census 2021 attainment (`C21_G15_CED`, `C21_G16_CED`, `C21_G49_CED`):** `year12_completion_pct` is Year 12 or equivalent as a share of stated persons aged 15+ no longer attending school (`C21_G16_CED`). `bachelor_plus_pct` (Postgraduate, Graduate Diploma/Certificate, and Bachelor) and `tafe_cert_diploma_pct` (Advanced Diploma/Diploma and Certificate III/IV) are shares of persons aged 15+ (`C21_G01_CED`). Bullwinkel WA was created after the 2021 Census and is set to `census_2021_available: false` with `null` Census values.\n"
            "- **State & territory benchmarks (`PC RoGS 2026 Part B`):** Real government recurrent expenditure per FTE student (`4A.32`, 2023–24 dollars; includes user cost of capital for government schools and excludes it for non-government schools), Year 7/8 to Year 12 full-time apparent retention (`4A.25`, 2025), preschool enrolment in the year before full-time schooling (`3A.11`, 2025), and median weekly cost of 50 hours of CCS-approved centre-based day care (`3A.22`, 2025)."
        ),
        "national_summary": national_summary,
        "state_benchmarks": state_benchmarks,
        "by_division_key": by_division_key,
    }

    out_path = PROCESSED_DIR / "education.json"
    atomic_write_json(out_path, payload, indent=2)
    os.chmod(out_path, 0o644)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build data/processed/education.json from ACARA 2025, ABS Census 2021, and PC RoGS 2026."
    )
    parser.add_argument("--force", action="store_true", help="Re-download cached upstream files.")
    args = parser.parse_args()

    res = run(force=args.force)
    ns = res["national_summary"]
    ms = ns["match_stats"]
    print(
        f"[Education] {ns['divisions_with_schools']}/{ns['divisions_total']} divisions | "
        f"{ns['schools_mapped']:,}/{ms['profile_schools_total']:,} schools mapped "
        f"(PiP={ms['matched_point_in_polygon']:,}, CED-name={ms['matched_acara_ced_fallback']:,}, "
        f"nearest={ms['matched_nearest_boundary_fallback']:,}, unmatched={ms['unmatched']})"
    )
    print(
        f"  Enrolments FTE: {ns['total_enrolments_fte']:,.0f} "
        f"(Govt {ns['govt_enrolment_share_pct']}% vs Non-Govt {ns['non_govt_enrolment_share_pct']}%)"
    )
    print(
        f"  ICSEA: all={ns['weighted_mean_icsea']} | govt={ns['govt_mean_icsea']} | "
        f"non-govt={ns['non_govt_mean_icsea']} | gap={ns['icsea_sector_gap']:+.1f}"
    )
    print(
        f"  Student:Teacher Ratio: all={ns['student_teacher_ratio_all']} | "
        f"govt={ns['student_teacher_ratio_govt']} | non-govt={ns['student_teacher_ratio_non_govt']}"
    )
    c = ns["census_2021"]
    print(
        f"  Census 2021 ({c['divisions_with_census_2021']}/150 divs, missing={c['divisions_missing_census_2021']}): "
        f"Yr12={c['year12_completion_pct']}% | Bachelor+={c['bachelor_plus_pct']}% | "
        f"TAFE/Dip={c['tafe_cert_diploma_pct']}%"
    )
    aus = res["state_benchmarks"]["AUS"]
    print(
        f"  RoGS 2026 AUS: Govt=${aus['govt_per_student_aud']:,}/student vs "
        f"Non-Govt=${aus['non_govt_per_student_aud']:,}/student | "
        f"Yr12 retention={aus['year12_retention_pct']}% | "
        f"Preschool={aus['preschool_enrolment_pct']}% | "
        f"Childcare 50hr=${aus['childcare_50hr_weekly_cost_aud']}/wk"
    )


if __name__ == "__main__":
    main()
