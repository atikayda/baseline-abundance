#!/usr/bin/env python3
"""Ingest direct government Development Applications (DAs) nationwide across Australia.

Combines live, keyless, official state and major metropolitan planning/DA APIs:
  - NSW: NSW Planning Portal OnlineDA API (all 128 councils, CC BY 4.0)
  - QLD: Brisbane City Council Development.i GeoJSON API + Moreton Bay City
         Council DA Tracker API + Townsville City Council Open Data CSVs (CC BY 4.0)
  - ACT: ACTmapi Active Development Applications ArcGIS FeatureServer (CC BY 4.0)
  - SA:  PlanSA Public Notifications Summary API (statewide SA public register)
  - VIC: City of Melbourne Open Data — Building Permits & Development Activity
         Monitor (Opendatasoft v2.1, CC BY 4.0)
  - WA:  WA DPLH SLIP — Region Scheme Applications (DPLH-021, ArcGIS MapServer)
  - TAS & NT (+ regional councils): Transparently documented in state_feeds_status
    with PlanningAlerts bridging regional local governments nationwide.

Maps every DA onto Australia's 150 Commonwealth Electoral Divisions (ASGS 2025)
using exact point-in-polygon against `data/processed/electorates.geojson` with
postcode-to-division (`poa_to_ced2025_weights.json`) and coastal-centroid fallback.

Outputs:
  - Cache:  data/cache/national_das/*
  - Output: data/processed/national_direct_das.json
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    CACHE_DIR,
    PROCESSED_DIR,
    USER_AGENT,
    atomic_write_json,
    fetch_cached_bytes,
    fetch_cached_json,
    get_cache_path,
    is_cache_fresh,
    utc_now_iso,
)
from ingest_moreton_da import CATEGORY_ORDER, classify_da as _base_classify_da  # noqa: E402

NATIONAL_CACHE_DIR = get_cache_path("national_das")
ELECTORATES_GEOJSON = PROCESSED_DIR / "electorates.geojson"
POA_WEIGHTS_PATH = CACHE_DIR / "physical_energy" / "poa_to_ced2025_weights.json"
OUTPUT_PATH = PROCESSED_DIR / "national_direct_das.json"

MAX_APPS_PER_DIVISION = 40

STATE_META: Tuple[Tuple[str, str], ...] = (
    ("NSW", "New South Wales"),
    ("QLD", "Queensland"),
    ("VIC", "Victoria"),
    ("SA", "South Australia"),
    ("WA", "Western Australia"),
    ("ACT", "Australian Capital Territory"),
    ("TAS", "Tasmania"),
    ("NT", "Northern Territory"),
)
STATE_CODE_TO_NAME = dict(STATE_META)
STATE_NAME_TO_CODE = {v: k for k, v in STATE_META}

POSTCODE_4_RE = re.compile(r"\b((?:0[289]|[1-7]\d)\d{2})\b")

# Extra domain keywords complementing ingest_moreton_da.classify_da for multi-state portals
EXTRA_CATEGORY_RULES: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    (
        "Secondary / Modular Dwelling",
        (
            "secondary dwelling",
            "granny flat",
            "dual occupancy",
            "auxiliary unit",
            "modular",
            "relocatable",
            "tiny home",
            "studio dwelling",
            "secondary residence",
        ),
    ),
    (
        "Subdivision & Land Reconfig",
        (
            "subdivision",
            "reconfiguring a lot",
            "reconfigure a lot",
            "strata",
            "torrens",
            "boundary adjustment",
            "boundary realignment",
            "consolidation",
            "lease variation",
            "land division",
        ),
    ),
    (
        "Energy, Water & Infrastructure",
        (
            "solar",
            "battery",
            "wind farm",
            "renewable",
            "substation",
            "electricity",
            "electrical",
            "roadwork",
            "earthwork",
            "stormwater",
            "drainage",
            "sewer",
            "water",
            "telecommunication",
            "infrastructure",
            "public works",
            "transport",
            "bridge",
            "pipeline",
            "operational work",
            "planning control area",
        ),
    ),
    (
        "Commercial & Industrial",
        (
            "commercial",
            "industrial",
            "retail",
            "shop",
            "office",
            "warehouse",
            "fitout",
            "fit-out",
            "fit out",
            "hotel",
            "motel",
            "tourist",
            "child care",
            "childcare",
            "centre-based",
            "medical",
            "hospital",
            "food and drink",
            "restaurant",
            "cafe",
            "service station",
            "pub",
            "tavern",
            "mixed use",
            "mixed-use",
            "signage",
            "business identification",
            "car park",
            "carpark",
            "storage",
            "redevelopment scheme",
        ),
    ),
    (
        "Housing & Residential",
        (
            "dwelling",
            "residential",
            "house",
            "townhouse",
            "apartment",
            "multi-dwelling",
            "multi dwelling",
            "boarding house",
            "seniors housing",
            "retirement",
            "student accommodation",
            "alterations and additions",
            "extension",
            "shed",
            "carport",
            "garage",
            "patio",
            "pergola",
            "swimming pool",
            "pool",
            "deck",
            "verandah",
            "fence",
            "demolition",
            "single res",
            "multi unit",
            "domestic",
        ),
    ),
)


def classify_national_da(description: str, new_dwellings: Optional[int] = None) -> str:
    """Classify a DA description into one of the 6 standard civic categories."""
    cat = _base_classify_da(description)
    if cat != "Other":
        return cat
    low = " ".join((description or "").lower().split())
    for category, keywords in EXTRA_CATEGORY_RULES:
        if any(kw in low for kw in keywords):
            return category
    if new_dwellings and new_dwellings > 0:
        return "Housing & Residential"
    return "Other"


def _clean(raw: Any) -> str:
    return " ".join(str(raw or "").split())


def _safe_float(raw: Any) -> Optional[float]:
    if raw is None or raw == "":
        return None
    try:
        return float(str(raw).replace(",", "").replace("$", "").strip())
    except ValueError:
        return None


def _safe_int(raw: Any) -> Optional[int]:
    val = _safe_float(raw)
    if val is None:
        return None
    return int(round(val))


def _extract_postcode(text: str) -> str:
    matches = POSTCODE_4_RE.findall(text or "")
    return matches[-1] if matches else ""


# ---------------------------------------------------------------------------
# Pure-Python spatial division index (point-in-polygon + postcode fallback)
# ---------------------------------------------------------------------------


def _ring_bbox(ring: List[List[float]]) -> Tuple[float, float, float, float]:
    xs = [pt[0] for pt in ring]
    ys = [pt[1] for pt in ring]
    return min(xs), min(ys), max(xs), max(ys)


def _point_in_ring(lng: float, lat: float, ring: List[List[float]]) -> bool:
    inside = False
    n = len(ring)
    if n < 3:
        return False
    x1, y1 = ring[0][0], ring[0][1]
    for i in range(1, n + 1):
        x2, y2 = ring[i % n][0], ring[i % n][1]
        if ((y1 > lat) != (y2 > lat)) and (lng < (x2 - x1) * (lat - y1) / (y2 - y1 + 1e-18) + x1):
            inside = not inside
        x1, y1 = x2, y2
    return inside


def _polygon_centroid(geom: Optional[Dict[str, Any]]) -> Optional[Tuple[float, float]]:
    """Return representative (lng, lat) for a GeoJSON Point, Polygon, or MultiPolygon."""
    if not isinstance(geom, dict):
        return None
    gtype = geom.get("type")
    coords = geom.get("coordinates")
    if not coords:
        return None
    if gtype == "Point":
        if len(coords) >= 2:
            return float(coords[0]), float(coords[1])
        return None
    ring: Optional[List[List[float]]] = None
    if gtype == "Polygon" and coords and coords[0]:
        ring = coords[0]
    elif gtype == "MultiPolygon" and coords and coords[0] and coords[0][0]:
        ring = coords[0][0]
    if not ring:
        return None
    xs = [pt[0] for pt in ring]
    ys = [pt[1] for pt in ring]
    return sum(xs) / len(xs), sum(ys) / len(ys)


class DivisionSpatialIndex:
    """Fast pure-Python point-in-polygon & postcode mapper onto 150 ASGS 2025 divisions."""

    def __init__(self, geojson_path: Path, poa_weights_path: Path) -> None:
        gj = json.loads(geojson_path.read_text(encoding="utf-8"))
        self.divisions: Dict[str, Dict[str, Any]] = {}
        self.by_state: Dict[str, List[str]] = defaultdict(list)
        # list of (key, state_name, bbox, polygons)
        # where polygons is list of (poly_bbox, exterior_ring, hole_rings)
        self._geom_entries: List[Tuple[str, str, Tuple[float, float, float, float], List[Any], Tuple[float, float]]] = []

        for feat in gj.get("features", []):
            props = feat.get("properties") or {}
            key = str(props.get("key") or "").strip()
            div_name = str(props.get("division") or key).strip()
            state_name = str(props.get("state") or "").strip()
            if not key:
                continue
            self.divisions[key] = {
                "key": key,
                "division": div_name,
                "state": state_name,
                "ced_code": str(props.get("ced_code") or ""),
            }
            self.by_state[state_name].append(key)

            geom = feat.get("geometry") or {}
            gtype = geom.get("type")
            coords = geom.get("coordinates") or []
            raw_polys = [coords] if gtype == "Polygon" else (coords if gtype == "MultiPolygon" else [])
            polys = []
            minx, miny, maxx, maxy = 180.0, 90.0, -180.0, -90.0
            for poly in raw_polys:
                if not poly or not poly[0]:
                    continue
                ext = poly[0]
                holes = poly[1:] if len(poly) > 1 else []
                pb = _ring_bbox(ext)
                minx = min(minx, pb[0])
                miny = min(miny, pb[1])
                maxx = max(maxx, pb[2])
                maxy = max(maxy, pb[3])
                polys.append((pb, ext, holes))
            cx, cy = (minx + maxx) / 2.0, (miny + maxy) / 2.0
            self._geom_entries.append((key, state_name, (minx, miny, maxx, maxy), polys, (cx, cy)))

        self.poa_weights: Dict[str, Dict[str, float]] = {}
        if poa_weights_path.exists():
            raw_w = json.loads(poa_weights_path.read_text(encoding="utf-8"))
            self.poa_weights = raw_w.get("weights") or {}

    def lookup_point(self, lng: float, lat: float, expected_state: Optional[str] = None) -> Optional[str]:
        """Return division key containing (lng, lat), optionally constrained to expected_state."""
        for key, state_name, bbox, polys, _ in self._geom_entries:
            if expected_state and state_name != expected_state:
                continue
            if not (bbox[0] <= lng <= bbox[2] and bbox[1] <= lat <= bbox[3]):
                continue
            for pb, ext, holes in polys:
                if not (pb[0] <= lng <= pb[2] and pb[1] <= lat <= pb[3]):
                    continue
                if _point_in_ring(lng, lat, ext):
                    if not any(_point_in_ring(lng, lat, h) for h in holes):
                        return key
        return None

    def lookup_postcode(self, postcode: str, expected_state: Optional[str] = None) -> Optional[str]:
        """Return highest-weight division key for a 4-digit Australian postcode."""
        pc = (postcode or "").strip()
        if not pc or pc not in self.poa_weights:
            return None
        candidates = self.poa_weights[pc]
        if not candidates:
            return None
        ranked = sorted(candidates.items(), key=lambda kv: kv[1], reverse=True)
        for div_key, _weight in ranked:
            info = self.divisions.get(div_key)
            if not info:
                continue
            if expected_state and info["state"] != expected_state:
                continue
            return div_key
        return ranked[0][0] if not expected_state else None

    def resolve(
        self,
        lng: Optional[float] = None,
        lat: Optional[float] = None,
        postcode: str = "",
        expected_state: Optional[str] = None,
    ) -> Optional[str]:
        """Map a DA to a division key via point-in-polygon first, then postcode fallback."""
        if lng is not None and lat is not None:
            # Sanity-check Australian coordinate bounds
            if 110.0 <= lng <= 160.0 and -45.0 <= lat <= -9.0:
                hit = self.lookup_point(lng, lat, expected_state=expected_state)
                if hit:
                    return hit
        if postcode:
            hit = self.lookup_postcode(postcode, expected_state=expected_state)
            if hit:
                return hit
        # Coastal nearest-bbox fallback (within ~0.08 deg) if point sits slightly on shoreline/wharf
        if lng is not None and lat is not None and 110.0 <= lng <= 160.0 and -45.0 <= lat <= -9.0:
            best_key = None
            best_dist = 0.08
            for key, state_name, bbox, _, (cx, cy) in self._geom_entries:
                if expected_state and state_name != expected_state:
                    continue
                if bbox[0] - 0.08 <= lng <= bbox[2] + 0.08 and bbox[1] - 0.08 <= lat <= bbox[3] + 0.08:
                    d = ((lng - cx) ** 2 + (lat - cy) ** 2) ** 0.5
                    if best_key is None or d < best_dist:
                        best_dist = d
                        best_key = key
            if best_key:
                return best_key
        return None


# ---------------------------------------------------------------------------
# Feed 1: NSW Planning Portal OnlineDA (all 128 NSW councils)
# ---------------------------------------------------------------------------


def ingest_nsw_onlineda(days: int = 14, max_pages: int = 12, force: bool = False) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Fetch recent DAs statewide across NSW via NSW Planning Portal OnlineDA API."""
    url = "https://api.apps1.nsw.gov.au/eplanning/data/v0/OnlineDA"
    end_d = date.today()
    start_d = end_d - timedelta(days=days)
    start_s, end_s = start_d.isoformat(), end_d.isoformat()
    filters_json = json.dumps({"filters": {"LodgementDateFrom": start_s, "LodgementDateTo": end_s}})

    records: List[Dict[str, Any]] = []
    seen = set()
    total_reported = 0
    pages_fetched = 0

    for page in range(1, max_pages + 1):
        cache_file = NATIONAL_CACHE_DIR / f"nsw_onlineda_{start_s}_{end_s}_p{page}.json"
        was_cached = cache_file.exists() and not force
        try:
            data = fetch_cached_json(
                url,
                cache_file,
                force=force,
                max_age_seconds=86400,
                timeout=35,
                retries=3,
                headers={
                    "PageSize": "200",
                    "PageNumber": str(page),
                    "filters": filters_json,
                },
            )
        except Exception as exc:
            print(f"[NSW OnlineDA] Warning page {page}: {exc}", file=sys.stderr)
            break

        pages_fetched += 1
        total_reported = max(total_reported, int(data.get("TotalCount") or 0))
        apps = data.get("Application") or []
        if not apps:
            break

        for a in apps:
            if not isinstance(a, dict):
                continue
            pan = _clean(a.get("PlanningPortalApplicationNumber"))
            council_ref = _clean(a.get("CouncilApplicationNumber")) or pan
            dedupe = pan or council_ref
            if not dedupe or dedupe in seen:
                continue
            seen.add(dedupe)

            loc0 = (a.get("Location") or [{}])[0]
            if not isinstance(loc0, dict):
                loc0 = {}
            address = _clean(loc0.get("FullAddress"))
            suburb = _clean(loc0.get("Suburb")).title()
            postcode = _clean(loc0.get("Postcode")) or _extract_postcode(address)
            lng = _safe_float(loc0.get("X"))
            lat = _safe_float(loc0.get("Y"))
            # Guard against occasional malformed NSW OnlineDA coordinates when postcode is valid:
            # NSW longitudes are 140.9..153.7, latitudes -37.6..-28.1
            if lng is not None and lat is not None:
                if not (140.9 <= lng <= 153.7 and -37.6 <= lat <= -28.1):
                    lng, lat = None, None

            dev_types = [
                _clean(dt.get("DevelopmentType"))
                for dt in (a.get("DevelopmentType") or [])
                if isinstance(dt, dict) and dt.get("DevelopmentType")
            ]
            app_type = _clean(a.get("ApplicationType")) or "Development Application"
            cost_aud = _safe_float(a.get("CostOfDevelopment"))
            new_dwellings = _safe_int(a.get("NumberOfNewDwellings"))

            desc_parts = dev_types if dev_types else [app_type]
            if new_dwellings and new_dwellings > 0:
                desc_parts.append(f"{new_dwellings} new dwelling{'s' if new_dwellings != 1 else ''}")
            description = " — ".join(desc_parts)

            council_name = _clean((a.get("Council") or {}).get("CouncilName")) or "NSW Council"
            lodged = _clean(a.get("LodgementDate") or a.get("SubmissionDate"))[:10]
            status = _clean(a.get("ApplicationStatus")) or "Lodged"

            records.append(
                {
                    "council_reference": pan or council_ref,
                    "secondary_reference": council_ref if council_ref != pan else "",
                    "feed_id": "nsw_planning_portal",
                    "feed_name": "NSW Planning Portal (OnlineDA)",
                    "state_name": "New South Wales",
                    "council": council_name,
                    "address": address or f"{suburb} NSW {postcode}".strip(),
                    "suburb": suburb,
                    "postcode": postcode,
                    "lng": lng,
                    "lat": lat,
                    "description": description,
                    "lodged_date": lodged,
                    "status": status,
                    "cost_aud": round(cost_aud, 2) if cost_aud is not None else None,
                    "new_dwellings": new_dwellings,
                    "category": classify_national_da(description, new_dwellings=new_dwellings),
                    "info_url": "https://www.planningportal.nsw.gov.au/datracker",
                }
            )

        total_pages = int(data.get("TotalPages") or 1)
        if page >= total_pages:
            break
        if not was_cached:
            time.sleep(0.15)

    meta = {
        "feed_id": "nsw_planning_portal",
        "name": "NSW Planning Portal (OnlineDA — all 128 NSW councils)",
        "state": "NSW",
        "window_note": f"{start_s} to {end_s} ({days}d lodgements, {pages_fetched} pages, {total_reported} total in window)",
        "license": "CC BY 4.0 (NSW Dept. of Planning, Housing and Infrastructure)",
        "source_url": "https://www.planningportal.nsw.gov.au/datracker",
        "api_url": url,
    }
    return records, meta


# ---------------------------------------------------------------------------
# Feed 2: Brisbane City Council Development.i (QLD)
# ---------------------------------------------------------------------------


def ingest_brisbane_developmenti(days: int = 28, force: bool = False) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Fetch recent Brisbane City Council DAs directly from Development.i GeoJSON endpoint."""
    url = "https://developmenti.brisbane.qld.gov.au/Geo/GetApplicationFilterResults"
    end_d = date.today()
    start_d = end_d - timedelta(days=days)
    start_s, end_s = start_d.isoformat(), end_d.isoformat()
    cache_file = NATIONAL_CACHE_DIR / f"brisbane_devi_{start_s}_{end_s}.json"

    if not force and is_cache_fresh(cache_file, max_age_seconds=86400):
        data = json.loads(cache_file.read_text(encoding="utf-8"))
    else:
        end_ms = int(datetime(end_d.year, end_d.month, end_d.day, 23, 59, 59, tzinfo=timezone.utc).timestamp() * 1000)
        start_ms = int(datetime(start_d.year, start_d.month, start_d.day, 0, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
        payload = {
            "Progress": "all",
            "IncludeDA": True,
            "IncludeBA": False,
            "IncludePlumb": False,
            "DateRangeField": "submitted",
            "StartDateUnixEpochNumber": start_ms,
            "EndDateUnixEpochNumber": end_ms,
            "PagingStartIndex": 0,
            "MaxRecords": 500,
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
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "User-Agent": USER_AGENT,
                "Content-Type": "application/json",
                "X-Requested-With": "XMLHttpRequest",
            },
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        atomic_write_json(cache_file, data)

    records: List[Dict[str, Any]] = []
    seen = set()
    for feat in data.get("features") or []:
        props = feat.get("properties") or {}
        app_num = _clean(props.get("application_number"))
        if not app_num or app_num in seen:
            continue
        seen.add(app_num)

        pt = _polygon_centroid(feat.get("geometry"))
        lng, lat = pt if pt else (None, None)

        raw_desc = _clean(props.get("description"))
        # Brisbane description format: "<ADDRESS> - <TYPE> - <APPLICANT>"
        parts = [p.strip() for p in raw_desc.split(" - ") if p.strip()]
        address = parts[0] if parts else ""
        postcode = _extract_postcode(address)

        use1 = _clean(props.get("uselevel1")).strip("; ")
        use2 = _clean(props.get("uselevel2")).strip("; ")
        cat_desc = _clean(props.get("category_desc") or props.get("application_type"))
        desc_bits = [b for b in (cat_desc, use2 or use1) if b]
        description = " — ".join(desc_bits) if desc_bits else (parts[1] if len(parts) > 1 else raw_desc)

        lodged = _clean(props.get("date_received") or props.get("date_created"))[:10]
        status = _clean(props.get("decision_desc") or props.get("progress")) or "In Progress"

        records.append(
            {
                "council_reference": app_num,
                "feed_id": "brisbane_developmenti",
                "feed_name": "Brisbane City Council (Development.i)",
                "state_name": "Queensland",
                "council": "Brisbane City Council",
                "address": address,
                "suburb": "",
                "postcode": postcode,
                "lng": lng,
                "lat": lat,
                "description": description[:240],
                "lodged_date": lodged,
                "status": status,
                "cost_aud": None,
                "new_dwellings": None,
                "category": classify_national_da(f"{description} {use1} {use2}"),
                "info_url": f"https://developmenti.brisbane.qld.gov.au/Home/ApplicationDetail?id={app_num}&type=plan_development_apps",
            }
        )

    meta = {
        "feed_id": "brisbane_developmenti",
        "name": "Brisbane City Council (Development.i)",
        "state": "QLD",
        "window_note": f"{start_s} to {end_s} ({days}d submitted DAs)",
        "license": "Public Council Register (Brisbane City Council Development.i)",
        "source_url": "https://developmenti.brisbane.qld.gov.au/",
        "api_url": url,
    }
    return records, meta


# ---------------------------------------------------------------------------
# Feed 3: Moreton Bay City Council Public DA Tracker API (QLD)
# ---------------------------------------------------------------------------


def ingest_moreton_bay(days: int = 28, force: bool = False) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Fetch recent Moreton Bay City Council DAs directly from public API."""
    api_url = "https://api.moretonbay.qld.gov.au/mplu/da/search/advanced"
    end_d = date.today()
    start_d = end_d - timedelta(days=days)
    start_s, end_s = start_d.isoformat(), end_d.isoformat()

    params = urllib.parse.urlencode(
        {
            "searchType": "advanced",
            "propertyType": "address",
            "dateRange": "custom",
            "start": start_s,
            "end": end_s,
        }
    )
    url = f"{api_url}?{params}"
    # Reuse existing money cache if present and fresh to avoid redundant upstream fetch
    money_cache = CACHE_DIR / "money" / f"moreton_da_{start_s}_{end_s}.json"
    cache_file = NATIONAL_CACHE_DIR / f"moreton_da_{start_s}_{end_s}.json"
    if not force and not cache_file.exists() and is_cache_fresh(money_cache, max_age_seconds=86400):
        raw = json.loads(money_cache.read_text(encoding="utf-8"))
        atomic_write_json(cache_file, raw)
    else:
        raw = fetch_cached_json(
            url,
            cache_file,
            force=force,
            max_age_seconds=86400,
            timeout=45,
            headers={"Accept": "application/json"},
        )

    items = raw if isinstance(raw, list) else (raw.get("applications") or raw.get("results") or [])
    records: List[Dict[str, Any]] = []
    seen = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        app_id = item.get("applicationId")
        ref = _clean(item.get("fileId") or app_id)
        dedupe = str(app_id or ref)
        if not dedupe or dedupe in seen:
            continue
        seen.add(dedupe)

        address = _clean(item.get("primaryPropertyAddress") or item.get("siteName"))
        postcode = _extract_postcode(address)
        desc = _clean(item.get("description") or item.get("formattedTitle"))
        lodged = _clean(item.get("lodgedDate"))[:10]
        status = _clean(item.get("status") or item.get("decision")) or "Lodged"
        info_url = (
            f"https://www.moretonbay.qld.gov.au/Services/Building-Development/DA-Tracker/{app_id}"
            if app_id is not None
            else "https://www.moretonbay.qld.gov.au/Services/Building-Development/DA-Tracker"
        )
        records.append(
            {
                "council_reference": ref,
                "feed_id": "moreton_bay_da_api",
                "feed_name": "Moreton Bay City Council (DA Tracker)",
                "state_name": "Queensland",
                "council": "City of Moreton Bay",
                "address": address,
                "suburb": "",
                "postcode": postcode,
                "lng": None,
                "lat": None,
                "description": desc[:240],
                "lodged_date": lodged,
                "status": status,
                "cost_aud": None,
                "new_dwellings": None,
                "category": classify_national_da(desc),
                "info_url": info_url,
            }
        )

    meta = {
        "feed_id": "moreton_bay_da_api",
        "name": "Moreton Bay City Council (DA Tracker API)",
        "state": "QLD",
        "window_note": f"{start_s} to {end_s} ({days}d lodged DAs)",
        "license": "Public Council Register (City of Moreton Bay)",
        "source_url": "https://www.moretonbay.qld.gov.au/Services/Building-Development/DA-Tracker",
        "api_url": api_url,
    }
    return records, meta


# ---------------------------------------------------------------------------
# Feed 4: Townsville City Council Open Data CSVs (QLD — Herbert / Dawson)
# ---------------------------------------------------------------------------


def _parse_dmy_date(raw: str) -> str:
    s = _clean(raw)
    if not s:
        return ""
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(s[:10], fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return s[:10]


def ingest_townsville_csvs(force: bool = False) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Fetch recent Townsville City Council decided DAs from official data.gov.au CSVs."""
    csv_sources = (
        (
            "mcu",
            "https://data.gov.au/data/dataset/7578729b-0bd6-4a8e-97fc-2ca3450b8507/resource/f4b5c7b4-9108-43be-9a5d-77d9f7d5fc5d/download/da-material-change-of-use.csv",
        ),
        (
            "rol",
            "https://data.gov.au/data/dataset/3f1d5ee5-8cf2-4783-b816-ef0d245f0b87/resource/00cb7248-d07d-4045-8db6-6df98f22402d/download/da-reconfiguring-a-lot.csv",
        ),
        (
            "opw",
            "https://data.gov.au/data/dataset/b1fef40c-9674-404c-92c4-2b16a54ecfd3/resource/c97a7966-e9da-410f-ba8e-8e9719747803/download/da-operational-works.csv",
        ),
    )
    cutoff = (date.today() - timedelta(days=180)).isoformat()
    records: List[Dict[str, Any]] = []
    seen = set()

    for tag, url in csv_sources:
        cache_file = NATIONAL_CACHE_DIR / f"townsville_{tag}.csv"
        try:
            raw_bytes = fetch_cached_bytes(url, cache_file, force=force, max_age_seconds=86400 * 7, timeout=30)
        except Exception as exc:
            print(f"[Townsville {tag}] Warning: {exc}", file=sys.stderr)
            continue

        reader = csv.DictReader(io.TextIOWrapper(io.BytesIO(raw_bytes), encoding="utf-8-sig", errors="replace"))
        for row in reader:
            ref = _clean(row.get("Application No"))
            if not ref or ref in seen:
                continue
            decided_iso = _parse_dmy_date(row.get("Relevant Date Decided") or "")
            if not decided_iso or decided_iso < cutoff:
                continue
            seen.add(ref)

            address = _clean(row.get("Address"))
            suburb = _clean(row.get("Suburb")).title()
            postcode = _extract_postcode(address) or "4810"
            group_desc = _clean(row.get("Group Description"))
            sub_cat = _clean(row.get("Sub Category Description") or row.get("Definition To Use"))
            detail = _clean(row.get("Description"))
            description = detail or " — ".join(b for b in (group_desc, sub_cat) if b)

            records.append(
                {
                    "council_reference": ref,
                    "feed_id": "townsville_open_data",
                    "feed_name": "Townsville City Council (data.gov.au)",
                    "state_name": "Queensland",
                    "council": "Townsville City Council",
                    "address": address,
                    "suburb": suburb,
                    "postcode": postcode,
                    "lng": None,
                    "lat": None,
                    "description": description[:240],
                    "lodged_date": decided_iso,
                    "status": "Decided",
                    "cost_aud": None,
                    "new_dwellings": None,
                    "category": classify_national_da(f"{group_desc} {sub_cat} {description}"),
                    "info_url": "https://data.gov.au/data/dataset/townsville-city-council-development-applications",
                }
            )

    meta = {
        "feed_id": "townsville_open_data",
        "name": "Townsville City Council (MCU / ROL / Operational Works CSVs)",
        "state": "QLD",
        "window_note": f"Recent decided DAs since {cutoff}",
        "license": "CC BY 4.0 (Townsville City Council via data.gov.au)",
        "source_url": "https://data.gov.au/data/dataset/townsville-city-council-development-applications",
        "api_url": csv_sources[0][1],
    }
    return records, meta


# ---------------------------------------------------------------------------
# Feed 5: ACTmapi Active Development Applications (ACT — all 3 divisions)
# ---------------------------------------------------------------------------


def ingest_act_active_das(limit: int = 400, force: bool = False) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Fetch active ACT Development Applications from ACTmapi ArcGIS FeatureServer."""
    base_url = "https://services1.arcgis.com/E5n4f1VY84i0xSjy/arcgis/rest/services/ACTGOV_ACTIVE_DEVELOPMENT_APPLICATIONS/FeatureServer/0/query"
    params = urllib.parse.urlencode(
        {
            "where": "1=1",
            "outFields": "DA_NUMBER,DISTRICT,DIVISION,SECTION,BLOCK,LODGEMENT_DATE,APPLICATION_TYPE,SUBCLASS",
            "orderByFields": "LODGEMENT_DATE DESC",
            "resultRecordCount": str(limit),
            "geometryPrecision": "5",
            "f": "geojson",
        }
    )
    url = f"{base_url}?{params}"
    cache_file = NATIONAL_CACHE_DIR / f"act_active_das_{limit}.geojson"
    data = fetch_cached_json(url, cache_file, force=force, max_age_seconds=86400, timeout=45)

    records: List[Dict[str, Any]] = []
    seen = set()
    for feat in data.get("features") or []:
        props = feat.get("properties") or {}
        da_num = _clean(props.get("DA_NUMBER"))
        if not da_num or da_num in seen:
            continue
        seen.add(da_num)

        pt = _polygon_centroid(feat.get("geometry"))
        lng, lat = pt if pt else (None, None)

        suburb = _clean(props.get("DIVISION")).title()
        district = _clean(props.get("DISTRICT")).title()
        sec = props.get("SECTION")
        blk = props.get("BLOCK")
        address = f"Block {blk}, Section {sec}, {suburb} ACT" if (blk is not None and sec is not None) else f"{suburb}, {district} ACT"

        epoch_ms = props.get("LODGEMENT_DATE")
        lodged = ""
        if isinstance(epoch_ms, (int, float)) and epoch_ms > 0:
            lodged = datetime.fromtimestamp(epoch_ms / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d")

        app_type = _clean(props.get("APPLICATION_TYPE"))
        subclass = _clean(props.get("SUBCLASS")).title()
        description = f"{subclass} ({app_type})" if (subclass and app_type) else (subclass or app_type or "Development Application")

        records.append(
            {
                "council_reference": f"DA {da_num}",
                "feed_id": "actmapi_active_das",
                "feed_name": "ACT Planning (ACTmapi Active DAs)",
                "state_name": "Australian Capital Territory",
                "council": "ACT Planning Authority",
                "address": address,
                "suburb": suburb,
                "postcode": "",
                "lng": lng,
                "lat": lat,
                "description": description,
                "lodged_date": lodged,
                "status": "Active",
                "cost_aud": None,
                "new_dwellings": None,
                "category": classify_national_da(description),
                "info_url": f"https://www.planning.act.gov.au/applications-and-assessments/development-applications/browse-das/development-application-details?da-number={da_num}",
            }
        )

    meta = {
        "feed_id": "actmapi_active_das",
        "name": "ACT Government ACTmapi — Active Development Applications",
        "state": "ACT",
        "window_note": f"Latest {len(records)} active DAs territory-wide (Canberra, Bean, Fenner)",
        "license": "CC BY 4.0 (Australian Capital Territory)",
        "source_url": "https://www.planning.act.gov.au/applications-and-assessments/development-applications",
        "api_url": base_url,
    }
    return records, meta


# ---------------------------------------------------------------------------
# Feed 6: PlanSA Public Notifications Summary (SA — statewide)
# ---------------------------------------------------------------------------


def _parse_mdy_date(raw: str) -> str:
    s = _clean(raw).split(" ")[0]
    if not s:
        return ""
    for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return s[:10]


def ingest_plansa(force: bool = False) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Fetch statewide South Australian notified DAs directly from PlanSA."""
    url = "https://cdn.plan.sa.gov.au/public-notifications/getpublicnoticessummary"
    cache_file = NATIONAL_CACHE_DIR / "plansa_public_notices.json"
    items = fetch_cached_json(url, cache_file, force=force, max_age_seconds=86400, timeout=30)

    records: List[Dict[str, Any]] = []
    seen = set()
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        app_id = _clean(item.get("applicationID") or item.get("publicNotificationID"))
        if not app_id or app_id in seen:
            continue
        seen.add(app_id)

        address = _clean(item.get("propertyAddress"))
        postcode = _extract_postcode(address)
        desc = _clean(item.get("developmentDescription")) or "Notified Development Application"
        council = _clean(item.get("relevantAuthority") or item.get("locationCouncil")) or "South Australian Planning Authority"
        closing = _parse_mdy_date(item.get("closingDate") or "")
        pub_id = item.get("publicNotificationID")
        consult_url = _clean(item.get("publicConsultationUrl"))
        info_url = (
            consult_url
            if consult_url.startswith("http")
            else (
                f"https://plan.sa.gov.au/have_your_say/notified_developments/current_notified_developments/submission?id={pub_id}"
                if pub_id
                else "https://plan.sa.gov.au/have_your_say/notified_developments/current_notified_developments"
            )
        )

        records.append(
            {
                "council_reference": f"PlanSA {app_id}",
                "feed_id": "plansa_public_notifications",
                "feed_name": "PlanSA Public Register (South Australia)",
                "state_name": "South Australia",
                "council": council,
                "address": address,
                "suburb": "",
                "postcode": postcode,
                "lng": None,
                "lat": None,
                "description": desc[:240],
                "lodged_date": closing or date.today().isoformat(),
                "status": f"Public Notification (closes {closing})" if closing else "Public Notification",
                "cost_aud": None,
                "new_dwellings": None,
                "category": classify_national_da(desc),
                "info_url": info_url,
            }
        )

    meta = {
        "feed_id": "plansa_public_notifications",
        "name": "PlanSA — Statewide Current Notified Developments",
        "state": "SA",
        "window_note": f"{len(records)} active publicly notified DAs across South Australia",
        "license": "Public Statutory Register (Government of South Australia — PlanSA)",
        "source_url": "https://plan.sa.gov.au/have_your_say/notified_developments/current_notified_developments",
        "api_url": url,
    }
    return records, meta


# ---------------------------------------------------------------------------
# Feed 7: City of Melbourne Open Data (VIC — Building Permits + Dev Activity)
# ---------------------------------------------------------------------------


def ingest_melbourne_open_data(force: bool = False) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Fetch City of Melbourne recent building permits and active major developments."""
    today_s = date.today().isoformat()
    bp_url = (
        "https://data.melbourne.vic.gov.au/api/explore/v2.1/catalog/datasets/building-permits/records?"
        + urllib.parse.urlencode(
            {
                "limit": 100,
                "where": f'issue_date <= "{today_s}"',
                "order_by": "issue_date desc",
            }
        )
    )
    dam_url = (
        "https://data.melbourne.vic.gov.au/api/explore/v2.1/catalog/datasets/development-activity-monitor/records?"
        + urllib.parse.urlencode(
            {
                "limit": 100,
                "where": 'status IN ("APPLIED","APPROVED","UNDER CONSTRUCTION")',
                "order_by": "resi_dwellings desc",
            }
        )
    )

    records: List[Dict[str, Any]] = []
    seen = set()

    # 7a. Active major developments (Development Activity Monitor)
    dam_cache = NATIONAL_CACHE_DIR / "melbourne_dev_activity.json"
    try:
        dam_data = fetch_cached_json(dam_url, dam_cache, force=force, max_age_seconds=86400, timeout=30)
        for row in dam_data.get("results") or []:
            dkey = _clean(row.get("development_key") or row.get("town_planning_application"))
            if not dkey or dkey in seen:
                continue
            seen.add(dkey)

            address = _clean(row.get("street_address"))
            suburb = _clean(row.get("clue_small_area"))
            postcode = _extract_postcode(address)
            lng = _safe_float(row.get("longitude"))
            lat = _safe_float(row.get("latitude"))
            if (lng is None or lat is None) and isinstance(row.get("geopoint"), dict):
                lng = _safe_float(row["geopoint"].get("lon"))
                lat = _safe_float(row["geopoint"].get("lat"))

            dwellings = _safe_int(row.get("resi_dwellings"))
            floors = _safe_int(row.get("floors_above"))
            office = _safe_float(row.get("office_flr")) or 0.0
            retail = _safe_float(row.get("retail_flr")) or 0.0
            status = _clean(row.get("status")).title() or "Active"

            bits = []
            if floors:
                bits.append(f"{floors}-storey development")
            if dwellings and dwellings > 0:
                bits.append(f"{dwellings} residential dwellings")
            if office > 0:
                bits.append(f"{int(office):,} m² office")
            if retail > 0:
                bits.append(f"{int(retail):,} m² retail")
            desc = " — ".join(bits) if bits else f"Major development ({suburb or 'Melbourne'})"

            records.append(
                {
                    "council_reference": _clean(row.get("town_planning_application")) or dkey,
                    "feed_id": "melbourne_open_data",
                    "feed_name": "City of Melbourne (Dev Activity & Building Permits)",
                    "state_name": "Victoria",
                    "council": "City of Melbourne",
                    "address": address,
                    "suburb": suburb,
                    "postcode": postcode,
                    "lng": lng,
                    "lat": lat,
                    "description": desc,
                    "lodged_date": today_s,
                    "status": status,
                    "cost_aud": None,
                    "new_dwellings": dwellings if (dwellings and dwellings > 0) else None,
                    "category": classify_national_da(desc, new_dwellings=dwellings),
                    "info_url": "https://data.melbourne.vic.gov.au/explore/dataset/development-activity-monitor/",
                }
            )
    except Exception as exc:
        print(f"[Melbourne DAM] Warning: {exc}", file=sys.stderr)

    # 7b. Recent Building Permits
    bp_cache = NATIONAL_CACHE_DIR / f"melbourne_building_permits_{today_s}.json"
    try:
        bp_data = fetch_cached_json(bp_url, bp_cache, force=force, max_age_seconds=86400, timeout=30)
        for row in bp_data.get("results") or []:
            ref = _clean(row.get("council_ref") or row.get("permit_number"))
            if not ref or ref in seen:
                continue
            seen.add(ref)

            address = _clean(row.get("address"))
            postcode = _extract_postcode(address)
            desc = _clean(row.get("desc_of_works")) or "Building Permit"
            cost_aud = _safe_float(row.get("estimated_cost_of_works"))
            issue_date = _clean(row.get("issue_date"))[:10]
            status = _clean(row.get("permit_certificate_type")) or "Permit Issued"

            records.append(
                {
                    "council_reference": ref,
                    "feed_id": "melbourne_open_data",
                    "feed_name": "City of Melbourne (Dev Activity & Building Permits)",
                    "state_name": "Victoria",
                    "council": "City of Melbourne",
                    "address": address,
                    "suburb": "",
                    "postcode": postcode,
                    "lng": None,
                    "lat": None,
                    "description": desc[:240],
                    "lodged_date": issue_date,
                    "status": status,
                    "cost_aud": round(cost_aud, 2) if cost_aud is not None else None,
                    "new_dwellings": None,
                    "category": classify_national_da(desc),
                    "info_url": "https://data.melbourne.vic.gov.au/explore/dataset/building-permits/",
                }
            )
    except Exception as exc:
        print(f"[Melbourne BP] Warning: {exc}", file=sys.stderr)

    meta = {
        "feed_id": "melbourne_open_data",
        "name": "City of Melbourne Open Data (Development Activity Monitor & Building Permits)",
        "state": "VIC",
        "window_note": f"Active major developments + latest building permits through {today_s}",
        "license": "CC BY 4.0 (City of Melbourne)",
        "source_url": "https://data.melbourne.vic.gov.au/explore/dataset/development-activity-monitor/",
        "api_url": "https://data.melbourne.vic.gov.au/api/explore/v2.1/catalog/datasets/development-activity-monitor/records",
    }
    return records, meta


# ---------------------------------------------------------------------------
# Feed 8: WA DPLH SLIP — Region Scheme Applications (DPLH-021, WA)
# ---------------------------------------------------------------------------


def ingest_wa_slip_region_apps(force: bool = False) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Fetch Western Australia Region Scheme Planning Applications from WA SLIP."""
    base_url = "https://public-services.slip.wa.gov.au/public/rest/services/SLIP_Public_Services/Property_and_Planning/MapServer/49/query"
    params = urllib.parse.urlencode(
        {
            "where": "1=1",
            "outFields": "*",
            "resultRecordCount": "300",
            "geometryPrecision": "5",
            "f": "geojson",
        }
    )
    url = f"{base_url}?{params}"
    cache_file = NATIONAL_CACHE_DIR / "wa_slip_dplh021.geojson"
    data = fetch_cached_json(url, cache_file, force=force, max_age_seconds=86400 * 7, timeout=45)

    records: List[Dict[str, Any]] = []
    seen = set()
    for feat in data.get("features") or []:
        props = feat.get("properties") or {}
        oid = props.get("objectid") or feat.get("id")
        app_code = _clean(props.get("applicatio"))
        subtype = _clean(props.get("subtype"))
        desc_raw = _clean(props.get("descriptio"))
        ref = f"WA-{app_code}" if (app_code and app_code != "0") else f"WA-DPLH-{oid}"
        dedupe = f"{ref}-{oid}"
        if dedupe in seen:
            continue
        seen.add(dedupe)

        pt = _polygon_centroid(feat.get("geometry"))
        lng, lat = pt if pt else (None, None)

        description = f"{subtype}: {desc_raw}" if (subtype and desc_raw and subtype.lower() != desc_raw.lower()) else (desc_raw or subtype or "Region Scheme Application")

        records.append(
            {
                "council_reference": ref,
                "feed_id": "wa_slip_dplh021",
                "feed_name": "WA DPLH SLIP (Region Scheme Applications)",
                "state_name": "Western Australia",
                "council": "WA Dept. of Planning, Lands and Heritage",
                "address": desc_raw or f"{subtype} (Western Australia)",
                "suburb": "",
                "postcode": "",
                "lng": lng,
                "lat": lat,
                "description": description[:240],
                "lodged_date": date.today().isoformat(),
                "status": subtype or "Active Region Scheme Area",
                "cost_aud": None,
                "new_dwellings": None,
                "category": classify_national_da(description),
                "info_url": "https://catalogue.data.wa.gov.au/dataset/region-scheme-applications-dplh-021",
            }
        )

    meta = {
        "feed_id": "wa_slip_dplh021",
        "name": "WA DPLH SLIP — Region Scheme Applications & Planning Control Areas (DPLH-021)",
        "state": "WA",
        "window_note": f"{len(records)} active Perth/Peel/WA Region Scheme planning areas & applications",
        "license": "CC BY 4.0 (WA Dept. of Planning, Lands and Heritage — SLIP)",
        "source_url": "https://catalogue.data.wa.gov.au/dataset/region-scheme-applications-dplh-021",
        "api_url": base_url,
    }
    return records, meta


# ---------------------------------------------------------------------------
# Main orchestrator
# ---------------------------------------------------------------------------


def build_national_dataset(force: bool = False) -> Dict[str, Any]:
    """Run all live direct state/metro DA feeds and map them onto all 150 divisions."""
    spatial = DivisionSpatialIndex(ELECTORATES_GEOJSON, POA_WEIGHTS_PATH)

    feed_runners = [
        ("NSW OnlineDA", lambda: ingest_nsw_onlineda(days=14, max_pages=12, force=force)),
        ("Brisbane Development.i", lambda: ingest_brisbane_developmenti(days=28, force=force)),
        ("Moreton Bay DA API", lambda: ingest_moreton_bay(days=28, force=force)),
        ("Townsville Open Data", lambda: ingest_townsville_csvs(force=force)),
        ("ACTmapi Active DAs", lambda: ingest_act_active_das(limit=400, force=force)),
        ("PlanSA Public Register", lambda: ingest_plansa(force=force)),
        ("City of Melbourne Open Data", lambda: ingest_melbourne_open_data(force=force)),
        ("WA DPLH SLIP", lambda: ingest_wa_slip_region_apps(force=force)),
    ]

    all_records: List[Dict[str, Any]] = []
    feed_metas: List[Dict[str, Any]] = []
    feed_stats: Dict[str, Dict[str, Any]] = {}

    for label, fn in feed_runners:
        try:
            recs, meta = fn()
        except Exception as exc:
            print(f"[NationalDA] ERROR in {label}: {exc}", file=sys.stderr)
            continue
        feed_id = meta["feed_id"]
        feed_metas.append(meta)
        feed_stats[feed_id] = {
            **meta,
            "record_count": len(recs),
            "mapped_count": 0,
            "divisions_covered": set(),
        }
        all_records.extend(recs)
        print(f"[NationalDA] {label:28s}: {len(recs):4d} raw records")

    # Map every record to a division key
    div_records: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    state_records: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    unmapped_by_feed: Counter = Counter()

    for rec in all_records:
        state_name = rec["state_name"]
        state_records[state_name].append(rec)
        div_key = spatial.resolve(
            lng=rec.get("lng"),
            lat=rec.get("lat"),
            postcode=rec.get("postcode") or "",
            expected_state=state_name,
        )
        if div_key:
            # Build clean public application record (strip internal routing fields)
            clean_rec = {
                "council_reference": rec["council_reference"],
                "feed_id": rec["feed_id"],
                "feed_name": rec["feed_name"],
                "council": rec["council"],
                "address": rec["address"],
                "suburb": rec["suburb"],
                "postcode": rec["postcode"],
                "description": rec["description"],
                "lodged_date": rec["lodged_date"],
                "status": rec["status"],
                "category": rec["category"],
                "cost_aud": rec["cost_aud"],
                "new_dwellings": rec["new_dwellings"],
                "info_url": rec["info_url"],
            }
            div_records[div_key].append(clean_rec)
            fs = feed_stats[rec["feed_id"]]
            fs["mapped_count"] += 1
            fs["divisions_covered"].add(div_key)
        else:
            unmapped_by_feed[rec["feed_id"]] += 1

    # Assemble by_division_key for ALL 150 divisions
    by_division_key: Dict[str, Any] = {}
    national_cat_counts: Counter = Counter()
    divisions_with_das = 0

    for key in sorted(spatial.divisions.keys()):
        dinfo = spatial.divisions[key]
        recs = div_records.get(key, [])
        recs.sort(key=lambda r: (r.get("lodged_date") or "", r.get("council_reference") or ""), reverse=True)
        cat_counts_counter = Counter(r["category"] for r in recs)
        cat_counts = {cat: cat_counts_counter.get(cat, 0) for cat in CATEGORY_ORDER}
        for cat, cnt in cat_counts_counter.items():
            national_cat_counts[cat] += cnt

        feed_names = sorted({r["feed_name"] for r in recs})
        if recs:
            divisions_with_das += 1

        by_division_key[key] = {
            "division_key": key,
            "division": dinfo["division"],
            "state": dinfo["state"],
            "feed_names": feed_names,
            "count": len(recs),
            "shown_count": min(len(recs), MAX_APPS_PER_DIVISION),
            "category_counts": cat_counts,
            "applications": recs[:MAX_APPS_PER_DIVISION],
        }

    # Assemble by_state and state_feeds_status transparently across all 8 states/territories
    by_state: Dict[str, Any] = {}
    state_feeds_status: List[Dict[str, Any]] = []

    bridge_notes = {
        "NSW": "Statewide direct coverage across all 128 NSW councils via NSW Planning Portal OnlineDA; PlanningAlerts provides additional historical search.",
        "QLD": "Direct live feeds for Brisbane, Moreton Bay, and Townsville; regional Queensland councils (Gold Coast, Sunshine Coast, Logan, Ipswich, Cairns, etc.) bridged via cached PlanningAlerts.",
        "VIC": "Direct live feed for City of Melbourne (Development Activity Monitor & Building Permits); other Victorian councils bridged via cached PlanningAlerts.",
        "SA": "Statewide direct coverage of publicly notified developments via PlanSA Public Register; non-notified council DAs bridged via cached PlanningAlerts.",
        "WA": "Direct WA DPLH SLIP Region Scheme Applications & Planning Control Areas across metro Perth/Peel; individual local council DAs bridged via cached PlanningAlerts.",
        "ACT": "Territory-wide direct coverage across all 3 ACT divisions (Canberra, Bean, Fenner) via ACTmapi Active Development Applications.",
        "TAS": "Tasmania publishes planning zones via LISTdata ArcGIS (no unified keyless statewide DA register API); live Tasmanian council DAs bridged via cached PlanningAlerts.",
        "NT": "Northern Territory publishes water/planning datasets via data.nt.gov.au (no unified keyless territory-wide DA API); live NT council DAs bridged via cached PlanningAlerts.",
    }

    for st_code, st_name in STATE_META:
        st_divs = spatial.by_state.get(st_name, [])
        st_covered = [k for k in st_divs if by_division_key[k]["count"] > 0]
        st_recs = state_records.get(st_name, [])
        st_cat_counter = Counter(r["category"] for r in st_recs)
        st_cat_counts = {cat: st_cat_counter.get(cat, 0) for cat in CATEGORY_ORDER}

        st_feeds = []
        for fs in feed_stats.values():
            if fs["state"] == st_code:
                st_feeds.append(
                    {
                        "feed_id": fs["feed_id"],
                        "name": fs["name"],
                        "record_count": fs["record_count"],
                        "mapped_count": fs["mapped_count"],
                        "divisions_covered": len(fs["divisions_covered"]),
                        "window_note": fs["window_note"],
                        "license": fs["license"],
                        "source_url": fs["source_url"],
                        "api_url": fs["api_url"],
                    }
                )

        if st_feeds and len(st_covered) == len(st_divs) and len(st_divs) > 0:
            status_str = "live_statewide"
        elif st_feeds and len(st_covered) >= max(3, len(st_divs) // 2):
            status_str = "live_broad"
        elif st_feeds:
            status_str = "live_metro_and_regional"
        else:
            status_str = "planningalerts_bridge"

        by_state[st_name] = {
            "state_code": st_code,
            "count": len(st_recs),
            "mapped_count": sum(by_division_key[k]["count"] for k in st_divs),
            "divisions_covered": len(st_covered),
            "total_divisions": len(st_divs),
            "feed_names": [f["name"] for f in st_feeds],
            "category_counts": st_cat_counts,
        }

        state_feeds_status.append(
            {
                "state": st_code,
                "state_name": st_name,
                "status": status_str,
                "total_records": len(st_recs),
                "mapped_records": sum(by_division_key[k]["count"] for k in st_divs),
                "divisions_covered": len(st_covered),
                "total_divisions": len(st_divs),
                "feeds": st_feeds,
                "coverage_note": bridge_notes[st_code],
            }
        )

    sources = [
        {
            "id": m["feed_id"],
            "name": m["name"],
            "state": m["state"],
            "url": m["source_url"],
            "api_url": m["api_url"],
            "license": m["license"],
        }
        for m in feed_metas
    ]
    sources.append(
        {
            "id": "planningalerts_bridge",
            "name": "PlanningAlerts (OpenAustralia Foundation — regional council bridge)",
            "state": "ALL",
            "url": "https://www.planningalerts.org.au/",
            "api_url": "https://api.planningalerts.org.au/applications.json",
            "license": "CC BY 3.0 AU (OpenAustralia Foundation)",
        }
    )

    states_with_direct = [s["state"] for s in state_feeds_status if s["total_records"] > 0]
    total_mapped = sum(v["count"] for v in by_division_key.values())

    dataset = {
        "generated_at": utc_now_iso(),
        "sources": sources,
        "state_feeds_status": state_feeds_status,
        "national_summary": {
            "total_applications": len(all_records),
            "total_mapped_to_divisions": total_mapped,
            "unmapped_records": len(all_records) - total_mapped,
            "divisions_with_direct_das": divisions_with_das,
            "total_divisions": len(spatial.divisions),
            "states_with_direct_das": states_with_direct,
            "states_count": len(states_with_direct),
            "live_feed_count": len(feed_metas),
            "max_applications_per_division": MAX_APPS_PER_DIVISION,
            "category_counts": {cat: national_cat_counts.get(cat, 0) for cat in CATEGORY_ORDER},
        },
        "by_state": by_state,
        "by_division_key": by_division_key,
    }
    atomic_write_json(OUTPUT_PATH, dataset, indent=2)
    return dataset


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest direct government DA feeds nationwide across Australia.")
    parser.add_argument("--force", action="store_true", help="Ignore cached responses and re-fetch upstream APIs.")
    args = parser.parse_args()

    ds = build_national_dataset(force=args.force)
    ns = ds["national_summary"]
    print(
        f"\n[NationalDA] Wrote {OUTPUT_PATH}: "
        f"{ns['total_applications']} total apps ({ns['total_mapped_to_divisions']} mapped) across "
        f"{ns['divisions_with_direct_das']}/{ns['total_divisions']} federal divisions in "
        f"{ns['states_count']} states/territories ({', '.join(ns['states_with_direct_das'])})."
    )
    for st in ds["state_feeds_status"]:
        print(
            f"  - {st['state']:3s} ({st['status']:23s}): "
            f"{st['total_records']:4d} recs | {st['divisions_covered']:2d}/{st['total_divisions']:2d} divs"
        )


if __name__ == "__main__":
    main()
