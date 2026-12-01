#!/usr/bin/env python3
"""
Baseline Abundance — Core Electorate & Voting Records Ingestion Pipeline

Fetches primary public records from:
  1. ABS ASGS 2025 Commonwealth Electoral Divisions GeoJSON (official boundaries)
  2. OpenAustralia API (current 150 Federal Representatives)
  3. They Vote For You API (verified policy catalog & per-MP policy voting records)

Credentials are read strictly from environment variables (injected via `get_creds`):
  - OPENAUST_KEY
  - THEYVOTE_KEY
  - PLANALERT_KEY (used live by server/app.py for on-demand DA inspection)
"""

from __future__ import annotations

import concurrent.futures
import json
import os
import sys
import urllib.parse
from pathlib import Path

# Support both `python3 pipeline/fetch_all.py` and `python3 -m pipeline.fetch_all`
_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR.parent) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR.parent))

from pipeline.common import (
    CACHE_DIR,
    CONFIG_DIR,
    PROCESSED_DIR,
    atomic_write_json,
    fetch_cached_json,
    http_get_json,
    norm_name,
    utc_now_iso,
)

POLICY_LENSES_PATH = CONFIG_DIR / "policy_lenses.json"
COMPASS_PRESETS_PATH = CONFIG_DIR / "compass_presets.json"

ABS_CED_URLS = [
    "https://geo.abs.gov.au/arcgis/rest/services/ASGS2025/CED/MapServer/0/query"
    "?where=1%3D1&outFields=*&outSR=4326&geometryPrecision=5&f=geojson",
    "https://geo.abs.gov.au/arcgis/rest/services/ASGS2024/CED/MapServer/0/query"
    "?where=1%3D1&outFields=*&outSR=4326&geometryPrecision=5&f=geojson",
    "https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/CED/MapServer/0/query"
    "?where=1%3D1&outFields=*&outSR=4326&geometryPrecision=5&f=geojson",
]


def _clean_ring(coords) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for pt in coords:
        p = (round(float(pt[0]), 5), round(float(pt[1]), 5))
        if not pts or pts[-1] != p:
            pts.append(p)
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts.pop()
    return pts if len(pts) >= 3 else []


def _dp_open(pts: list[tuple[float, float]], eps_sq: float) -> list[tuple[float, float]]:
    """Iterative Douglas-Peucker polyline simplification."""
    n = len(pts)
    if n <= 2:
        return list(pts)
    keep = bytearray(n)
    keep[0] = 1
    keep[n - 1] = 1
    stack = [(0, n - 1)]
    while stack:
        s, e = stack.pop()
        if e - s <= 1:
            continue
        x1, y1 = pts[s]
        x2, y2 = pts[e]
        dx = x2 - x1
        dy = y2 - y1
        denom = dx * dx + dy * dy
        max_d2 = -1.0
        idx = -1
        for i in range(s + 1, e):
            px, py = pts[i]
            if denom == 0.0:
                d2 = (px - x1) ** 2 + (py - y1) ** 2
            else:
                t = ((px - x1) * dx + (py - y1) * dy) / denom
                if t < 0.0:
                    t = 0.0
                elif t > 1.0:
                    t = 1.0
                d2 = (px - (x1 + t * dx)) ** 2 + (py - (y1 + t * dy)) ** 2
            if d2 > max_d2:
                max_d2 = d2
                idx = i
        if max_d2 > eps_sq and idx != -1:
            keep[idx] = 1
            stack.append((s, idx))
            stack.append((idx, e))
    return [pts[i] for i in range(n) if keep[i]]


def _dp_arc(pts: tuple[tuple[float, float], ...], eps: float) -> list[tuple[float, float]]:
    eps_sq = eps * eps
    if len(pts) <= 2:
        return list(pts)
    if pts[0] == pts[-1]:
        x0, y0 = pts[0]
        far = max(
            range(1, len(pts) - 1),
            key=lambda i: (pts[i][0] - x0) ** 2 + (pts[i][1] - y0) ** 2,
        )
        return _dp_open(list(pts[: far + 1]), eps_sq)[:-1] + _dp_open(list(pts[far:]), eps_sq)
    return _dp_open(list(pts), eps_sq)


def simplify_topology_preserving(
    features: list[dict],
    eps_shared: float = 0.0006,
    eps_coast: float = 0.0025,
    min_islet_bbox_area: float = 0.00002,
) -> list[dict]:
    """Topology-preserving shared-arc simplification for GeoJSON polygon features.

    Extracts canonical shared arcs at all polygon junctions (TopoJSON-style),
    simplifies each unique arc exactly once (at high resolution `eps_shared` ~67m
    on shared borders and `eps_coast` ~275m on unshared coastlines), rounds once
    per arc to 4 decimal places, and reconstructs every feature so adjacent
    electorates share bit-for-bit identical reversed border edges (zero gaps,
    zero overlaps, zero bowtie slivers).
    """
    feat_rings: list[list[list[list[tuple[float, float]]]]] = []
    all_rings: list[list[tuple[float, float]]] = []

    for feat in features:
        geom = feat.get("geometry") or {}
        gtype = geom.get("type")
        coords = geom.get("coordinates") or []
        raw_polys = [coords] if gtype == "Polygon" else (coords if gtype == "MultiPolygon" else [])
        polys = []
        for poly in raw_polys:
            rings = []
            for r in poly:
                cr = _clean_ring(r)
                if cr:
                    rings.append(cr)
                    all_rings.append(cr)
            if rings:
                polys.append(rings)
        feat_rings.append(polys)

    # 1. Identify junction vertices (triple points, shared-border endpoints, self-touch)
    first_neighbors: dict[tuple[float, float], tuple[tuple[float, float], tuple[float, float]]] = {}
    junctions: set[tuple[float, float]] = set()
    for ring in all_rings:
        n = len(ring)
        seen_in_ring: set[tuple[float, float]] = set()
        for i, v in enumerate(ring):
            if v in seen_in_ring:
                junctions.add(v)
            else:
                seen_in_ring.add(v)
            if v in junctions:
                continue
            p = ring[i - 1]
            q = ring[(i + 1) % n]
            pair = (p, q) if p <= q else (q, p)
            prev = first_neighbors.get(v)
            if prev is None:
                first_neighbors[v] = pair
            elif prev != pair:
                junctions.add(v)

    # 2. Cut rings at junctions and deduplicate canonical arcs (orientation-invariant)
    arc_to_id: dict[tuple[tuple[float, float], ...], int] = {}
    unique_arcs: list[tuple[tuple[float, float], ...]] = []
    arc_use: dict[int, int] = {}
    ring_arc_refs: dict[int, list[tuple[int, bool]]] = {}

    def _intern_arc(pts: list[tuple[float, float]]) -> tuple[int, bool]:
        t = tuple(pts)
        tr = t[::-1]
        canon, rev = (t, False) if t <= tr else (tr, True)
        aid = arc_to_id.get(canon)
        if aid is None:
            aid = len(unique_arcs)
            arc_to_id[canon] = aid
            unique_arcs.append(canon)
        return aid, rev

    for ring in all_rings:
        ji = [i for i, v in enumerate(ring) if v in junctions]
        arcs: list[tuple[int, bool]] = []
        if not ji:
            m = min(range(len(ring)), key=lambda i: ring[i])
            arcs.append(_intern_arc(ring[m:] + ring[:m] + [ring[m]]))
        else:
            k = len(ji)
            for idx in range(k):
                a = ji[idx]
                b = ji[(idx + 1) % k]
                seg = ring[a : b + 1] if b > a else ring[a:] + ring[: b + 1]
                arcs.append(_intern_arc(seg))
        ring_arc_refs[id(ring)] = arcs
        for aid, _ in arcs:
            arc_use[aid] = arc_use.get(aid, 0) + 1

    # 3. Simplify each unique arc once & round once to 4 decimals
    simplified_arcs: list[list[tuple[float, float]]] = []
    for aid, arc in enumerate(unique_arcs):
        eps = eps_shared if arc_use[aid] >= 2 else eps_coast
        pts = _dp_arc(arc, eps)
        rc = [(round(p[0], 4), round(p[1], 4)) for p in pts]
        clean: list[tuple[float, float]] = []
        for p in rc:
            if not clean or clean[-1] != p:
                clean.append(p)
        if len(clean) < 2 and len(rc) >= 2:
            clean = [rc[0], rc[-1]]
        simplified_arcs.append(clean)

    # 4. Reconstruct polygon geometries preserving primary shapes & shared arcs
    out_features: list[dict] = []
    for feat, polys in zip(features, feat_rings):
        if not polys:
            out_features.append(feat)
            continue
        poly_areas = []
        for rings in polys:
            xs = [p[0] for p in rings[0]]
            ys = [p[1] for p in rings[0]]
            poly_areas.append((max(xs) - min(xs)) * (max(ys) - min(ys)))
        max_pi = max(range(len(polys)), key=lambda i: poly_areas[i])

        out_polys = []
        for pi, rings in enumerate(polys):
            if (
                pi != max_pi
                and poly_areas[pi] < min_islet_bbox_area
                and all(arc_use[aid] == 1 for r in rings for aid, _ in ring_arc_refs[id(r)])
            ):
                continue
            out_rings = []
            for ri, ring in enumerate(rings):
                coords: list[tuple[float, float]] = []
                for aid, rev in ring_arc_refs[id(ring)]:
                    seg = simplified_arcs[aid][::-1] if rev else simplified_arcs[aid]
                    if coords:
                        coords.extend(seg[1:] if seg and seg[0] == coords[-1] else seg)
                    else:
                        coords.extend(seg)
                clean_ring: list[tuple[float, float]] = []
                for p in coords:
                    if not clean_ring or clean_ring[-1] != p:
                        clean_ring.append(p)
                if clean_ring and clean_ring[0] != clean_ring[-1]:
                    clean_ring.append(clean_ring[0])
                if len(clean_ring) >= 4:
                    out_rings.append([[p[0], p[1]] for p in clean_ring])
                elif pi == max_pi and ri == 0:
                    fallback = [[round(p[0], 4), round(p[1], 4)] for p in ring]
                    fallback.append(fallback[0])
                    out_rings.append(fallback)
            if out_rings:
                out_polys.append(out_rings)

        geom = (
            {"type": "Polygon", "coordinates": out_polys[0]}
            if len(out_polys) == 1
            else {"type": "MultiPolygon", "coordinates": out_polys}
        )
        out_features.append({
            "type": "Feature",
            "properties": feat["properties"],
            "geometry": geom,
        })

    shared_count = sum(1 for c in arc_use.values() if c >= 2)
    print(
        f"[topology] Simplified {len(out_features)} divisions via {len(unique_arcs)} unique arcs "
        f"({shared_count} shared borders at eps={eps_shared}, coasts at eps={eps_coast})"
    )
    return out_features


def compute_geometry_centroid(geom: dict | None):
    """Compute bounding-box centroid of the largest ring in a GeoJSON Polygon/MultiPolygon."""
    if not geom:
        return None
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    rings = []
    if gtype == "Polygon" and coords:
        rings = [coords[0]]
    elif gtype == "MultiPolygon" and coords:
        rings = [poly[0] for poly in coords if poly and poly[0]]
    if not rings:
        return None

    # Pick ring with largest bounding box area (handles offshore islands cleanly)
    best_ring = max(
        rings,
        key=lambda r: (
            (max(p[0] for p in r) - min(p[0] for p in r))
            * (max(p[1] for p in r) - min(p[1] for p in r))
        ),
    )
    lons = [p[0] for p in best_ring]
    lats = [p[1] for p in best_ring]
    return {
        "lat": round((min(lats) + max(lats)) / 2.0, 4),
        "lng": round((min(lons) + max(lons)) / 2.0, 4),
        "bbox": [round(min(lons), 4), round(min(lats), 4), round(max(lons), 4), round(max(lats), 4)],
    }


def fetch_electoral_boundaries(force: bool = False) -> dict:
    cache_path = CACHE_DIR / "abs_ced_boundaries_full.geojson"
    if cache_path.exists() and not force:
        print(f"[boundaries] Using cached {cache_path}")
        return json.loads(cache_path.read_text(encoding="utf-8"))

    for url in ABS_CED_URLS:
        print(f"[boundaries] Fetching full-resolution {url.split('/query')[0]} ...")
        try:
            gj = http_get_json(url, timeout=120)
            feats = gj.get("features") or []
            if len(feats) >= 140:
                print(f"[boundaries] Got {len(feats)} features")
                atomic_write_json(cache_path, gj)
                return gj
        except Exception as exc:
            print(f"[boundaries] Warning: {exc}")
    raise RuntimeError("Could not download ABS Commonwealth Electoral Divisions GeoJSON.")


def fetch_openaustralia_reps(oa_key: str, force: bool = False) -> list:
    cache_path = CACHE_DIR / "openaustralia_reps.json"
    if cache_path.exists() and not force:
        print(f"[openaustralia] Using cached {cache_path}")
        return json.loads(cache_path.read_text(encoding="utf-8"))

    url = (
        "https://www.openaustralia.org.au/api/getRepresentatives"
        f"?key={urllib.parse.quote(oa_key)}&output=js"
    )
    print("[openaustralia] Fetching current Representatives...")
    reps = fetch_cached_json(url, cache_path, force=True, timeout=30, indent=2)
    print(f"[openaustralia] Got {len(reps)} representatives")
    return reps


def fetch_tvfy_policies(tv_key: str, force: bool = False) -> list:
    cache_path = CACHE_DIR / "tvfy_policies.json"
    if cache_path.exists() and not force:
        print(f"[tvfy] Using cached {cache_path}")
        return json.loads(cache_path.read_text(encoding="utf-8"))

    url = f"https://theyvoteforyou.org.au/api/v1/policies.json?key={urllib.parse.quote(tv_key)}"
    print("[tvfy] Fetching policy catalog...")
    policies = fetch_cached_json(url, cache_path, force=True, timeout=30, indent=2)
    print(f"[tvfy] Got {len(policies)} policies")
    return policies


def fetch_tvfy_person(person_id: str, tv_key: str, force: bool = False) -> dict:
    cache_path = CACHE_DIR / "tvfy_people" / f"{person_id}.json"
    url = f"https://theyvoteforyou.org.au/api/v1/people/{person_id}.json?key={urllib.parse.quote(tv_key)}"
    return fetch_cached_json(url, cache_path, force=force, timeout=30)


def extract_division_props(props: dict):
    """Handle slight field naming differences across ASGS2025 / ASGS2024 / ASGS2021."""
    name = (
        props.get("CED_NAME25")
        or props.get("CED_NAME24")
        or props.get("CED_NAME21")
        or props.get("ced_name_2025")
        or props.get("ced_name_2024")
        or props.get("ced_name_2021")
        or props.get("Elect_div")
        or props.get("name")
        or ""
    )
    code = (
        props.get("CED_CODE25")
        or props.get("CED_CODE24")
        or props.get("CED_CODE21")
        or props.get("ced_code_2025")
        or ""
    )
    state = (
        props.get("STE_NAME21")
        or props.get("STE_NAME25")
        or props.get("state_name_2021")
        or props.get("State")
        or ""
    )
    area_sqkm = (
        props.get("AREASQKM21")
        or props.get("AREASQKM25")
        or props.get("area_albers_sqkm")
        or None
    )
    return str(name).strip(), str(code).strip(), str(state).strip(), area_sqkm


def validate_compass_presets(lens_cfg: dict) -> None:
    """Verify compass_presets.json pillar_ids match policy_lenses.json when present."""
    if not COMPASS_PRESETS_PATH.exists():
        return
    presets_cfg = json.loads(COMPASS_PRESETS_PATH.read_text(encoding="utf-8"))
    valid_pillars = {p["id"] for p in lens_cfg.get("pillars", [])}
    for preset in presets_cfg.get("presets", []):
        unknown = [pid for pid in preset.get("pillar_ids", []) if pid not in valid_pillars]
        if unknown:
            raise ValueError(
                f"Preset '{preset.get('id')}' references unknown pillar_ids: {unknown}"
            )


def build_dataset(force: bool = False):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    oa_key = os.environ.get("OPENAUST_KEY")
    tv_key = os.environ.get("THEYVOTE_KEY")
    if not oa_key or not tv_key:
        print(
            "ERROR: OPENAUST_KEY and THEYVOTE_KEY must be set in environment (use get_creds).",
            file=sys.stderr,
        )
        sys.exit(1)

    lens_cfg = json.loads(POLICY_LENSES_PATH.read_text(encoding="utf-8"))
    validate_compass_presets(lens_cfg)

    tracked_policy_ids = {
        p["id"]
        for pillar in lens_cfg["pillars"]
        for p in pillar["policies"]
    }

    # 1. Boundaries
    raw_gj = fetch_electoral_boundaries(force=force)
    # 2. Current Representatives
    reps = fetch_openaustralia_reps(oa_key, force=force)
    # 3. TVFY Policies
    all_policies = fetch_tvfy_policies(tv_key, force=force)
    policy_lookup = {p["id"]: p for p in all_policies}

    # Enrich pillar policy metadata with exact official TVFY names & descriptions
    enriched_pillars = []
    for pillar in lens_cfg["pillars"]:
        enriched_policies = []
        for p_cfg in pillar["policies"]:
            meta = policy_lookup.get(p_cfg["id"], {})
            enriched_policies.append({
                "id": p_cfg["id"],
                "direction": p_cfg["direction"],
                "weight": p_cfg["weight"],
                "name": meta.get("name", f"Policy {p_cfg['id']}"),
                "description": meta.get("description", ""),
                "provisional": bool(meta.get("provisional", False)),
                "last_edited_at": meta.get("last_edited_at"),
                "url": f"https://theyvoteforyou.org.au/policies/{p_cfg['id']}",
            })
        enriched_pillars.append({
            **pillar,
            "policies": enriched_policies,
        })

    # 4. Fetch TVFY person voting records for all 150 reps (polite concurrency = 6)
    print(f"[tvfy] Fetching voting records for {len(reps)} representatives...")
    tvfy_by_person = {}
    errors = []

    def _fetch_one(rep):
        pid = str(rep["person_id"])
        return pid, fetch_tvfy_person(pid, tv_key, force=force)

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(_fetch_one, r) for r in reps]
        for idx, fut in enumerate(concurrent.futures.as_completed(futures), 1):
            try:
                pid, pdata = fut.result()
                tvfy_by_person[pid] = pdata
            except Exception as exc:
                errors.append(str(exc))
            if idx % 25 == 0 or idx == len(reps):
                print(f"[tvfy]   {idx}/{len(reps)} fetched ({len(errors)} errors)")

    # Index reps by normalized constituency name
    rep_by_norm = {}
    for rep in reps:
        rep_by_norm[norm_name(rep.get("constituency", ""))] = rep

    # 5. Merge boundaries + reps + voting comparisons
    cleaned_features = []
    divisions_data = {}
    unmatched_boundaries = []
    matched_norm_keys = set()

    for feat in raw_gj.get("features", []):
        props = feat.get("properties") or {}
        div_name, div_code, state_name, area_sqkm = extract_division_props(props)
        # Skip non-geographic ABS special codes
        lower_div = div_name.lower()
        if (
            not div_name
            or "no usual address" in lower_div
            or "migratory" in lower_div
            or "outside australia" in lower_div
        ):
            continue

        key = norm_name(div_name)
        rep = rep_by_norm.get(key)
        if not rep:
            unmatched_boundaries.append(div_name)

        centroid = compute_geometry_centroid(feat.get("geometry"))
        if rep:
            matched_norm_keys.add(key)
            pid = str(rep["person_id"])
            tv = tvfy_by_person.get(pid, {})
            comparisons = {}
            for pc in tv.get("policy_comparisons", []):
                pol = pc.get("policy") or {}
                pol_id = pol.get("id")
                if pol_id in tracked_policy_ids:
                    ag = pc.get("agreement")
                    try:
                        ag_val = float(ag) if ag is not None and ag != "" else None
                    except ValueError:
                        ag_val = None
                    comparisons[str(pol_id)] = {
                        "agreement": ag_val,
                        "voted": bool(pc.get("voted", False)),
                    }

            offices = [
                {
                    "position": o.get("position"),
                    "dept": o.get("dept"),
                    "from_date": o.get("from_date"),
                }
                for o in (rep.get("office") or [])
                if o.get("to_date", "9999-12-31") >= "2026-01-01"
            ]

            divisions_data[key] = {
                "key": key,
                "division": rep.get("constituency") or div_name,
                "ced_code": div_code,
                "state": state_name,
                "area_sqkm": round(float(area_sqkm), 1) if area_sqkm else None,
                "centroid": centroid,
                "representative": {
                    "person_id": pid,
                    "member_id": str(rep.get("member_id", "")),
                    "name": rep.get("full_name") or rep.get("name"),
                    "party": rep.get("party"),
                    "entered_house": rep.get("entered_house"),
                    "offices": offices,
                    "votes_attended": tv.get("votes_attended"),
                    "votes_possible": tv.get("votes_possible"),
                    "rebellions": tv.get("rebellions"),
                    "openaustralia_url": f"https://www.openaustralia.org.au/mp/?p={pid}",
                    "tvfy_url": f"https://theyvoteforyou.org.au/people/{pid}",
                },
                "policy_comparisons": comparisons,
            }
        else:
            divisions_data[key] = {
                "key": key,
                "division": div_name,
                "ced_code": div_code,
                "state": state_name,
                "area_sqkm": round(float(area_sqkm), 1) if area_sqkm else None,
                "centroid": centroid,
                "representative": None,
                "policy_comparisons": {},
            }

        cleaned_features.append({
            "type": "Feature",
            "properties": {
                "key": key,
                "division": divisions_data[key]["division"],
                "state": state_name,
                "ced_code": div_code,
            },
            "geometry": feat.get("geometry"),
        })

    unmatched_reps = [
        r.get("constituency")
        for k, r in rep_by_norm.items()
        if k not in matched_norm_keys
    ]

    print(f"[merge] Matched {len(matched_norm_keys)} / {len(reps)} divisions to ABS boundaries")
    if unmatched_boundaries:
        print(f"[merge] Unmatched boundaries ({len(unmatched_boundaries)}): {unmatched_boundaries}")
    if unmatched_reps:
        print(f"[merge] Unmatched reps ({len(unmatched_reps)}): {unmatched_reps}")

    simplified_features = simplify_topology_preserving(cleaned_features)
    out_gj = {
        "type": "FeatureCollection",
        "features": simplified_features,
    }
    gj_path = PROCESSED_DIR / "electorates.geojson"
    atomic_write_json(gj_path, out_gj)

    dataset = {
        "generated_at": utc_now_iso(),
        "sources": lens_cfg["metadata"]["sources"],
        "stats": {
            "total_divisions": len(divisions_data),
            "matched_representatives": len(matched_norm_keys),
            "total_tracked_policies": len(tracked_policy_ids),
            "tvfy_fetch_errors": len(errors),
        },
        "pillars": enriched_pillars,
        "divisions": divisions_data,
    }
    ds_path = PROCESSED_DIR / "divisions_dataset.json"
    atomic_write_json(ds_path, dataset)

    print(f"[done] Wrote {gj_path} ({gj_path.stat().st_size / 1024:.1f} KB)")
    print(f"[done] Wrote {ds_path} ({ds_path.stat().st_size / 1024:.1f} KB)")


def rebuild_geojson_only(force: bool = False) -> None:
    """Rebuild `data/processed/electorates.geojson` with topology-preserving simplification.

    Uses the full-resolution ABS ASGS 2025 CED GeoJSON (cached) and preserves division
    metadata from `data/processed/divisions_dataset.json` without needing API keys.
    """
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    raw_gj = fetch_electoral_boundaries(force=force)
    ds_path = PROCESSED_DIR / "divisions_dataset.json"
    existing_divisions = (
        json.loads(ds_path.read_text(encoding="utf-8")).get("divisions", {})
        if ds_path.exists()
        else {}
    )

    cleaned_features = []
    for feat in raw_gj.get("features", []):
        props = feat.get("properties") or {}
        div_name, div_code, state_name, _ = extract_division_props(props)
        lower_div = div_name.lower()
        if (
            not div_name
            or "no usual address" in lower_div
            or "migratory" in lower_div
            or "outside australia" in lower_div
            or not feat.get("geometry")
        ):
            continue
        key = norm_name(div_name)
        existing = existing_divisions.get(key) or {}
        cleaned_features.append({
            "type": "Feature",
            "properties": {
                "key": key,
                "division": existing.get("division") or div_name,
                "state": existing.get("state") or state_name,
                "ced_code": existing.get("ced_code") or div_code,
            },
            "geometry": feat.get("geometry"),
        })

    simplified_features = simplify_topology_preserving(cleaned_features)
    out_gj = {
        "type": "FeatureCollection",
        "features": simplified_features,
    }
    gj_path = PROCESSED_DIR / "electorates.geojson"
    atomic_write_json(gj_path, out_gj)
    print(f"[done] Rebuilt topology-preserving {gj_path} ({gj_path.stat().st_size / 1024:.1f} KB, {len(simplified_features)} divisions)")


if __name__ == "__main__":
    force_flag = "--force" in sys.argv
    if "--rebuild-geojson" in sys.argv:
        rebuild_geojson_only(force=force_flag)
    else:
        build_dataset(force=force_flag)
