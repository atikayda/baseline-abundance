#!/usr/bin/env python3
"""Ingest Clean Energy Regulator (CER) small-scale solar & battery postcode CSVs
and allocate them across all 150 ABS ASGS 2025 Commonwealth Electoral Divisions.

Sources (all keyless, CC BY 4.0):
  - Clean Energy Regulator (CER) Small-Scale Installation Postcode Data:
      * Rooftop Solar Rated Output (kW), 2001-present
      * Rooftop Solar Installation Counts, 2001-present
      * Small-Scale Battery Usable Capacity (kWh), Jul 2025-present
      * Small-Scale Battery Installation Counts, Jul 2025-present
  - ABS ASGS 2021 Postal Areas (POA) GeoJSON (`geo.abs.gov.au`) intersected
    against ABS ASGS 2025 Commonwealth Electoral Divisions (`electorates.geojson`)
    for transparent area-weighted proportional splitting of shared postcodes.

Output:
  data/processed/physical_energy.json
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    PROCESSED_DIR,
    atomic_write_json,
    fetch_cached_bytes,
    get_cache_path,
    http_get_json,
    utc_now_iso,
)

CER_URLS = {
    "solar_capacity_kw": "https://cer.gov.au/document/sgu-solar-capacity-2011-to-present-and-totals",
    "solar_installs": "https://cer.gov.au/document/sgu-solar-installations-2011-to-present-and-totals",
    "battery_capacity_kwh": "https://cer.gov.au/document/sgu-battery-capacity-2011-to-present-and-totals",
    "battery_installs": "https://cer.gov.au/document/sgu-battery-installations-2011-to-present-and-totals",
}

CER_PORTAL_URL = "https://cer.gov.au/markets/reports-and-data/small-scale-installation-postcode-data"
ABS_POA_QUERY_URL = "https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/POA/MapServer/0/query"

MONTH_MAP = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}
MONTH_COL_RE = re.compile(r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{4})\b", re.IGNORECASE)
POSTCODE_RE = re.compile(r"^\d{3,4}$")


def parse_number(raw: Optional[str]) -> float:
    if raw is None:
        return 0.0
    s = raw.strip().replace(",", "")
    if not s or s in ("-", "n/a", "N/A", "na", "NA"):
        return 0.0
    try:
        val = float(s)
        return val if math.isfinite(val) else 0.0
    except ValueError:
        return 0.0


def parse_cer_csv(raw_bytes: bytes, label: str) -> Dict[str, Any]:
    """Parse a CER monthly postcode CSV into per-postcode totals & trailing 12-month sums."""
    text = raw_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    if not rows:
        raise RuntimeError(f"Empty CER CSV for {label}")

    header = [h.strip() for h in rows[0]]
    month_cols: List[Tuple[int, int, int, str]] = []  # (year, month, col_idx, col_label)
    historic_idx: Optional[int] = None
    total_idx: Optional[int] = None

    for idx, col in enumerate(header):
        if idx == 0:
            continue
        m = MONTH_COL_RE.match(col)
        if m:
            mon = MONTH_MAP[m.group(1).lower()]
            yr = int(m.group(2))
            month_cols.append((yr, mon, idx, f"{m.group(1).title()} {yr}"))
            continue
        low = col.lower()
        if "historic" in low:
            historic_idx = idx
        elif "total" in low:
            total_idx = idx

    month_cols.sort(key=lambda x: (x[0], x[1]))
    if not month_cols:
        raise RuntimeError(f"No monthly columns detected in CER CSV {label}: {header[:6]}")

    # Parse valid postcode rows first
    parsed_rows: Dict[str, List[str]] = {}
    for row in rows[1:]:
        if not row:
            continue
        pc_raw = row[0].strip()
        if not POSTCODE_RE.match(pc_raw):
            continue
        pc = pc_raw.zfill(4)
        parsed_rows[pc] = row

    # Determine which monthly columns actually have non-zero national activity
    active_months: List[Tuple[int, int, int, str]] = []
    for yr, mon, idx, mlabel in month_cols:
        col_sum = sum(parse_number(r[idx]) for r in parsed_rows.values() if idx < len(r))
        if col_sum > 0:
            active_months.append((yr, mon, idx, mlabel))

    if not active_months:
        active_months = month_cols

    recent_12 = active_months[-12:]
    recent_indices = [x[2] for x in recent_12]
    all_month_indices = [x[2] for x in month_cols]

    by_postcode: Dict[str, Dict[str, float]] = {}
    for pc, r in parsed_rows.items():
        hist_val = parse_number(r[historic_idx]) if (historic_idx is not None and historic_idx < len(r)) else 0.0
        months_sum = sum(parse_number(r[i]) for i in all_month_indices if i < len(r))
        computed_total = hist_val + months_sum
        if total_idx is not None and total_idx < len(r):
            reported_total = parse_number(r[total_idx])
            # Prefer reported grand total when present and consistent; fallback to computed
            total_val = reported_total if reported_total > 0 else computed_total
        else:
            total_val = computed_total
        recent_12_val = sum(parse_number(r[i]) for i in recent_indices if i < len(r))
        by_postcode[pc] = {
            "total": total_val,
            "recent_12m": recent_12_val,
        }

    return {
        "by_postcode": by_postcode,
        "earliest_month": active_months[0][3],
        "latest_month": active_months[-1][3],
        "recent_12m_window": f"{recent_12[0][3]} to {recent_12[-1][3]} ({len(recent_12)} months)",
        "postcode_count": len(by_postcode),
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


def extract_polygons(geom: Dict[str, Any]) -> List[Tuple[Tuple[float, float, float, float], List[List[float]], List[List[List[float]]]]]:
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
    poa_polys: List[Tuple[Tuple[float, float, float, float], List[List[float]], List[List[List[float]]]]],
    grid_n: int = 12,
) -> List[Tuple[float, float]]:
    """Generate deterministic interior points across a POA's polygons for area-weighted splitting."""
    if not poa_polys:
        return []

    # Overall bbox
    min_x = min(bb[0] for bb, _, _ in poa_polys)
    min_y = min(bb[1] for bb, _, _ in poa_polys)
    max_x = max(bb[2] for bb, _, _ in poa_polys)
    max_y = max(bb[3] for bb, _, _ in poa_polys)

    pts: List[Tuple[float, float]] = []
    dx = (max_x - min_x) / grid_n if max_x > min_x else 0.0
    dy = (max_y - min_y) / grid_n if max_y > min_y else 0.0

    if dx > 0 and dy > 0:
        for ix in range(grid_n):
            x = min_x + (ix + 0.5) * dx
            for iy in range(grid_n):
                y = min_y + (iy + 0.5) * dy
                if point_in_geom(x, y, poa_polys):
                    pts.append((x, y))

    # If very small / narrow POA had few grid hits, sample denser around the largest ring
    if len(pts) < 6:
        largest = max(poa_polys, key=lambda p: (p[0][2] - p[0][0]) * (p[0][3] - p[0][1]))
        bb, outer, _ = largest
        cx, cy = ring_centroid(outer)
        if point_in_geom(cx, cy, poa_polys):
            pts.append((cx, cy))
        # Midpoints between centroid and ring vertices
        step = max(1, len(outer) // 16)
        for v in outer[::step]:
            mx, my = (cx + v[0]) * 0.5, (cy + v[1]) * 0.5
            if point_in_geom(mx, my, poa_polys):
                pts.append((mx, my))
        if not pts:
            # Final fallback: ring centroid (even for non-convex slivers) and bbox center
            pts.append((cx, cy))
            pts.append(((bb[0] + bb[2]) * 0.5, (bb[1] + bb[3]) * 0.5))

    return pts


def fetch_abs_poa_geojson(force: bool = False) -> Dict[str, Any]:
    """Download and cache all 2,644 ABS ASGS 2021 Postal Areas from geo.abs.gov.au."""
    cache_path = get_cache_path("physical_energy", "abs_asgs2021_poa.geojson")
    if not force and cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))

    all_features: List[Dict[str, Any]] = []
    offset = 0
    page_size = 2000
    while True:
        params = urlencode(
            {
                "where": "1=1",
                "outFields": "POA_CODE_2021,AREA_ALBERS_SQKM",
                "returnGeometry": "true",
                "maxAllowableOffset": "0.002",
                "geometryPrecision": "4",
                "outSR": "4326",
                "orderByFields": "OBJECTID ASC",
                "resultOffset": str(offset),
                "resultRecordCount": str(page_size),
                "f": "geojson",
            }
        )
        url = f"{ABS_POA_QUERY_URL}?{params}"
        print(f"Fetching ABS ASGS 2021 POA page (offset={offset})...")
        page = http_get_json(url, timeout=60, retries=3)
        feats = page.get("features") or []
        all_features.extend(feats)
        if not page.get("exceededTransferLimit") or len(feats) < page_size:
            break
        offset += len(feats)

    payload = {"type": "FeatureCollection", "features": all_features}
    atomic_write_json(cache_path, payload)
    print(f"Cached {len(all_features)} ABS ASGS 2021 POA polygons -> {cache_path}")
    return payload


def build_poa_to_ced_weights(
    electorates_geojson: Dict[str, Any],
    poa_geojson: Dict[str, Any],
    force: bool = False,
) -> Dict[str, Any]:
    """Compute area-weighted proportional split weights mapping ABS POA -> ASGS 2025 CED."""
    cache_path = get_cache_path("physical_energy", "poa_to_ced2025_weights.json")
    if not force and cache_path.exists():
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
        # Precompute a representative centroid for coastal fallback
        largest_outer = max(polys, key=lambda p: (p[0][2] - p[0][0]) * (p[0][3] - p[0][1]))[1]
        cx, cy = ring_centroid(largest_outer)
        ceds.append({"key": key, "bbox": bb, "polys": polys, "centroid": (cx, cy)})

    weights: Dict[str, Dict[str, float]] = {}
    single_count = 0
    split_count = 0
    fallback_nearest = 0
    unmatched_poas = 0

    for feat in poa_geojson.get("features", []):
        props = feat.get("properties") or {}
        poa_raw = str(props.get("poa_code_2021") or props.get("POA_CODE_2021") or "").strip()
        if not POSTCODE_RE.match(poa_raw):
            continue
        poa = poa_raw.zfill(4)
        geom = feat.get("geometry")
        if not geom:
            unmatched_poas += 1
            continue
        poa_polys = extract_polygons(geom)
        if not poa_polys:
            unmatched_poas += 1
            continue

        poa_bb = (
            min(p[0][0] for p in poa_polys),
            min(p[0][1] for p in poa_polys),
            max(p[0][2] for p in poa_polys),
            max(p[0][3] for p in poa_polys),
        )
        candidates = [c for c in ceds if bbox_intersects(poa_bb, c["bbox"])]

        hits: Dict[str, int] = {}
        if len(candidates) == 1:
            # Verify centroid or a sample point is inside, otherwise still check
            pts = sample_interior_points(poa_polys, grid_n=4)
            c0 = candidates[0]
            if any(point_in_geom(px, py, c0["polys"]) for px, py in pts):
                hits[c0["key"]] = 1
        elif len(candidates) > 1:
            pts = sample_interior_points(poa_polys, grid_n=12)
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
            weights[poa] = {k: round(v / total_hits, 6) for k, v in sorted(hits.items())}
            if len(hits) == 1:
                single_count += 1
            else:
                split_count += 1
        else:
            # Coastal/offshore island fallback: nearest CED boundary vertex within 0.35 deg
            largest_outer = max(poa_polys, key=lambda p: (p[0][2] - p[0][0]) * (p[0][3] - p[0][1]))[1]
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
                weights[poa] = {best_key: 1.0}
                fallback_nearest += 1
            else:
                unmatched_poas += 1

    result = {
        "generated_at": utc_now_iso(),
        "stats": {
            "poas_total_mapped": len(weights),
            "poas_single_division": single_count,
            "poas_split_proportionally": split_count,
            "poas_coastal_nearest_fallback": fallback_nearest,
            "poas_unmatched": unmatched_poas,
        },
        "weights": weights,
    }
    atomic_write_json(cache_path, result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest CER postcode solar & battery CSVs to 150 federal divisions.")
    parser.add_argument("--force", action="store_true", help="Re-download all upstream CER CSVs and ABS POA boundaries.")
    args = parser.parse_args()

    electorates_path = PROCESSED_DIR / "electorates.geojson"
    divisions_path = PROCESSED_DIR / "divisions_dataset.json"
    if not electorates_path.exists() or not divisions_path.exists():
        raise FileNotFoundError("Missing data/processed/electorates.geojson or divisions_dataset.json")

    electorates_geojson = json.loads(electorates_path.read_text(encoding="utf-8"))
    divisions_dataset = json.loads(divisions_path.read_text(encoding="utf-8"))
    divisions_meta = divisions_dataset.get("divisions") or {}

    # 1. Fetch & parse all 4 live CER postcode CSVs
    cer_parsed: Dict[str, Dict[str, Any]] = {}
    for key, url in CER_URLS.items():
        cpath = get_cache_path("physical_energy", f"cer_{key}.csv")
        print(f"Fetching CER {key}...")
        raw = fetch_cached_bytes(url, cpath, force=args.force, timeout=45, retries=3)
        cer_parsed[key] = parse_cer_csv(raw, key)
        print(
            f"  -> {cer_parsed[key]['postcode_count']} postcodes, "
            f"range {cer_parsed[key]['earliest_month']}..{cer_parsed[key]['latest_month']}"
        )

    # 2. Fetch ABS ASGS 2021 POA polygons & build area-weighted POA -> ASGS 2025 CED split weights
    poa_geojson = fetch_abs_poa_geojson(force=args.force)
    mapping = build_poa_to_ced_weights(electorates_geojson, poa_geojson, force=args.force)
    poa_weights: Dict[str, Dict[str, float]] = mapping["weights"]
    map_stats = mapping["stats"]
    print(f"POA -> CED2025 mapping stats: {map_stats}")

    # 3. Aggregate solar & battery metrics across all 150 divisions
    div_acc: Dict[str, Dict[str, Any]] = {}
    for div_key, meta in sorted(divisions_meta.items()):
        div_acc[div_key] = {
            "division": meta.get("division", div_key),
            "ced_code": meta.get("ced_code", ""),
            "state": meta.get("state", ""),
            "solar_kw_total": 0.0,
            "solar_installs_total": 0.0,
            "solar_recent_12m_kw": 0.0,
            "battery_kwh_total": 0.0,
            "battery_installs_total": 0.0,
            "battery_recent_12m_kwh": 0.0,
            "postcodes_set": set(),
        }

    solar_cap_pc = cer_parsed["solar_capacity_kw"]["by_postcode"]
    solar_inst_pc = cer_parsed["solar_installs"]["by_postcode"]
    batt_cap_pc = cer_parsed["battery_capacity_kwh"]["by_postcode"]
    batt_inst_pc = cer_parsed["battery_installs"]["by_postcode"]

    all_cer_postcodes = sorted(
        set(solar_cap_pc.keys())
        | set(solar_inst_pc.keys())
        | set(batt_cap_pc.keys())
        | set(batt_inst_pc.keys())
    )

    unmapped_postcodes = 0
    mapped_postcodes = 0
    raw_solar_kw_all = 0.0
    mapped_solar_kw = 0.0
    raw_batt_kwh_all = 0.0
    mapped_batt_kwh = 0.0

    for pc in all_cer_postcodes:
        s_cap = solar_cap_pc.get(pc, {"total": 0.0, "recent_12m": 0.0})
        s_inst = solar_inst_pc.get(pc, {"total": 0.0, "recent_12m": 0.0})
        b_cap = batt_cap_pc.get(pc, {"total": 0.0, "recent_12m": 0.0})
        b_inst = batt_inst_pc.get(pc, {"total": 0.0, "recent_12m": 0.0})

        raw_solar_kw_all += s_cap["total"]
        raw_batt_kwh_all += b_cap["total"]

        splits = poa_weights.get(pc)
        if not splits:
            unmapped_postcodes += 1
            continue

        mapped_postcodes += 1
        mapped_solar_kw += s_cap["total"]
        mapped_batt_kwh += b_cap["total"]

        for div_key, weight in splits.items():
            if div_key not in div_acc:
                continue
            row = div_acc[div_key]
            row["solar_kw_total"] += s_cap["total"] * weight
            row["solar_installs_total"] += s_inst["total"] * weight
            row["solar_recent_12m_kw"] += s_cap["recent_12m"] * weight
            row["battery_kwh_total"] += b_cap["total"] * weight
            row["battery_installs_total"] += b_inst["total"] * weight
            row["battery_recent_12m_kwh"] += b_cap["recent_12m"] * weight
            row["postcodes_set"].add(pc)

    by_division_key: Dict[str, Dict[str, Any]] = {}
    nat_solar_kw = 0.0
    nat_solar_inst = 0
    nat_solar_12m_kw = 0.0
    nat_batt_kwh = 0.0
    nat_batt_inst = 0
    nat_batt_12m_kwh = 0.0
    divisions_nonzero = 0

    for div_key, row in sorted(div_acc.items()):
        s_kw = round(row["solar_kw_total"], 1)
        s_inst = int(round(row["solar_installs_total"]))
        s_12m = round(row["solar_recent_12m_kw"], 1)
        b_kwh = round(row["battery_kwh_total"], 1)
        b_inst = int(round(row["battery_installs_total"]))
        b_12m = round(row["battery_recent_12m_kwh"], 1)
        pc_cnt = len(row["postcodes_set"])

        if s_kw > 0:
            divisions_nonzero += 1

        nat_solar_kw += s_kw
        nat_solar_inst += s_inst
        nat_solar_12m_kw += s_12m
        nat_batt_kwh += b_kwh
        nat_batt_inst += b_inst
        nat_batt_12m_kwh += b_12m

        by_division_key[div_key] = {
            "division": row["division"],
            "ced_code": row["ced_code"],
            "state": row["state"],
            "solar_kw_total": s_kw,
            "solar_installs_total": s_inst,
            "solar_recent_12m_kw": s_12m,
            "battery_kwh_total": b_kwh,
            "battery_installs_total": b_inst,
            "battery_recent_12m_kwh": b_12m,
            "postcodes_mapped": pc_cnt,
        }

    solar_cov_pct = round(100.0 * mapped_solar_kw / raw_solar_kw_all, 2) if raw_solar_kw_all > 0 else 0.0
    batt_cov_pct = round(100.0 * mapped_batt_kwh / raw_batt_kwh_all, 2) if raw_batt_kwh_all > 0 else 0.0

    output = {
        "generated_at": utc_now_iso(),
        "source": {
            "portal": CER_PORTAL_URL,
            "solar_capacity_csv": CER_URLS["solar_capacity_kw"],
            "solar_installations_csv": CER_URLS["solar_installs"],
            "battery_capacity_csv": CER_URLS["battery_capacity_kwh"],
            "battery_installations_csv": CER_URLS["battery_installs"],
            "postcode_geometry": "https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/POA/MapServer/0",
            "electorate_boundaries": "https://geo.abs.gov.au/arcgis/rest/services/ASGS2025/CED/MapServer",
            "solar_data_range": f"2001 to {cer_parsed['solar_capacity_kw']['latest_month']}",
            "solar_recent_12m_window": cer_parsed["solar_capacity_kw"]["recent_12m_window"],
            "battery_data_range": f"{cer_parsed['battery_capacity_kwh']['earliest_month']} to {cer_parsed['battery_capacity_kwh']['latest_month']}",
            "battery_recent_12m_window": cer_parsed["battery_capacity_kwh"]["recent_12m_window"],
        },
        "license": "CC BY 4.0 — Clean Energy Regulator",
        "methodology_note": (
            "Ingested directly from official Clean Energy Regulator (CER) monthly postcode CSVs "
            "(small-scale rooftop solar PV 2001–present and SRES small-scale battery storage Jul 2025–present). "
            "Each Australian postcode is mapped to the 150 ABS ASGS 2025 Commonwealth Electoral Divisions by "
            "intersecting official ABS ASGS 2021 Postal Area (POA) polygons against ASGS 2025 CED polygons: "
            f"{map_stats['poas_single_division']} POAs lie cleanly within a single division, "
            f"{map_stats['poas_split_proportionally']} shared POAs spanning multiple divisions are allocated "
            "proportionally by spatial area overlap (regular interior grid sampling), and "
            f"{map_stats['poas_coastal_nearest_fallback']} tiny coastal/island POAs use nearest-boundary fallback. "
            f"{mapped_postcodes} CER residential postcodes mapped directly ({solar_cov_pct}% of national solar kW, "
            f"{batt_cov_pct}% of national battery kWh); {unmapped_postcodes} non-spatial PO-box/special postcodes "
            "without ABS POA polygons are excluded from division totals rather than guessed."
        ),
        "national_totals": {
            "divisions_covered": divisions_nonzero,
            "total_divisions": len(by_division_key),
            "solar_kw_total": round(nat_solar_kw, 1),
            "solar_mw_total": round(nat_solar_kw / 1000.0, 2),
            "solar_installs_total": nat_solar_inst,
            "solar_recent_12m_kw": round(nat_solar_12m_kw, 1),
            "solar_recent_12m_mw": round(nat_solar_12m_kw / 1000.0, 2),
            "battery_kwh_total": round(nat_batt_kwh, 1),
            "battery_mwh_total": round(nat_batt_kwh / 1000.0, 2),
            "battery_installs_total": nat_batt_inst,
            "battery_recent_12m_kwh": round(nat_batt_12m_kwh, 1),
            "battery_recent_12m_mwh": round(nat_batt_12m_kwh / 1000.0, 2),
            "cer_postcodes_mapped": mapped_postcodes,
            "cer_postcodes_unmapped_nonspatial": unmapped_postcodes,
            "solar_kw_mapped_pct": solar_cov_pct,
            "battery_kwh_mapped_pct": batt_cov_pct,
            "poas_split_proportionally": map_stats["poas_split_proportionally"],
        },
        "by_division_key": by_division_key,
    }

    out_path = PROCESSED_DIR / "physical_energy.json"
    atomic_write_json(out_path, output, indent=2)
    print(f"Wrote {out_path} ({divisions_nonzero}/{len(by_division_key)} divisions with live CER data).")
    print(
        f"National mapped totals: {output['national_totals']['solar_mw_total']:,.1f} MW solar "
        f"({nat_solar_inst:,} installs, {solar_cov_pct}% of raw CER kW) | "
        f"{output['national_totals']['battery_mwh_total']:,.1f} MWh batteries "
        f"({nat_batt_inst:,} installs, {batt_cov_pct}% of raw CER kWh)."
    )


if __name__ == "__main__":
    main()
