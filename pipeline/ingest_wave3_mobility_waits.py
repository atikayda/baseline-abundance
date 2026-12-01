#!/usr/bin/env python3
"""
Baseline Abundance — Wave 3 Direct Mobility, Disability, SEIFA & DA Wait Times Pipeline

Ingests 4 live, keyless CC BY 4.0 datasets directly from official public APIs:
  1. ABS Data API `C21_G62_CED`: Method of Travel to Work (native CED commute mode shares:
     public transit, active walking/cycling, car, work-from-home)
  2. ABS Data API `C21_G18_CED`: Core Activity Need for Assistance (native CED disability prevalence)
  3. ABS Data API `ABS_SEIFA2021_SA2`: Socio-Economic Indexes for Areas (IRSAD, IRSD, IER, IEO),
     aggregated population-weighted (`URP * SA2->CED spatial weight`) onto all 150 ASGS 2025 divisions
  4. Direct DA Approval Wait Times from:
     - NSW Planning Portal `OnlineDA` (`ApplicationStatus: ["Determined"]`, `DeterminationDate - LodgementDate`
       & pre-lodgement `LodgementDate - SubmissionDate`) across NSW divisions & councils
     - Brisbane City Council `Development.i` (`DateRangeField: "decided"`, `date_determined - date_received`)
       across Brisbane federal divisions

Outputs:
  - data/processed/mobility_waits.json
Cache:
  - data/cache/wave3_mobility/
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
import statistics
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR.parent) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR.parent))

from pipeline.common import (
    CACHE_DIR,
    PROCESSED_DIR,
    USER_AGENT,
    atomic_write_json,
    fetch_cached_bytes,
    fetch_cached_json,
    get_cache_path,
    is_cache_fresh,
    norm_name,
    utc_now_iso,
)

ABS_G62_URL = "https://data.api.abs.gov.au/rest/data/ABS,C21_G62_CED,1.0.0/all"
ABS_G18_URL = "https://data.api.abs.gov.au/rest/data/ABS,C21_G18_CED,1.0.0/all"
ABS_SEIFA_URL = "https://data.api.abs.gov.au/rest/data/ABS,ABS_SEIFA2021_SA2,1.0.0/all?lastNObservations=1"
NSW_ONLINEDA_URL = "https://api.apps1.nsw.gov.au/eplanning/data/v0/OnlineDA"
BRISBANE_DEVI_URL = "https://developmenti.brisbane.qld.gov.au/Geo/GetApplicationFilterResults"

SDMX_HEADERS = {"Accept": "application/vnd.sdmx.data+csv;labels=both"}
POSTCODE_RE = re.compile(r"\b(\d{4})\b")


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
    try:
        v = float(val)
        return v if math.isfinite(v) else None
    except ValueError:
        return None


def parse_int(val: Any) -> int:
    v = parse_float(val)
    return int(round(v)) if v is not None else 0


def pct(num: float, den: float, digits: int = 2) -> Optional[float]:
    if den <= 0:
        return None
    return round((num / den) * 100.0, digits)


def percentile(sorted_vals: List[float], p: float) -> Optional[float]:
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return round(float(sorted_vals[0]), 1)
    k = (len(sorted_vals) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(float(sorted_vals[int(k)]), 1)
    return round(float(sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)), 1)


def parse_iso_date(raw: Optional[str]) -> Optional[date]:
    if not raw:
        return None
    s = str(raw).strip()[:10]
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Pure-Python Point-in-Polygon & Postcode Fallback Spatial Index
# ---------------------------------------------------------------------------


def _ring_bbox(ring: List[List[float]]) -> Tuple[float, float, float, float]:
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    return min(xs), min(ys), max(xs), max(ys)


def _point_in_ring(lng: float, lat: float, ring: List[List[float]]) -> bool:
    inside = False
    n = len(ring)
    if n < 3:
        return False
    x1, y1 = ring[0][0], ring[0][1]
    for i in range(1, n):
        x2, y2 = ring[i][0], ring[i][1]
        if (y1 > lat) != (y2 > lat):
            if lng < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
                inside = not inside
        x1, y1 = x2, y2
    return inside


def _geom_centroid(geom: Optional[Dict[str, Any]]) -> Optional[Tuple[float, float]]:
    if not geom:
        return None
    t = geom.get("type")
    c = geom.get("coordinates")
    if not c:
        return None
    if t == "Point":
        return float(c[0]), float(c[1])
    rings = []
    if t == "Polygon":
        rings = [c[0]]
    elif t == "MultiPolygon":
        rings = [p[0] for p in c if p and p[0]]
    if not rings:
        return None
    best = max(rings, key=lambda r: len(r))
    xs = [p[0] for p in best]
    ys = [p[1] for p in best]
    return (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0


class DivisionSpatialIndex:
    def __init__(self, electorates_gj: Dict[str, Any], poa_weights_path: Path):
        self.entries = []
        for feat in electorates_gj.get("features", []):
            props = feat.get("properties") or {}
            key = props["key"]
            state = props.get("state", "")
            g = feat.get("geometry") or {}
            raw_polys = [g["coordinates"]] if g.get("type") == "Polygon" else (g.get("coordinates") or [])
            polys = []
            for poly in raw_polys:
                if not poly or not poly[0]:
                    continue
                outer = poly[0]
                holes = poly[1:] if len(poly) > 1 else []
                polys.append((_ring_bbox(outer), outer, holes))
            if not polys:
                continue
            bb = (
                min(p[0][0] for p in polys),
                min(p[0][1] for p in polys),
                max(p[0][2] for p in polys),
                max(p[0][3] for p in polys),
            )
            self.entries.append((key, state, bb, polys))

        self.poa_primary: Dict[str, str] = {}
        if poa_weights_path.exists():
            pw = json.loads(poa_weights_path.read_text(encoding="utf-8")).get("weights", {})
            for poa, mapping in pw.items():
                if mapping:
                    self.poa_primary[str(poa).zfill(4)] = max(mapping.items(), key=lambda kv: kv[1])[0]

    def lookup(
        self,
        lng: Optional[float],
        lat: Optional[float],
        postcode: str = "",
        expected_state: Optional[str] = None,
    ) -> Optional[str]:
        if lng is not None and lat is not None and 110.0 <= lng <= 160.0 and -45.0 <= lat <= -9.0:
            for key, state, bb, polys in self.entries:
                if expected_state and state != expected_state:
                    continue
                if lng < bb[0] or lng > bb[2] or lat < bb[1] or lat > bb[3]:
                    continue
                for pbb, outer, holes in polys:
                    if lng < pbb[0] or lng > pbb[2] or lat < pbb[1] or lat > pbb[3]:
                        continue
                    if _point_in_ring(lng, lat, outer):
                        if not any(_point_in_ring(lng, lat, h) for h in holes):
                            return key
        if postcode:
            pc = str(postcode).strip().zfill(4)
            if pc in self.poa_primary:
                return self.poa_primary[pc]
        return None


# ---------------------------------------------------------------------------
# 1. ABS C21_G62_CED — Commute Mode Share
# ---------------------------------------------------------------------------


def parse_abs_g62_commute(force: bool = False) -> Dict[str, Dict[str, Any]]:
    cache_path = get_cache_path("wave3_mobility", "C21_G62_CED.csv")
    raw = fetch_cached_bytes(ABS_G62_URL, cache_path, force=force, timeout=90, headers=SDMX_HEADERS)
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8", errors="replace")))
    fns = list(reader.fieldnames or [])
    c_mtwp = find_col(fns, "MTWP")
    c_sex = find_col(fns, "SEXP")
    c_reg = find_col(fns, "REGION")
    c_val = find_col(fns, "OBS_VALUE")

    # Non-overlapping exact ABS MTWP categories:
    # Public transit: 1 (Train), 2 (Bus), 3 (Ferry), 4 (Tram/light rail),
    #   1_T (Train + 1 other), 1_2O (Train + 2 other),
    #   2_T (Bus + 1 other excl train), 2_2O (Bus + 2 other excl train)
    TRANSIT_CODES = {"1", "2", "3", "4", "1_T", "1_2O", "2_T", "2_2O"}
    ACTIVE_CODES = {"10", "232"}  # Bicycle, Walked only
    CAR_CODES = {"5", "6", "7", "8", "9"}  # Taxi/ride-share, Car driver/passenger, Truck, Motorbike
    TRAVEL_TOTAL_CODES = {"T_1", "T_2", "T_3"}

    acc: Dict[str, Dict[str, int]] = {}
    for row in reader:
        sex_code, _ = split_code_label(row.get(c_sex, ""))
        if sex_code != "3":  # Persons
            continue
        _, reg_name = split_code_label(row.get(c_reg, ""))
        key = norm_name(reg_name)
        if not key:
            continue
        code, _ = split_code_label(row.get(c_mtwp, ""))
        val = parse_int(row.get(c_val))
        rec = acc.setdefault(
            key,
            {"transit": 0, "active": 0, "car": 0, "wfh": 0, "travel_total": 0, "all_employed": 0},
        )
        if code in TRANSIT_CODES:
            rec["transit"] += val
        elif code in ACTIVE_CODES:
            rec["active"] += val
        elif code in CAR_CODES:
            rec["car"] += val
        elif code == "233":
            rec["wfh"] = val
        elif code in TRAVEL_TOTAL_CODES:
            rec["travel_total"] += val
        elif code == "_T":
            rec["all_employed"] = val

    out: Dict[str, Dict[str, Any]] = {}
    for key, r in acc.items():
        travel = r["travel_total"]
        worked = travel + r["wfh"]
        transit_active = r["transit"] + r["active"]
        out[key] = {
            "census_2021_available": True,
            "total_commuters": travel,
            "employed_worked": worked,
            "public_transit_count": r["transit"],
            "active_transport_count": r["active"],
            "public_transit_pct": pct(r["transit"], travel, 1),
            "active_transport_pct": pct(r["active"], travel, 1),
            "transit_and_active_pct": pct(transit_active, travel, 1),
            "car_pct": pct(r["car"], travel, 1),
            "wfh_pct": pct(r["wfh"], worked, 1),
        }
    print(f"[abs-g62] Parsed commute mode shares for {len(out)} CEDs")
    return out


# ---------------------------------------------------------------------------
# 2. ABS C21_G18_CED — Core Activity Need for Assistance (Disability)
# ---------------------------------------------------------------------------


def parse_abs_g18_disability(force: bool = False) -> Dict[str, Dict[str, Any]]:
    cache_path = get_cache_path("wave3_mobility", "C21_G18_CED.csv")
    raw = fetch_cached_bytes(ABS_G18_URL, cache_path, force=force, timeout=90, headers=SDMX_HEADERS)
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8", errors="replace")))
    fns = list(reader.fieldnames or [])
    c_sex = find_col(fns, "SEXP")
    c_age = find_col(fns, "AGEP")
    c_ass = find_col(fns, "ASSNP")
    c_reg = find_col(fns, "REGION")
    c_val = find_col(fns, "OBS_VALUE")

    acc: Dict[str, Dict[str, int]] = {}
    for row in reader:
        if split_code_label(row.get(c_sex, ""))[0] != "3":  # Persons
            continue
        if split_code_label(row.get(c_age, ""))[0] != "_T":  # All ages
            continue
        _, reg_name = split_code_label(row.get(c_reg, ""))
        key = norm_name(reg_name)
        if not key:
            continue
        ass_code, _ = split_code_label(row.get(c_ass, ""))
        val = parse_int(row.get(c_val))
        rec = acc.setdefault(key, {"need": 0, "no_need": 0, "total": 0})
        if ass_code == "1":
            rec["need"] = val
        elif ass_code == "2":
            rec["no_need"] = val
        elif ass_code == "_T":
            rec["total"] = val

    out: Dict[str, Dict[str, Any]] = {}
    for key, r in acc.items():
        stated = r["need"] + r["no_need"]
        out[key] = {
            "census_2021_available": True,
            "need_assistance_count": r["need"],
            "population_stated": stated,
            "need_assistance_pct": pct(r["need"], stated, 2),
        }
    print(f"[abs-g18] Parsed disability core-activity need for {len(out)} CEDs")
    return out


# ---------------------------------------------------------------------------
# 3. ABS SEIFA 2021 SA2 -> 150 ASGS 2025 CEDs (Population-Weighted)
# ---------------------------------------------------------------------------


def parse_abs_seifa_sa2(
    divisions: Dict[str, Dict[str, Any]],
    sa2_weights_path: Path,
    force: bool = False,
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Any]]:
    cache_path = get_cache_path("wave3_mobility", "ABS_SEIFA2021_SA2.csv")
    raw = fetch_cached_bytes(ABS_SEIFA_URL, cache_path, force=force, timeout=120, headers=SDMX_HEADERS)
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8", errors="replace")))
    fns = list(reader.fieldnames or [])
    c_sa2 = find_col(fns, "ASGS_2021")
    c_idx = find_col(fns, "SEIFAINDEXTYPE")
    c_meas = find_col(fns, "SEIFA_MEASURE")
    c_val = find_col(fns, "OBS_VALUE")

    sa2_data: Dict[str, Dict[str, float]] = {}
    for row in reader:
        sa2_code, _ = split_code_label(row.get(c_sa2, ""))
        idx_code, _ = split_code_label(row.get(c_idx, ""))
        meas_code, _ = split_code_label(row.get(c_meas, ""))
        val = parse_float(row.get(c_val))
        if not sa2_code or val is None:
            continue
        if meas_code not in ("SCORE", "URP"):
            continue
        rec = sa2_data.setdefault(sa2_code, {})
        if meas_code == "SCORE":
            rec[idx_code] = val
        elif meas_code == "URP" and "URP" not in rec:
            rec["URP"] = val

    weights = json.loads(sa2_weights_path.read_text(encoding="utf-8")).get("weights", {})

    acc: Dict[str, Dict[str, float]] = {
        k: {
            "irsad_num": 0.0, "irsad_den": 0.0,
            "irsd_num": 0.0, "irsd_den": 0.0,
            "ier_num": 0.0, "ier_den": 0.0,
            "ieo_num": 0.0, "ieo_den": 0.0,
            "sa2s_used": 0,
        }
        for k in divisions
    }

    sa2s_matched = 0
    for sa2_code, vals in sa2_data.items():
        urp = vals.get("URP", 0.0)
        if urp <= 0 or "IRSAD" not in vals:
            continue
        div_weights = weights.get(sa2_code)
        if not div_weights:
            continue
        sa2s_matched += 1
        for div_key, spatial_w in div_weights.items():
            if div_key not in acc or spatial_w <= 0:
                continue
            pw = urp * spatial_w
            a = acc[div_key]
            a["sa2s_used"] += 1
            for idx_key, num_k, den_k in (
                ("IRSAD", "irsad_num", "irsad_den"),
                ("IRSD", "irsd_num", "irsd_den"),
                ("IER", "ier_num", "ier_den"),
                ("IEO", "ieo_num", "ieo_den"),
            ):
                if idx_key in vals:
                    a[num_k] += vals[idx_key] * pw
                    a[den_k] += pw

    by_div: Dict[str, Dict[str, Any]] = {}
    irsad_list: List[Tuple[str, float]] = []
    irsd_vals: List[float] = []

    for div_key in sorted(divisions.keys()):
        a = acc[div_key]
        irsad = round(a["irsad_num"] / a["irsad_den"], 1) if a["irsad_den"] > 0 else None
        irsd = round(a["irsd_num"] / a["irsd_den"], 1) if a["irsd_den"] > 0 else None
        ier = round(a["ier_num"] / a["ier_den"], 1) if a["ier_den"] > 0 else None
        ieo = round(a["ieo_num"] / a["ieo_den"], 1) if a["ieo_den"] > 0 else None
        if irsad is not None:
            irsad_list.append((div_key, irsad))
        if irsd is not None:
            irsd_vals.append(irsd)
        by_div[div_key] = {
            "irsad_score": irsad,
            "irsd_score": irsd,
            "ier_score": ier,
            "ieo_score": ieo,
            "irsad_decile": None,
            "urp_weighted": int(round(a["irsad_den"])),
            "sa2s_used": int(a["sa2s_used"]),
        }

    # Assign national 1-10 IRSAD decile across the 150 divisions (1=most disadvantaged, 10=most advantaged)
    irsad_list.sort(key=lambda kv: kv[1])
    n_irsad = len(irsad_list)
    for rank_idx, (div_key, _) in enumerate(irsad_list):
        decile = min(10, int((rank_idx * 10) / max(1, n_irsad)) + 1)
        by_div[div_key]["irsad_decile"] = decile

    all_irsad = [v for _, v in irsad_list]
    summary = {
        "divisions_with_data": n_irsad,
        "national_irsad_mean": round(sum(all_irsad) / len(all_irsad), 1) if all_irsad else None,
        "national_irsd_mean": round(sum(irsd_vals) / len(irsd_vals), 1) if irsd_vals else None,
        "median_irsad": round(statistics.median(all_irsad), 1) if all_irsad else None,
        "median_irsd": round(statistics.median(irsd_vals), 1) if irsd_vals else None,
        "sa2s_matched": sa2s_matched,
    }
    print(f"[abs-seifa] Aggregated SEIFA 2021 onto {n_irsad}/150 divisions from {sa2s_matched} SA2s")
    return by_div, summary


# ---------------------------------------------------------------------------
# 4. DA Approval Wait Times (NSW OnlineDA Determined + Brisbane Development.i Decided)
# ---------------------------------------------------------------------------


def fetch_nsw_determined_waits(
    spatial: DivisionSpatialIndex,
    days: int = 60,
    max_pages: int = 20,
    force: bool = False,
) -> Tuple[Dict[str, List[Dict[str, Any]]], Dict[str, List[int]], str]:
    end_d = date.today()
    start_d = end_d - timedelta(days=days)
    start_s, end_s = start_d.isoformat(), end_d.isoformat()
    filters_json = json.dumps({
        "filters": {
            "ApplicationStatus": ["Determined"],
            "DeterminationDateFrom": start_s,
            "DeterminationDateTo": end_s,
        }
    })

    by_div: Dict[str, List[Dict[str, Any]]] = {}
    by_council: Dict[str, List[int]] = {}
    seen = set()
    total_reported = 0

    for page in range(1, max_pages + 1):
        cfile = get_cache_path("wave3_mobility", f"nsw_determined_{start_s}_{end_s}_p{page}.json")
        was_cached = cfile.exists() and not force
        try:
            data = fetch_cached_json(
                NSW_ONLINEDA_URL,
                cfile,
                force=force,
                max_age_seconds=86400,
                timeout=35,
                retries=3,
                headers={"PageSize": "200", "PageNumber": str(page), "filters": filters_json},
            )
        except Exception as exc:
            print(f"[nsw-waits] Warning page {page}: {exc}", file=sys.stderr)
            break

        total_reported = max(total_reported, int(data.get("TotalCount") or 0))
        apps = data.get("Application") or []
        if not apps:
            break

        for a in apps:
            if not isinstance(a, dict):
                continue
            pan = str(a.get("PlanningPortalApplicationNumber") or "").strip()
            if not pan or pan in seen:
                continue
            seen.add(pan)

            lodged_d = parse_iso_date(a.get("LodgementDate"))
            subm_d = parse_iso_date(a.get("SubmissionDate"))
            det_d = parse_iso_date(a.get("DeterminationDate"))
            if not det_d or not (lodged_d or subm_d):
                continue
            start_ref = lodged_d or subm_d
            wait_days = (det_d - start_ref).days
            # Filter out data-entry anomalies (<0 days or >5 years)
            if wait_days < 0 or wait_days > 1825:
                continue

            pre_days = None
            if subm_d and lodged_d:
                pd = (lodged_d - subm_d).days
                if 0 <= pd <= 730:
                    pre_days = pd

            loc0 = (a.get("Location") or [{}])[0]
            if not isinstance(loc0, dict):
                loc0 = {}
            lng = parse_float(loc0.get("X"))
            lat = parse_float(loc0.get("Y"))
            if lng is not None and lat is not None:
                if not (140.9 <= lng <= 153.7 and -37.6 <= lat <= -28.1):
                    lng, lat = None, None
            pc = str(loc0.get("Postcode") or "").strip()
            if not pc:
                m = POSTCODE_RE.findall(str(loc0.get("FullAddress") or ""))
                pc = m[-1] if m else ""

            council = str((a.get("Council") or {}).get("CouncilName") or "NSW Council").strip()
            by_council.setdefault(council, []).append(wait_days)

            div_key = spatial.lookup(lng, lat, postcode=pc, expected_state="New South Wales")
            if div_key:
                by_div.setdefault(div_key, []).append({
                    "wait_days": wait_days,
                    "pre_days": pre_days,
                    "council": council,
                })

        total_pages = int(data.get("TotalPages") or 1)
        if page >= total_pages:
            break
        if not was_cached:
            time.sleep(0.12)

    total_mapped = sum(len(v) for v in by_div.values())
    print(f"[nsw-waits] Analyzed {total_mapped} determined NSW DAs across {len(by_div)} divisions ({len(by_council)} councils; {total_reported} in window)")
    return by_div, by_council, f"{start_s} to {end_s}"


def fetch_brisbane_decided_waits(
    spatial: DivisionSpatialIndex,
    days: int = 90,
    max_pages: int = 5,
    force: bool = False,
) -> Tuple[Dict[str, List[Dict[str, Any]]], str]:
    end_d = date.today()
    start_d = end_d - timedelta(days=days)
    start_s, end_s = start_d.isoformat(), end_d.isoformat()
    end_ms = int(datetime(end_d.year, end_d.month, end_d.day, 23, 59, 59, tzinfo=timezone.utc).timestamp() * 1000)
    start_ms = int(datetime(start_d.year, start_d.month, start_d.day, 0, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)

    by_div: Dict[str, List[Dict[str, Any]]] = {}
    seen = set()

    for page_idx in range(max_pages):
        start_index = page_idx * 200
        cfile = get_cache_path("wave3_mobility", f"brisbane_decided_{start_s}_{end_s}_i{start_index}.json")
        if not force and is_cache_fresh(cfile, max_age_seconds=86400):
            data = json.loads(cfile.read_text(encoding="utf-8"))
        else:
            payload = {
                "Progress": "all",
                "IncludeDA": True,
                "IncludeBA": False,
                "IncludePlumb": False,
                "DateRangeField": "decided",
                "StartDateUnixEpochNumber": start_ms,
                "EndDateUnixEpochNumber": end_ms,
                "PagingStartIndex": start_index,
                "MaxRecords": 200,
                "SortField": "submitted",
                "SortAscending": False,
                "ShowCode": True,
                "ShowImpact": True,
                "ShowOther": True,
                "ShowIAGA": True,
                "ShowIAGI": True,
                "ShowNotifiableCode": True,
                "ShowReferralResponse": True,
                "ShowRequest": True,
                "IncludeAroundMe": False,
            }
            req = urllib.request.Request(
                BRISBANE_DEVI_URL,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "User-Agent": USER_AGENT,
                    "Content-Type": "application/json",
                    "X-Requested-With": "XMLHttpRequest",
                },
            )
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
                atomic_write_json(cfile, data)
                time.sleep(0.15)
            except Exception as exc:
                print(f"[brisbane-waits] Warning offset {start_index}: {exc}", file=sys.stderr)
                break

        feats = data.get("features") or []
        if not feats:
            break

        for feat in feats:
            props = feat.get("properties") or {}
            app_num = str(props.get("application_number") or "").strip()
            if not app_num or app_num in seen:
                continue
            seen.add(app_num)
            rec_d = parse_iso_date(props.get("date_received") or props.get("date_created"))
            det_d = parse_iso_date(props.get("date_determined"))
            if not rec_d or not det_d:
                continue
            wait_days = (det_d - rec_d).days
            if wait_days < 0 or wait_days > 1825:
                continue

            pt = _geom_centroid(feat.get("geometry"))
            lng, lat = pt if pt else (None, None)
            desc = str(props.get("description") or "")
            m = POSTCODE_RE.findall(desc)
            pc = m[-1] if m else ""

            div_key = spatial.lookup(lng, lat, postcode=pc, expected_state="Queensland")
            if div_key:
                by_div.setdefault(div_key, []).append({
                    "wait_days": wait_days,
                    "pre_days": None,
                    "council": "Brisbane City Council",
                })

        if len(feats) < 190:
            break

    total_mapped = sum(len(v) for v in by_div.values())
    print(f"[brisbane-waits] Analyzed {total_mapped} decided Brisbane DAs across {len(by_div)} divisions")
    return by_div, f"{start_s} to {end_s}"


# ---------------------------------------------------------------------------
# Main Build
# ---------------------------------------------------------------------------


def build_mobility_waits(force: bool = False) -> Dict[str, Any]:
    divisions = json.loads((PROCESSED_DIR / "divisions_dataset.json").read_text(encoding="utf-8")).get("divisions", {})
    electorates_gj = json.loads((PROCESSED_DIR / "electorates.geojson").read_text(encoding="utf-8"))
    sa2_weights_path = CACHE_DIR / "building_approvals" / "sa2_to_ced2025_weights.json"
    poa_weights_path = CACHE_DIR / "physical_energy" / "poa_to_ced2025_weights.json"

    commute_by_key = parse_abs_g62_commute(force=force)
    disability_by_key = parse_abs_g18_disability(force=force)
    seifa_by_key, seifa_summary = parse_abs_seifa_sa2(divisions, sa2_weights_path, force=force)

    spatial = DivisionSpatialIndex(electorates_gj, poa_weights_path)
    nsw_waits_by_div, nsw_waits_by_council, nsw_window = fetch_nsw_determined_waits(spatial, force=force)
    bris_waits_by_div, bris_window = fetch_brisbane_decided_waits(spatial, force=force)

    by_division_key: Dict[str, Dict[str, Any]] = {}

    # National aggregates
    nat_comm_travel = 0
    nat_comm_worked = 0
    nat_comm_transit = 0
    nat_comm_active = 0
    nat_comm_car = 0
    nat_comm_wfh = 0
    comm_pt_list, comm_act_list, comm_ta_list, comm_car_list, comm_wfh_list = [], [], [], [], []

    nat_dis_need = 0
    nat_dis_stated = 0
    dis_pct_list = []

    all_nsw_days: List[int] = []
    all_bris_days: List[int] = []
    da_divs_covered = 0

    for div_key in sorted(divisions.keys()):
        dmeta = divisions[div_key]
        div_name = dmeta.get("division") or div_key

        c_rec = commute_by_key.get(div_key)
        if c_rec:
            nat_comm_travel += c_rec["total_commuters"]
            nat_comm_worked += c_rec["employed_worked"]
            nat_comm_transit += c_rec["public_transit_count"]
            nat_comm_active += c_rec["active_transport_count"]
            if c_rec["public_transit_pct"] is not None:
                comm_pt_list.append(c_rec["public_transit_pct"])
            if c_rec["active_transport_pct"] is not None:
                comm_act_list.append(c_rec["active_transport_pct"])
            if c_rec["transit_and_active_pct"] is not None:
                comm_ta_list.append(c_rec["transit_and_active_pct"])
            if c_rec["car_pct"] is not None:
                comm_car_list.append(c_rec["car_pct"])
                nat_comm_car += int(round((c_rec["car_pct"] / 100.0) * c_rec["total_commuters"]))
            if c_rec["wfh_pct"] is not None:
                comm_wfh_list.append(c_rec["wfh_pct"])
                nat_comm_wfh += c_rec["employed_worked"] - c_rec["total_commuters"]
        else:
            c_rec = {
                "census_2021_available": False,
                "total_commuters": None,
                "employed_worked": None,
                "public_transit_count": None,
                "active_transport_count": None,
                "public_transit_pct": None,
                "active_transport_pct": None,
                "transit_and_active_pct": None,
                "car_pct": None,
                "wfh_pct": None,
            }

        dis_rec = disability_by_key.get(div_key)
        if dis_rec:
            nat_dis_need += dis_rec["need_assistance_count"]
            nat_dis_stated += dis_rec["population_stated"]
            if dis_rec["need_assistance_pct"] is not None:
                dis_pct_list.append(dis_rec["need_assistance_pct"])
        else:
            dis_rec = {
                "census_2021_available": False,
                "need_assistance_count": None,
                "population_stated": None,
                "need_assistance_pct": None,
            }

        seifa_rec = seifa_by_key[div_key]

        # DA wait times: NSW OnlineDA or Brisbane Development.i
        nsw_items = nsw_waits_by_div.get(div_key) or []
        bris_items = bris_waits_by_div.get(div_key) or []
        if nsw_items:
            items = nsw_items
            da_source = "NSW Planning Portal (OnlineDA Determined DAs)"
            da_window = nsw_window
            all_nsw_days.extend(x["wait_days"] for x in items)
        elif bris_items:
            items = bris_items
            da_source = "Brisbane City Council (Development.i Decided DAs)"
            da_window = bris_window
            all_bris_days.extend(x["wait_days"] for x in items)
        else:
            items = []
            da_source = None
            da_window = None

        if items:
            da_divs_covered += 1
            days_sorted = sorted(x["wait_days"] for x in items)
            pre_sorted = sorted(x["pre_days"] for x in items if x["pre_days"] is not None)
            c_map: Dict[str, List[int]] = {}
            for x in items:
                c_map.setdefault(x["council"], []).append(x["wait_days"])
            council_rows = []
            for cname, cdays in sorted(c_map.items(), key=lambda kv: -len(kv[1])):
                cdays_s = sorted(cdays)
                council_rows.append({
                    "council": cname,
                    "count": len(cdays_s),
                    "median_days": round(float(statistics.median(cdays_s)), 1),
                    "p90_days": percentile(cdays_s, 90),
                })
            da_wait_rec = {
                "available": True,
                "source": da_source,
                "window": da_window,
                "count": len(days_sorted),
                "median_days": round(float(statistics.median(days_sorted)), 1),
                "p90_days": percentile(days_sorted, 90),
                "mean_days": round(sum(days_sorted) / len(days_sorted), 1),
                "pre_lodgement_median_days": round(float(statistics.median(pre_sorted)), 1) if pre_sorted else None,
                "councils": council_rows[:6],
            }
        else:
            da_wait_rec = {
                "available": False,
                "source": None,
                "window": None,
                "count": 0,
                "median_days": None,
                "p90_days": None,
                "mean_days": None,
                "pre_lodgement_median_days": None,
                "councils": [],
            }

        by_division_key[div_key] = {
            "division": div_name,
            "ced_code": dmeta.get("ced_code"),
            "state": dmeta.get("state"),
            "commute": c_rec,
            "disability": dis_rec,
            "seifa": seifa_rec,
            "da_wait_times": da_wait_rec,
        }

    # Council leaderboard (NSW councils with >=15 determined DAs)
    council_stats = []
    for cname, cdays in nsw_waits_by_council.items():
        if len(cdays) >= 15:
            s = sorted(cdays)
            council_stats.append({
                "council": cname,
                "count": len(s),
                "median_days": round(float(statistics.median(s)), 1),
                "p90_days": percentile(s, 90),
            })
    slowest_councils = sorted(council_stats, key=lambda x: -x["median_days"])[:10]
    fastest_councils = sorted(council_stats, key=lambda x: x["median_days"])[:10]

    all_nsw_days.sort()
    all_bris_days.sort()

    output = {
        "generated_at": utc_now_iso(),
        "sources": {
            "abs_c21_g62_ced": {
                "name": "ABS Census 2021 — Method of Travel to Work (C21_G62_CED)",
                "url": ABS_G62_URL,
                "license": "CC BY 4.0 — Australian Bureau of Statistics",
            },
            "abs_c21_g18_ced": {
                "name": "ABS Census 2021 — Core Activity Need for Assistance (C21_G18_CED)",
                "url": ABS_G18_URL,
                "license": "CC BY 4.0 — Australian Bureau of Statistics",
            },
            "abs_seifa2021_sa2": {
                "name": "ABS SEIFA 2021 — Socio-Economic Indexes for Areas by SA2 (ABS_SEIFA2021_SA2)",
                "url": ABS_SEIFA_URL,
                "license": "CC BY 4.0 — Australian Bureau of Statistics",
            },
            "nsw_onlineda_determined": {
                "name": "NSW Planning Portal — OnlineDA Determined Applications",
                "url": NSW_ONLINEDA_URL,
                "license": "CC BY 4.0 — NSW Department of Planning, Housing and Infrastructure",
            },
            "brisbane_developmenti": {
                "name": "Brisbane City Council — Development.i Decided Applications",
                "url": "https://developmenti.brisbane.qld.gov.au/",
                "license": "CC BY 4.0 — Brisbane City Council",
            },
        },
        "methodology_note": (
            "Commute mode shares (C21_G62_CED) compute public transit (train/bus/tram/ferry including multi-mode "
            "transit combinations without double-counting), active transport (walked + bicycle), and car shares "
            "as a percentage of employed persons who travelled to work (`T_1 + T_2 + T_3`) so August 2021 COVID "
            "lockdowns in NSW/VIC/ACT do not distort travel mode comparisons; `wfh_pct` is computed over all "
            "employed persons who worked (`travelled + worked at home`). Disability need for assistance "
            "(C21_G18_CED) divides persons needing assistance by stated population (excluding 'Not stated'). "
            "Bullwinkel WA (created in 2024-25 redistribution) is marked `census_2021_available: false` for "
            "native-CED Census tables while receiving full population-weighted SEIFA 2021 IRSAD/IRSD scores "
            "aggregated from ABS SA2s via `sa2_to_ced2025_weights.json`. DA approval wait days measure calendar "
            "days from LodgementDate (NSW) or date_received (Brisbane) to DeterminationDate."
        ),
        "national_summary": {
            "divisions_total": len(divisions),
            "commute": {
                "divisions_with_data": len(comm_ta_list),
                "total_commuters": nat_comm_travel,
                "employed_worked": nat_comm_worked,
                "public_transit_pct": pct(nat_comm_transit, nat_comm_travel, 1),
                "active_transport_pct": pct(nat_comm_active, nat_comm_travel, 1),
                "transit_and_active_pct": pct(nat_comm_transit + nat_comm_active, nat_comm_travel, 1),
                "car_pct": pct(nat_comm_car, nat_comm_travel, 1),
                "wfh_pct": pct(nat_comm_wfh, nat_comm_worked, 1),
                "medians": {
                    "public_transit_pct": round(statistics.median(comm_pt_list), 1) if comm_pt_list else None,
                    "active_transport_pct": round(statistics.median(comm_act_list), 1) if comm_act_list else None,
                    "transit_and_active_pct": round(statistics.median(comm_ta_list), 1) if comm_ta_list else None,
                    "car_pct": round(statistics.median(comm_car_list), 1) if comm_car_list else None,
                    "wfh_pct": round(statistics.median(comm_wfh_list), 1) if comm_wfh_list else None,
                },
            },
            "disability": {
                "divisions_with_data": len(dis_pct_list),
                "need_assistance_count": nat_dis_need,
                "population_stated": nat_dis_stated,
                "need_assistance_pct": pct(nat_dis_need, nat_dis_stated, 2),
                "median_pct": round(statistics.median(dis_pct_list), 2) if dis_pct_list else None,
            },
            "seifa": seifa_summary,
        },
        "da_wait_times_summary": {
            "nsw_window": nsw_window,
            "brisbane_window": bris_window,
            "total_determined_analyzed": len(all_nsw_days) + len(all_bris_days),
            "divisions_covered": da_divs_covered,
            "nsw_count": len(all_nsw_days),
            "nsw_median_days": round(float(statistics.median(all_nsw_days)), 1) if all_nsw_days else None,
            "nsw_p90_days": percentile(all_nsw_days, 90),
            "nsw_councils_covered": len(nsw_waits_by_council),
            "brisbane_count": len(all_bris_days),
            "brisbane_median_days": round(float(statistics.median(all_bris_days)), 1) if all_bris_days else None,
            "brisbane_p90_days": percentile(all_bris_days, 90),
            "slowest_nsw_councils": slowest_councils,
            "fastest_nsw_councils": fastest_councils,
        },
        "by_division_key": by_division_key,
    }

    out_path = PROCESSED_DIR / "mobility_waits.json"
    atomic_write_json(out_path, output, indent=2)
    print(f"[done] Wrote {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")
    return output


if __name__ == "__main__":
    force_flag = "--force" in sys.argv
    build_mobility_waits(force=force_flag)
