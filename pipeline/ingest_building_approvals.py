#!/usr/bin/env python3
"""
Baseline Abundance — Direct ABS Building Approvals (BA_SA2) Ingestion Pipeline

Ingests keyless, CC BY 4.0 rolling 12-month monthly dwelling approvals across
Australia directly from the Australian Bureau of Statistics Data API (`BA_SA2`),
and maps all Statistical Area Level 2 (SA2) polygons spatially onto all 150
ABS ASGS 2025 Commonwealth Electoral Divisions (`electorates.geojson`) using
transparent area-weighted proportional splitting for shared SA2s.

Joins occupied dwelling counts from `data/processed/physical_housing.json` to
compute `approvals_per_1000_dwellings` alongside `higher_density_share_pct`.

Sources (keyless, CC BY 4.0 — Australian Bureau of Statistics):
  - ABS Data API `BA_SA2` v2.0.0:
    https://data.api.abs.gov.au/rest/data/ABS,BA_SA2,2.0.0/1.9.1.100+110+120+130+150.SA2..M?lastNObservations=12
  - ABS ASGS 2021 SA2 Geometry:
    https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/SA2/MapServer/0/query

Outputs:
  - data/processed/building_approvals.json
Cache:
  - data/cache/building_approvals/ba_sa2_new_12m.csv
  - data/cache/building_approvals/abs_asgs2021_sa2.geojson
  - data/cache/building_approvals/sa2_to_ced2025_weights.json
"""

from __future__ import annotations

import csv
import io
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlencode

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR.parent) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR.parent))

from pipeline.common import (
    PROCESSED_DIR,
    atomic_write_json,
    fetch_cached_bytes,
    get_cache_path,
    http_get_json,
    utc_now_iso,
)

# SDMX key for ABS,BA_SA2,2.0.0:
# MEASURE=1 (Number of dwelling units)
# SECTOR=9 (Total Sectors)
# WORK_TYPE=1 (New — exact breakdown across Houses 110, Townhouses 120, Apartments 130, Other Residential 150, Total Residential 100)
# BUILDING_TYPE=100+110+120+130+150
# REGION_TYPE=SA2
# REGION=(all)
# FREQ=M (Monthly)
ABS_BA_SA2_URL = (
    "https://data.api.abs.gov.au/rest/data/ABS,BA_SA2,2.0.0/"
    "1.9.1.100+110+120+130+150.SA2..M?lastNObservations=12"
)
ABS_SA2_QUERY_URL = "https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/SA2/MapServer/0/query"

SDMX_CSV_HEADERS = {
    "Accept": "application/vnd.sdmx.data+csv;labels=id",
}


# ---------------------------------------------------------------------------
# Pure-Python GeoJSON spatial geometry helpers (zero third-party dependencies)
# ---------------------------------------------------------------------------


def ring_bbox(ring: List[List[float]]) -> Tuple[float, float, float, float]:
    xs = [pt[0] for pt in ring]
    ys = [pt[1] for pt in ring]
    return (min(xs), min(ys), max(xs), max(ys))


def bbox_intersects(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> bool:
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


def point_in_ring(x: float, y: float, ring: List[List[float]]) -> bool:
    """Standard ray-casting point-in-ring test."""
    inside = False
    n = len(ring)
    if n < 3:
        return False
    x1, y1 = ring[0][0], ring[0][1]
    for i in range(1, n + 1):
        x2, y2 = ring[i % n][0], ring[i % n][1]
        if (y1 > y) != (y2 > y):
            x_intersect = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < x_intersect:
                inside = not inside
        x1, y1 = x2, y2
    return inside


def extract_polygons(
    geom: Dict[str, Any],
) -> List[Tuple[Tuple[float, float, float, float], List[List[float]], List[List[List[float]]]]]:
    """Normalize GeoJSON Polygon/MultiPolygon into list of (outer_bbox, outer_ring, holes)."""
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    polys = []
    raw_polys = [coords] if gtype == "Polygon" else (coords if gtype == "MultiPolygon" else [])
    for poly in raw_polys:
        if not poly or not poly[0]:
            continue
        outer = poly[0]
        holes = poly[1:] if len(poly) > 1 else []
        polys.append((ring_bbox(outer), outer, holes))
    return polys


def point_in_geom(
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


def ring_centroid(ring: List[List[float]]) -> Tuple[float, float]:
    """Compute polygon ring centroid (shoelace formula, falling back to mean vertex)."""
    n = len(ring)
    if n == 0:
        return (0.0, 0.0)
    area2 = 0.0
    cx = 0.0
    cy = 0.0
    for i in range(n):
        x0, y0 = ring[i][0], ring[i][1]
        x1, y1 = ring[(i + 1) % n][0], ring[(i + 1) % n][1]
        cross = x0 * y1 - x1 * y0
        area2 += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if abs(area2) > 1e-12:
        return (cx / (3.0 * area2), cy / (3.0 * area2))
    return (sum(p[0] for p in ring) / n, sum(p[1] for p in ring) / n)


def sample_interior_points(
    polys: List[Tuple[Tuple[float, float, float, float], List[List[float]], List[List[List[float]]]]],
    grid_n: int = 12,
) -> List[Tuple[float, float]]:
    """Generate deterministic interior points across an SA2 polygon for area-weighted splitting."""
    if not polys:
        return []
    min_x = min(bb[0] for bb, _, _ in polys)
    min_y = min(bb[1] for bb, _, _ in polys)
    max_x = max(bb[2] for bb, _, _ in polys)
    max_y = max(bb[3] for bb, _, _ in polys)

    pts: List[Tuple[float, float]] = []
    dx = (max_x - min_x) / grid_n if max_x > min_x else 0.0
    dy = (max_y - min_y) / grid_n if max_y > min_y else 0.0

    if dx > 0 and dy > 0:
        for ix in range(grid_n):
            x = min_x + (ix + 0.5) * dx
            for iy in range(grid_n):
                y = min_y + (iy + 0.5) * dy
                if point_in_geom(x, y, polys):
                    pts.append((x, y))

    if len(pts) < 6:
        largest = max(polys, key=lambda p: (p[0][2] - p[0][0]) * (p[0][3] - p[0][1]))
        bb, outer, _ = largest
        cx, cy = ring_centroid(outer)
        if point_in_geom(cx, cy, polys):
            pts.append((cx, cy))
        step = max(1, len(outer) // 16)
        for v in outer[::step]:
            mx, my = (cx + v[0]) * 0.5, (cy + v[1]) * 0.5
            if point_in_geom(mx, my, polys):
                pts.append((mx, my))
        if not pts:
            pts.append((cx, cy))
            pts.append(((bb[0] + bb[2]) * 0.5, (bb[1] + bb[3]) * 0.5))

    return pts


# ---------------------------------------------------------------------------
# Fetching & caching ABS BA_SA2 data + SA2 polygons
# ---------------------------------------------------------------------------


def parse_number(raw: Optional[str]) -> float:
    if raw is None:
        return 0.0
    s = raw.strip()
    if not s:
        return 0.0
    try:
        v = float(s)
        return v if math.isfinite(v) else 0.0
    except ValueError:
        return 0.0


def fetch_ba_sa2_csv(force: bool = False) -> Tuple[Dict[str, Dict[str, float]], List[str]]:
    """Fetch rolling 12-month ABS BA_SA2 CSV and aggregate totals per SA2 code."""
    cache_path = get_cache_path("building_approvals", "ba_sa2_new_12m.csv")
    print(f"[abs-ba] Loading BA_SA2 rolling 12m ({'force refresh' if force else 'cached if present'})...")
    raw = fetch_cached_bytes(
        ABS_BA_SA2_URL,
        cache_path,
        force=force,
        timeout=120,
        retries=3,
        headers=SDMX_CSV_HEADERS,
    )
    print(f"[abs-ba]   CSV size: {len(raw) / 1024:.1f} KB")
    text = raw.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    fieldnames = list(reader.fieldnames or [])

    def _col(prefix: str) -> str:
        for c in fieldnames:
            if c == prefix or c.startswith(f"{prefix}:"):
                return c
        raise KeyError(f"Column {prefix} not found in {fieldnames}")

    col_btype = _col("BUILDING_TYPE")
    col_region = _col("REGION")
    col_time = _col("TIME_PERIOD")
    col_val = _col("OBS_VALUE")

    # Collect per-SA2, per-month, per-building-type observations first so we strictly
    # take the exact national latest 12 months even if an individual SA2 had fewer rows.
    months_seen = set()
    raw_records: List[Tuple[str, str, str, float]] = []

    for row in reader:
        sa2 = (row.get(col_region) or "").split(":", 1)[0].strip()
        btype = (row.get(col_btype) or "").split(":", 1)[0].strip()
        tp = (row.get(col_time) or "").strip()
        val = parse_number(row.get(col_val))
        if not sa2 or not tp or btype not in ("100", "110", "120", "130", "150"):
            continue
        months_seen.add(tp)
        if val > 0:
            raw_records.append((sa2, btype, tp, val))

    sorted_months = sorted(months_seen)
    window_months = sorted_months[-12:]
    window_set = set(window_months)

    sa2_totals: Dict[str, Dict[str, float]] = {}
    for sa2, btype, tp, val in raw_records:
        if tp not in window_set:
            continue
        rec = sa2_totals.setdefault(
            sa2,
            {
                "total_100": 0.0,
                "houses_110": 0.0,
                "townhouses_120": 0.0,
                "apartments_130": 0.0,
                "other_res_150": 0.0,
            },
        )
        if btype == "100":
            rec["total_100"] += val
        elif btype == "110":
            rec["houses_110"] += val
        elif btype == "120":
            rec["townhouses_120"] += val
        elif btype == "130":
            rec["apartments_130"] += val
        elif btype == "150":
            rec["other_res_150"] += val

    print(
        f"[abs-ba]   Window: {window_months[0]} to {window_months[-1]} "
        f"({len(window_months)} months), {len(sa2_totals)} SA2s with approvals"
    )
    return sa2_totals, window_months


def fetch_abs_sa2_geojson(force: bool = False) -> Dict[str, Any]:
    """Download and cache ABS ASGS 2021 SA2 simplified polygons from geo.abs.gov.au."""
    cache_path = get_cache_path("building_approvals", "abs_asgs2021_sa2.geojson")
    if not force and cache_path.exists():
        print(f"[abs-sa2] Using cached {cache_path}")
        return json.loads(cache_path.read_text(encoding="utf-8"))

    all_features: List[Dict[str, Any]] = []
    offset = 0
    page_size = 2000
    while True:
        params = urlencode(
            {
                "where": "1=1",
                "outFields": "sa2_code_2021,sa2_name_2021,area_albers_sqkm",
                "returnGeometry": "true",
                "maxAllowableOffset": "0.002",
                "geometryPrecision": "4",
                "outSR": "4326",
                "orderByFields": "objectid ASC",
                "resultOffset": str(offset),
                "resultRecordCount": str(page_size),
                "f": "geojson",
            }
        )
        url = f"{ABS_SA2_QUERY_URL}?{params}"
        print(f"[abs-sa2] Fetching ASGS 2021 SA2 page (offset={offset})...")
        page = http_get_json(url, timeout=90, retries=3)
        feats = page.get("features") or []
        all_features.extend(feats)
        if not page.get("exceededTransferLimit") or len(feats) < page_size:
            break
        offset += len(feats)

    payload = {"type": "FeatureCollection", "features": all_features}
    atomic_write_json(cache_path, payload)
    print(f"[abs-sa2] Cached {len(all_features)} SA2 polygons -> {cache_path}")
    return payload


def build_sa2_to_ced_weights(
    electorates_geojson: Dict[str, Any],
    sa2_geojson: Dict[str, Any],
    force: bool = False,
) -> Dict[str, Any]:
    """Compute area-weighted proportional split weights mapping ABS SA2 -> ASGS 2025 CED."""
    cache_path = get_cache_path("building_approvals", "sa2_to_ced2025_weights.json")
    if not force and cache_path.exists():
        print(f"[spatial] Using cached SA2->CED weights: {cache_path}")
        return json.loads(cache_path.read_text(encoding="utf-8"))

    ceds = []
    for feat in electorates_geojson.get("features", []):
        props = feat.get("properties") or {}
        key = props["key"]
        polys = extract_polygons(feat["geometry"])
        if not polys:
            continue
        bb = (
            min(p[0][0] for p in polys),
            min(p[0][1] for p in polys),
            max(p[0][2] for p in polys),
            max(p[0][3] for p in polys),
        )
        ceds.append({"key": key, "bbox": bb, "polys": polys})

    weights: Dict[str, Dict[str, float]] = {}
    single_count = 0
    split_count = 0
    fallback_nearest = 0
    skipped_nonspatial = 0

    for feat in sa2_geojson.get("features", []):
        props = feat.get("properties") or {}
        sa2_code = str(props.get("sa2_code_2021") or props.get("SA2_CODE_2021") or "").strip()
        sa2_name = str(props.get("sa2_name_2021") or props.get("SA2_NAME_2021") or "").strip()
        if not sa2_code:
            continue
        geom = feat.get("geometry")
        if not geom:
            skipped_nonspatial += 1
            continue
        sa2_polys = extract_polygons(geom)
        if not sa2_polys:
            skipped_nonspatial += 1
            continue

        sa2_bb = (
            min(p[0][0] for p in sa2_polys),
            min(p[0][1] for p in sa2_polys),
            max(p[0][2] for p in sa2_polys),
            max(p[0][3] for p in sa2_polys),
        )
        candidates = [c for c in ceds if bbox_intersects(sa2_bb, c["bbox"])]

        hits: Dict[str, int] = {}
        if len(candidates) == 1:
            pts = sample_interior_points(sa2_polys, grid_n=4)
            c0 = candidates[0]
            if any(point_in_geom(px, py, c0["polys"]) for px, py in pts):
                hits[c0["key"]] = 1
        elif len(candidates) > 1:
            pts = sample_interior_points(sa2_polys, grid_n=12)
            for px, py in pts:
                for c in candidates:
                    cbb = c["bbox"]
                    if px < cbb[0] or px > cbb[2] or py < cbb[1] or py > cbb[3]:
                        continue
                    if point_in_geom(px, py, c["polys"]):
                        hits[c["key"]] = hits.get(c["key"], 0) + 1
                        break

        if hits:
            total_hits = sum(hits.values())
            weights[sa2_code] = {k: round(v / total_hits, 6) for k, v in sorted(hits.items())}
            if len(hits) == 1:
                single_count += 1
            else:
                split_count += 1
        else:
            # Coastal / small offshore island fallback: nearest CED vertex within 0.35 deg
            largest_outer = max(sa2_polys, key=lambda p: (p[0][2] - p[0][0]) * (p[0][3] - p[0][1]))[1]
            cx, cy = ring_centroid(largest_outer)
            best_key = None
            best_d2 = 0.35 * 0.35
            for c in ceds:
                cbb = c["bbox"]
                if cx < cbb[0] - 0.35 or cx > cbb[2] + 0.35 or cy < cbb[1] - 0.35 or cy > cbb[3] + 0.35:
                    continue
                for _, outer, _ in c["polys"]:
                    step = max(1, len(outer) // 40)
                    for vx, vy in outer[::step]:
                        d2 = (vx - cx) ** 2 + (vy - cy) ** 2
                        if d2 < best_d2:
                            best_d2 = d2
                            best_key = c["key"]
            if best_key:
                weights[sa2_code] = {best_key: 1.0}
                fallback_nearest += 1
            else:
                # Truly external territory outside 150 CED polygons (e.g., Norfolk/Christmas if unmatched)
                skipped_nonspatial += 1

    result = {
        "generated_at": utc_now_iso(),
        "stats": {
            "sa2s_mapped": len(weights),
            "single_division_sa2s": single_count,
            "split_proportionally_sa2s": split_count,
            "coastal_fallback_sa2s": fallback_nearest,
            "skipped_nonspatial_or_external": skipped_nonspatial,
        },
        "weights": weights,
    }
    atomic_write_json(cache_path, result)
    print(f"[spatial] SA2->CED2025 weights built: {result['stats']}")
    return result


# ---------------------------------------------------------------------------
# Main build
# ---------------------------------------------------------------------------


def build_building_approvals(force: bool = False) -> Dict[str, Any]:
    divisions_doc = json.loads((PROCESSED_DIR / "divisions_dataset.json").read_text(encoding="utf-8"))
    electorates_gj = json.loads((PROCESSED_DIR / "electorates.geojson").read_text(encoding="utf-8"))
    housing_path = PROCESSED_DIR / "physical_housing.json"
    housing_by_key = (
        json.loads(housing_path.read_text(encoding="utf-8")).get("by_division_key", {})
        if housing_path.exists()
        else {}
    )

    divisions: Dict[str, Dict[str, Any]] = divisions_doc.get("divisions", {})

    sa2_approvals, window_months = fetch_ba_sa2_csv(force=force)
    sa2_geojson = fetch_abs_sa2_geojson(force=force)
    spatial = build_sa2_to_ced_weights(electorates_gj, sa2_geojson, force=force)
    weights: Dict[str, Dict[str, float]] = spatial["weights"]

    earliest_month = window_months[0]
    latest_month = window_months[-1]
    window_label = f"{earliest_month} to {latest_month} ({len(window_months)} months)"

    # Accumulate weighted SA2 building approvals onto all 150 ASGS 2025 divisions
    acc: Dict[str, Dict[str, Any]] = {
        k: {
            "total_100": 0.0,
            "houses_110": 0.0,
            "townhouses_120": 0.0,
            "apartments_130": 0.0,
            "other_res_150": 0.0,
            "sa2s_mapped": set(),
        }
        for k in divisions
    }

    # Count all mapped SA2s per division (even those with 0 approvals in the 12m window)
    for sa2_code, div_weights in weights.items():
        for div_key, w in div_weights.items():
            if w > 0 and div_key in acc:
                acc[div_key]["sa2s_mapped"].add(sa2_code)

    raw_nat_total = 0.0
    mapped_nat_total = 0.0
    sa2s_unmapped_with_approvals = 0

    for sa2_code, vals in sa2_approvals.items():
        # Use total_100 (Total Residential); fallback to houses + other_res if 100 absent
        tot_val = vals["total_100"] if vals["total_100"] > 0 else (vals["houses_110"] + vals["other_res_150"])
        raw_nat_total += tot_val
        div_weights = weights.get(sa2_code)
        if not div_weights:
            if tot_val > 0:
                sa2s_unmapped_with_approvals += 1
            continue
        mapped_nat_total += tot_val
        for div_key, w in div_weights.items():
            if div_key not in acc or w <= 0:
                continue
            acc[div_key]["total_100"] += tot_val * w
            acc[div_key]["houses_110"] += vals["houses_110"] * w
            acc[div_key]["townhouses_120"] += vals["townhouses_120"] * w
            acc[div_key]["apartments_130"] += vals["apartments_130"] * w
            acc[div_key]["other_res_150"] += vals["other_res_150"] * w

    by_division_key: Dict[str, Dict[str, Any]] = {}
    nat_total_dwellings_2021 = 0
    nat_approved_with_2021 = 0.0
    nat_dwellings_approved = 0.0
    nat_houses_approved = 0.0
    nat_other_res_approved = 0.0
    nat_townhouses_approved = 0.0
    nat_apartments_approved = 0.0

    per_1000_vals: List[float] = []
    hd_share_vals: List[float] = []
    approved_vals: List[float] = []
    nonzero_divs = 0

    for div_key in sorted(divisions.keys()):
        dmeta = divisions[div_key]
        a = acc[div_key]
        hmeta = housing_by_key.get(div_key) or {}
        total_dwellings_2021 = hmeta.get("total_dwellings")

        total_app = a["total_100"]
        houses_app = a["houses_110"]
        other_res_app = a["other_res_150"]
        townhouses_app = a["townhouses_120"]
        apartments_app = a["apartments_130"]

        if total_app > 0:
            nonzero_divs += 1

        nat_dwellings_approved += total_app
        nat_houses_approved += houses_app
        nat_other_res_approved += other_res_app
        nat_townhouses_approved += townhouses_app
        nat_apartments_approved += apartments_app

        # Higher-density share: Other Residential (townhouses + apartments) as % of total residential
        denom_hd = total_app if total_app > 0 else (houses_app + other_res_app)
        hd_share = round(min(100.0, (other_res_app / denom_hd) * 100.0), 1) if denom_hd > 0 else 0.0

        if total_dwellings_2021 and total_dwellings_2021 > 0:
            per_1000 = round((total_app / total_dwellings_2021) * 1000.0, 2)
            per_1000_vals.append(per_1000)
            nat_total_dwellings_2021 += int(total_dwellings_2021)
            nat_approved_with_2021 += total_app
        else:
            per_1000 = None

        approved_vals.append(round(total_app, 1))
        hd_share_vals.append(hd_share)

        by_division_key[div_key] = {
            "division": dmeta.get("division") or div_key,
            "ced_code": dmeta.get("ced_code"),
            "state": dmeta.get("state"),
            "dwellings_approved_12m": int(round(total_app)),
            "houses_approved_12m": int(round(houses_app)),
            "other_residential_approved_12m": int(round(other_res_app)),
            "townhouses_approved_12m": int(round(townhouses_app)),
            "apartments_approved_12m": int(round(apartments_app)),
            "higher_density_share_pct": hd_share,
            "approvals_per_1000_dwellings": per_1000,
            "total_dwellings_2021": total_dwellings_2021,
            "sa2s_mapped": len(a["sa2s_mapped"]),
            "latest_month": latest_month,
            "window": window_label,
        }

    nat_hd_share = (
        round((nat_other_res_approved / nat_dwellings_approved) * 100.0, 1)
        if nat_dwellings_approved > 0
        else 0.0
    )
    nat_per_1000 = (
        round((nat_approved_with_2021 / nat_total_dwellings_2021) * 1000.0, 2)
        if nat_total_dwellings_2021 > 0
        else None
    )
    mapped_pct = round((mapped_nat_total / raw_nat_total) * 100.0, 2) if raw_nat_total > 0 else 0.0

    output = {
        "generated_at": utc_now_iso(),
        "source": "Australian Bureau of Statistics — Building Approvals, Australia by SA2 (ABS Data API: BA_SA2 v2.0.0)",
        "source_urls": {
            "ba_sa2_api": ABS_BA_SA2_URL,
            "sa2_geometry": ABS_SA2_QUERY_URL,
            "abs_data_api_guide": "https://www.abs.gov.au/about/data-services/application-programming-interfaces-apis/data-api-user-guide",
        },
        "license": "CC BY 4.0 — Australian Bureau of Statistics",
        "window": {
            "earliest_month": earliest_month,
            "latest_month": latest_month,
            "months_count": len(window_months),
            "label": window_label,
        },
        "methodology_note": (
            f"Ingested rolling 12-month monthly new residential dwelling approvals ({window_label}) directly from "
            "ABS Data API `BA_SA2` (MEASURE=1 Number of dwelling units, SECTOR=9 Total Sectors, WORK_TYPE=1 "
            "New, BUILDING_TYPE 100 Total Residential = 110 Houses + 150 Total Other Residential [120 Townhouses "
            "& Semi-detached + 130 Apartments]). ABS ASGS 2021 SA2 polygons (`geo.abs.gov.au`) were "
            "spatially intersected onto all 150 ASGS 2025 Commonwealth Electoral Divisions (`electorates.geojson`) "
            "using deterministic interior-grid area-weighted proportional splitting for SA2s straddling electorate "
            "boundaries. `approvals_per_1000_dwellings` divides 12-month approved dwellings by 2021 Census occupied "
            "private dwellings from `physical_housing.json` (marked `null` for Bullwinkel WA, which did not exist "
            "in the 2021 Census CED geography, while its raw 12-month approvals and higher-density share are fully "
            "computed via SA2 spatial intersection)."
        ),
        "national_totals": {
            "divisions_covered": nonzero_divs,
            "total_divisions": len(divisions),
            "dwellings_approved_12m": int(round(nat_dwellings_approved)),
            "houses_approved_12m": int(round(nat_houses_approved)),
            "other_residential_approved_12m": int(round(nat_other_res_approved)),
            "townhouses_approved_12m": int(round(nat_townhouses_approved)),
            "apartments_approved_12m": int(round(nat_apartments_approved)),
            "higher_density_share_pct": nat_hd_share,
            "approvals_per_1000_dwellings": nat_per_1000,
            "sa2s_with_approvals": len(sa2_approvals),
            "sa2s_mapped_spatial": spatial["stats"]["sa2s_mapped"],
            "sa2s_split_proportionally": spatial["stats"]["split_proportionally_sa2s"],
            "sa2s_unmapped_with_approvals": sa2s_unmapped_with_approvals,
            "dwellings_mapped_pct": mapped_pct,
            "medians": {
                "dwellings_approved_12m": int(round(statistics.median(approved_vals))) if approved_vals else None,
                "approvals_per_1000_dwellings": round(statistics.median(per_1000_vals), 2) if per_1000_vals else None,
                "higher_density_share_pct": round(statistics.median(hd_share_vals), 1) if hd_share_vals else None,
            },
        },
        "by_division_key": by_division_key,
    }

    out_path = PROCESSED_DIR / "building_approvals.json"
    atomic_write_json(out_path, output, indent=2)
    print(
        f"[done] Wrote {out_path} ({out_path.stat().st_size / 1024:.1f} KB) — "
        f"{nonzero_divs}/{len(divisions)} divisions with non-zero approvals, "
        f"{output['national_totals']['dwellings_approved_12m']:,} dwellings approved ({mapped_pct}% mapped)"
    )
    return output


if __name__ == "__main__":
    force_flag = "--force" in sys.argv
    build_building_approvals(force=force_flag)
