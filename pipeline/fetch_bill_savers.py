#!/usr/bin/env python3
"""
Everyday Household Bill-Savers Pipeline (Wave 5B) — powers /save.

Pure Python stdlib pipeline using 100% live-verified keyless official Australian APIs:
1. AER CDR Open Energy Product Reference Data (cdr.energymadeeasy.gov.au)
   Live residential electricity flat-rate & Time-of-Use / solar-sponge / EV plans grouped
   across all 13 NEM distribution zones (plus regulated-market notes for WA & NT).
2. AEMO NEMWeb Daily Wholesale Spot Prices (nemweb.com.au/Reports/Current/Daily_Reports/)
   24-hour hourly average wholesale prices ($/MWh), midday solar-sponge vs evening peak
   spreads, and negative-price hours across NSW1, QLD1, VIC1, SA1, and TAS1.
3. CDR Open Banking Product Reference Data (Big 4 + Macquarie + Up + ING + Bendigo)
   Live owner-occupier & investor variable home loan rates and personal savings rates,
   compared against RBA F6/F5 existing borrower benchmarks to quantify mortgage loyalty tax.
4. ACCC Measuring Broadband Australia Report 33 (Jun 2026 CSV on data.gov.au, CC BY 2.5 AU)
   Measured busy-hour & all-hour NBN download/upload speeds (% of plan), latency, and
   underperforming service rates by tier × ISP and by access technology.
5. Curated official federal & state concessions, energy rebates, public transport fare caps,
   and PBS 60-day dispensing / Safety Net references.

Output:
- data/processed/bill_savers.json (<400 KB, 0644)
Cache:
- data/cache/bill_savers/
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
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    PROCESSED_DIR,
    atomic_write_json,
    fetch_cached_bytes,
    get_cache_path,
    utc_now_iso,
)

UA = "OpenAbundanceAU/1.0 (+https://openabundance.au; public-interest civic data)"

# ---------------------------------------------------------------------------
# Upstream constants
# ---------------------------------------------------------------------------

EME_BRANDS = [
    ("agl", "AGL"),
    ("origin", "Origin Energy"),
    ("red-energy", "Red Energy"),
    ("energyaustralia", "EnergyAustralia"),
    ("alinta", "Alinta Energy"),
    ("ovo-energy", "OVO Energy"),
    ("aurora", "Aurora Energy"),
    ("actewagl", "ActewAGL"),
]

# Canonical distributor metadata (13 NEM distributors + WA/NT regulated)
DISTRIBUTOR_META = {
    "energex": {"label": "Energex (SE QLD)", "state": "QLD", "nem_region": "QLD1", "market_type": "cdr_competitive"},
    "ergon": {"label": "Ergon Energy (Regional QLD)", "state": "QLD", "nem_region": "QLD1", "market_type": "regulated"},
    "ausgrid": {"label": "Ausgrid (Sydney, Hunter & Central Coast)", "state": "NSW", "nem_region": "NSW1", "market_type": "cdr_competitive"},
    "endeavour": {"label": "Endeavour Energy (W Sydney & Illawarra)", "state": "NSW", "nem_region": "NSW1", "market_type": "cdr_competitive"},
    "essential": {"label": "Essential Energy (Regional NSW)", "state": "NSW", "nem_region": "NSW1", "market_type": "cdr_competitive"},
    "citipower": {"label": "CitiPower (Inner Melbourne)", "state": "VIC", "nem_region": "VIC1", "market_type": "cdr_competitive"},
    "powercor": {"label": "Powercor (Western Victoria)", "state": "VIC", "nem_region": "VIC1", "market_type": "cdr_competitive"},
    "united": {"label": "United Energy (SE Melbourne & Mornington)", "state": "VIC", "nem_region": "VIC1", "market_type": "cdr_competitive"},
    "jemena": {"label": "Jemena (NW Melbourne)", "state": "VIC", "nem_region": "VIC1", "market_type": "cdr_competitive"},
    "ausnet": {"label": "AusNet Services (Eastern Victoria)", "state": "VIC", "nem_region": "VIC1", "market_type": "cdr_competitive"},
    "sapn": {"label": "SA Power Networks (South Australia)", "state": "SA", "nem_region": "SA1", "market_type": "cdr_competitive"},
    "tasnetworks": {"label": "TasNetworks (Tasmania)", "state": "TAS", "nem_region": "TAS1", "market_type": "cdr_competitive"},
    "evoenergy": {"label": "Evoenergy (ACT)", "state": "ACT", "nem_region": "NSW1", "market_type": "cdr_competitive"},
    "wa_regulated": {"label": "Synergy / Horizon Power (WA — Regulated)", "state": "WA", "nem_region": None, "market_type": "regulated"},
    "nt_regulated": {"label": "Jacana Energy (NT — Regulated)", "state": "NT", "nem_region": None, "market_type": "regulated"},
}

AEMO_DAILY_INDEX_URL = "https://nemweb.com.au/Reports/Current/Daily_Reports/"
AEMO_DISPATCH_INDEX_URL = "https://nemweb.com.au/Reports/Current/DispatchIS_Reports/"

CDR_BANKS = [
    ("CommBank", "https://api.commbank.com.au/public"),
    ("Westpac", "https://digital-api.westpac.com.au"),
    ("ANZ", "https://api.anz"),
    ("NAB", "https://openbank.api.nab.com.au"),
    ("Macquarie", "https://api.macquariebank.io"),
    ("Up", "https://api.up.com.au"),
    ("ING", "https://id.ob.ing.com.au"),
    ("Bendigo Bank", "https://api.cdr.bendigobank.com.au"),
]

MBA_REPORT_33_CSV_URL = (
    "https://data.gov.au/data/dataset/e77ecbd5-c02e-475b-81a7-da98418790c4/"
    "resource/7cf4c94a-c7c4-4756-87de-95cf104623a7/download/mba-report-33-data-release.csv"
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def safe_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    s = str(val).strip().replace(",", "")
    if not s or s.lower() in ("na", "n/a", "null", "none", ""):
        return None
    try:
        v = float(s)
        return None if (math.isnan(v) or math.isinf(v)) else v
    except ValueError:
        return None


def http_get_json_cached(
    url: str,
    cache_path: Path,
    headers: Dict[str, str],
    force: bool = False,
    timeout: int = 20,
) -> Optional[Dict[str, Any]]:
    if not force and cache_path.exists() and cache_path.stat().st_size > 10:
        try:
            return json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    hdrs = {"User-Agent": UA, "Accept": "application/json"}
    hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
        obj = json.loads(raw.decode("utf-8"))
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_bytes(raw)
        return obj
    except Exception:
        return None


def http_get_cdr_banking_json(
    url: str,
    cache_path: Path,
    versions: Tuple[str, ...] = ("5", "4", "3"),
    force: bool = False,
    timeout: int = 20,
) -> Optional[Dict[str, Any]]:
    if not force and cache_path.exists() and cache_path.stat().st_size > 10:
        try:
            return json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    for xv in versions:
        hdrs = {"User-Agent": UA, "Accept": "application/json", "x-v": xv}
        if int(xv) >= 4:
            hdrs["x-min-v"] = "3"
        req = urllib.request.Request(url, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
            obj = json.loads(raw.decode("utf-8"))
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_bytes(raw)
            return obj
        except urllib.error.HTTPError as e:
            if e.code == 406:
                continue
            return None
        except Exception:
            return None
    return None


def norm_distributor(raw: str) -> Optional[str]:
    s = (raw or "").strip().lower()
    if not s:
        return None
    if "energex" in s:
        return "energex"
    if "ergon" in s:
        return "ergon"
    if "ausgrid" in s:
        return "ausgrid"
    if "endeavour" in s:
        return "endeavour"
    if "essential" in s:
        return "essential"
    if "citipower" in s:
        return "citipower"
    if "powercor" in s:
        return "powercor"
    if "united" in s:
        return "united"
    if "jemena" in s:
        return "jemena"
    if "ausnet" in s:
        return "ausnet"
    if "sa power" in s or "sapn" in s:
        return "sapn"
    if "tasnetwork" in s:
        return "tasnetworks"
    if "evoenergy" in s or "actew" in s:
        return "evoenergy"
    return None


# ---------------------------------------------------------------------------
# 1. AER CDR Open Energy Plans (ToU & Flat across 13 NEM distributors)
# ---------------------------------------------------------------------------


def _format_window(tou_windows: List[Dict[str, Any]]) -> str:
    if not tou_windows:
        return ""
    parts = []
    for w in tou_windows[:2]:
        days = w.get("days") or []
        st = w.get("startTime", "")
        en = w.get("endTime", "")
        if len(days) == 7:
            dlbl = "Daily"
        elif days == ["MON", "TUE", "WED", "THU", "FRI"]:
            dlbl = "Mon–Fri"
        elif set(days) == {"SAT", "SUN"}:
            dlbl = "Sat–Sun"
        else:
            dlbl = "/".join(d[:3].title() for d in days[:3])
        if st and en:
            parts.append(f"{dlbl} {st}–{en}")
        elif dlbl:
            parts.append(dlbl)
    return ", ".join(parts)


def _extract_fit_c_kwh(ec: Dict[str, Any]) -> Optional[float]:
    fits = ec.get("solarFeedInTariff") or []
    best = None
    for f in fits:
        if f.get("payerType") not in ("RETAILER", None):
            continue
        rates = []
        if f.get("singleTariff"):
            rates.extend(f["singleTariff"].get("rates") or [])
        for tv in f.get("timeVaryingTariffs") or []:
            rates.extend(tv.get("rates") or [])
        for r in rates:
            up = safe_float(r.get("unitPrice"))
            if up is not None and 0.0 <= up <= 0.50:
                c = round(up * 100.0, 2)
                if best is None or c > best:
                    best = c
    return best


def ingest_cdr_energy(force: bool = False) -> Dict[str, Any]:
    # Step 1: Fetch up to 4 pages of residential electricity plans per brand
    candidates_by_dist: Dict[str, List[Dict[str, Any]]] = {k: [] for k in DISTRIBUTOR_META}
    postcodes_by_dist: Dict[str, List[str]] = {k: [] for k in DISTRIBUTOR_META}
    brand_totals: Dict[str, int] = {}

    for slug, brand_name in EME_BRANDS:
        # Fetch MARKET plans (and STANDING for aurora/actewagl so TAS/ACT always have rich plans)
        plan_type = "ALL" if slug in ("aurora", "actewagl", "ovo-energy") else "MARKET"
        max_pages = 4 if slug in ("agl", "origin", "red-energy", "energyaustralia") else 2
        seen_ids = set()
        for page in range(1, max_pages + 1):
            url = (
                f"https://cdr.energymadeeasy.gov.au/{slug}/cds-au/v1/energy/plans"
                f"?type={plan_type}&fuelType=ELECTRICITY&page={page}&page-size=100"
            )
            cpath = get_cache_path("bill_savers", f"eme_list_{slug}_p{page}.json")
            data = http_get_json_cached(url, cpath, {"x-v": "1"}, force=force)
            if not data:
                break
            if page == 1:
                brand_totals[brand_name] = int((data.get("meta") or {}).get("totalRecords") or 0)
            plans = (data.get("data") or {}).get("plans") or []
            if not plans:
                break
            for p in plans:
                if p.get("customerType") != "RESIDENTIAL":
                    continue
                pid = p.get("planId")
                if not pid or pid in seen_ids:
                    continue
                seen_ids.add(pid)
                geo = p.get("geography") or {}
                dists = geo.get("distributors") or []
                pcs = geo.get("includedPostcodes") or []
                for raw_d in dists:
                    dk = norm_distributor(raw_d)
                    if not dk:
                        continue
                    if pcs and len(postcodes_by_dist[dk]) < 15:
                        for pc in pcs:
                            if pc not in postcodes_by_dist[dk] and len(postcodes_by_dist[dk]) < 15:
                                postcodes_by_dist[dk].append(pc)
                    candidates_by_dist[dk].append(
                        {
                            "brand_slug": slug,
                            "brand": brand_name,
                            "plan_id": pid,
                            "plan_name": p.get("displayName") or pid,
                            "plan_type": p.get("type") or "",
                        }
                    )
            total_pages = int((data.get("meta") or {}).get("totalPages") or 1)
            if page >= total_pages:
                break

    # Step 2: Select a balanced, diverse subset of plans per distributor (~120 detail calls max)
    to_fetch: List[Tuple[str, Dict[str, Any]]] = []
    seen_fetch_keys = set()

    def plan_priority(item: Dict[str, Any]) -> Tuple[int, str]:
        nm = item["plan_name"].lower()
        if any(k in nm for k in ("ev", "solar", "sponge", "free", "weekend", "battery", "saver")):
            return (0, nm)
        if any(k in nm for k in ("time", "tou", "flex", "smart", "value")):
            return (1, nm)
        return (2, nm)

    for dk, cands in candidates_by_dist.items():
        if not cands:
            continue
        # Group by brand, pick up to 3 diverse plans per brand (1 ToU/EV/solar, 1 standard/other, 1 fallback)
        by_brand: Dict[str, List[Dict[str, Any]]] = {}
        for c in cands:
            by_brand.setdefault(c["brand_slug"], []).append(c)
        picked_for_dist = 0
        # Two passes: first top priority from each brand, then second distinct name from each brand
        for pass_idx in range(3):
            for bslug, blist in sorted(by_brand.items()):
                blist_sorted = sorted(blist, key=plan_priority)
                # Pick distinct displayName slots
                if pass_idx == 0:
                    chosen = blist_sorted[0]
                elif pass_idx == 1:
                    # Try picking a different plan name (e.g. a non-EV standard plan or flat plan)
                    first_nm = blist_sorted[0]["plan_name"]
                    alt = next((x for x in blist_sorted[1:] if x["plan_name"] != first_nm), None)
                    chosen = alt
                else:
                    chosen = blist_sorted[-1] if len(blist_sorted) > 2 else None
                if not chosen:
                    continue
                fkey = (dk, chosen["brand_slug"], chosen["plan_id"])
                if fkey in seen_fetch_keys:
                    continue
                seen_fetch_keys.add(fkey)
                to_fetch.append((dk, chosen))
                picked_for_dist += 1
                if picked_for_dist >= 12:
                    break
            if picked_for_dist >= 12:
                break

    # Step 3: Fetch plan details politely in parallel (max 8 workers), cached on disk
    def fetch_detail(task: Tuple[str, Dict[str, Any]]) -> Tuple[str, Dict[str, Any], Optional[Dict[str, Any]]]:
        dk, item = task
        slug = item["brand_slug"]
        pid = item["plan_id"]
        safe_pid = re.sub(r"[^A-Za-z0-9_.-]+", "_", pid)
        cpath = get_cache_path("bill_savers", f"eme_detail_{slug}_{safe_pid}.json")
        url = f"https://cdr.energymadeeasy.gov.au/{slug}/cds-au/v1/energy/plans/{urllib.parse.quote(pid, safe='')}"
        det = http_get_json_cached(url, cpath, {"x-v": "3"}, force=force)
        return dk, item, det

    parsed_by_dist: Dict[str, List[Dict[str, Any]]] = {k: [] for k in DISTRIBUTOR_META}
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(fetch_detail, t) for t in to_fetch]
        for fut in as_completed(futs):
            dk, item, det = fut.result()
            if not det:
                continue
            data = det.get("data") or {}
            ec = data.get("electricityContract") or {}
            tps = ec.get("tariffPeriod") or []
            if not tps:
                continue
            tp = tps[0]
            # CDR Energy PRD prices are ex-GST -> convert to GST-inclusive c/day & c/kWh (* 1.10 * 100)
            dsc_raw = safe_float(tp.get("dailySupplyCharge"))
            if dsc_raw is None and isinstance(tp.get("dailySupplyCharges"), (int, float, str)):
                dsc_raw = safe_float(tp.get("dailySupplyCharges"))
            supply_c_day = round(dsc_raw * 110.0, 1) if (dsc_raw is not None and dsc_raw > 0) else None
            fit_c = _extract_fit_c_kwh(ec)
            pricing_model = ec.get("pricingModel") or ""
            r_type = tp.get("rateBlockUType") or ""

            if r_type == "singleRate" or tp.get("singleRate"):
                sr = tp.get("singleRate") or {}
                rates = sr.get("rates") or []
                u0 = safe_float(rates[0].get("unitPrice")) if rates else None
                if u0 is None or u0 <= 0:
                    continue
                usage_c = round(u0 * 110.0, 2)
                parsed_by_dist[dk].append(
                    {
                        "kind": "flat",
                        "brand": item["brand"],
                        "plan_id": item["plan_id"],
                        "plan_name": item["plan_name"],
                        "tariff_type": pricing_model or "SINGLE_RATE",
                        "supply_c_day": supply_c_day,
                        "usage_c_kwh": usage_c,
                        "fit_c_kwh": fit_c,
                    }
                )
            elif r_type == "timeOfUseRates" or tp.get("timeOfUseRates"):
                tous = tp.get("timeOfUseRates") or []
                peak_c = shoulder_c = offpeak_c = sponge_c = None
                peak_win = offpeak_win = ""
                all_rates_c: List[float] = []
                for tr in tous:
                    t_type = (tr.get("type") or "").upper()
                    t_name = (tr.get("displayName") or "").lower()
                    rlist = tr.get("rates") or []
                    u = safe_float(rlist[0].get("unitPrice")) if rlist else None
                    if u is None or u < 0:
                        continue
                    c = round(u * 110.0, 2)
                    all_rates_c.append(c)
                    win = _format_window(tr.get("timeOfUse") or [])
                    # Check for daytime solar sponge / super off-peak (e.g. 10:00-15:59 or 11:00-14:00 or 0.0c free window)
                    is_sponge = (
                        c == 0.0
                        or any(k in t_name for k in ("sponge", "solar", "super", "ev", "free", "midday"))
                        or any(
                            (w.get("startTime", "") in ("10:00", "11:00", "09:00") and w.get("endTime", "") in ("14:59", "15:00", "15:59", "16:00", "13:59"))
                            for w in (tr.get("timeOfUse") or [])
                        )
                    )
                    if t_type == "PEAK":
                        if peak_c is None or c > peak_c:
                            peak_c = c
                            peak_win = win
                    elif t_type == "OFF_PEAK":
                        if offpeak_c is None or c < offpeak_c:
                            offpeak_c = c
                            offpeak_win = win
                    elif t_type == "SHOULDER":
                        if shoulder_c is None or c < shoulder_c:
                            shoulder_c = c
                    if is_sponge and (sponge_c is None or c < sponge_c):
                        sponge_c = c
                        if not offpeak_win:
                            offpeak_win = win

                if not all_rates_c:
                    continue
                hi = peak_c if peak_c is not None else max(all_rates_c)
                lo = min(v for v in (offpeak_c, sponge_c, shoulder_c, min(all_rates_c)) if v is not None)
                spread = round(hi - lo, 2)
                if spread < 1.0:
                    # Treat flat-priced ToU (same rate across all periods) as flat
                    parsed_by_dist[dk].append(
                        {
                            "kind": "flat",
                            "brand": item["brand"],
                            "plan_id": item["plan_id"],
                            "plan_name": item["plan_name"],
                            "tariff_type": pricing_model or "FLAT_TOU",
                            "supply_c_day": supply_c_day,
                            "usage_c_kwh": hi,
                            "fit_c_kwh": fit_c,
                        }
                    )
                else:
                    parsed_by_dist[dk].append(
                        {
                            "kind": "tou",
                            "brand": item["brand"],
                            "plan_id": item["plan_id"],
                            "plan_name": item["plan_name"],
                            "tariff_type": pricing_model or "TIME_OF_USE",
                            "supply_c_day": supply_c_day,
                            "peak_c_kwh": hi,
                            "shoulder_c_kwh": shoulder_c,
                            "offpeak_c_kwh": offpeak_c if offpeak_c is not None else lo,
                            "solar_sponge_c_kwh": sponge_c,
                            "peak_window": peak_win,
                            "offpeak_window": offpeak_win,
                            "fit_c_kwh": fit_c,
                            "spread_c_kwh": spread,
                        }
                    )

    # Step 4: Build clean per-distributor summary
    by_distributor: Dict[str, Dict[str, Any]] = {}
    for dk, meta in DISTRIBUTOR_META.items():
        items = parsed_by_dist.get(dk, [])
        flats = [x for x in items if x["kind"] == "flat"]
        tous = [x for x in items if x["kind"] == "tou"]

        # Deduplicate by (brand, plan_name)
        def dedupe(lst: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            seen = set()
            out = []
            for x in lst:
                k = (x["brand"], x["plan_name"])
                if k not in seen:
                    seen.add(k)
                    out.append({kk: vv for kk, vv in x.items() if kk != "kind"})
            return out

        flats_d = dedupe(flats)
        tous_d = dedupe(tous)

        # Sort flats by estimated annual cost at 4,500 kWh/yr
        flats_d.sort(
            key=lambda x: ((x.get("supply_c_day") or 120.0) * 365 + (x.get("usage_c_kwh") or 35.0) * 4500)
        )
        # Sort ToU by largest peak-to-offpeak spread (excluding extreme outlier missing peak)
        tous_d.sort(key=lambda x: -(x.get("spread_c_kwh") or 0.0))

        flat_usages = [x["usage_c_kwh"] for x in flats_d if x.get("usage_c_kwh")]
        all_supplies = [x["supply_c_day"] for x in (flats_d + tous_d) if x.get("supply_c_day")]

        entry: Dict[str, Any] = {
            "distributor": dk,
            "label": meta["label"],
            "state": meta["state"],
            "nem_region": meta["nem_region"],
            "market_type": meta["market_type"],
            "sample_postcodes": postcodes_by_dist.get(dk, [])[:10],
            "flat_median_c_kwh": round(statistics.median(flat_usages), 2) if flat_usages else None,
            "flat_supply_c_day": round(statistics.median(all_supplies), 1) if all_supplies else None,
            "plans_sampled": len(flats_d) + len(tous_d),
            "tou_plans": tous_d[:5],
            "flat_plans": flats_d[:3],
        }
        if meta["market_type"] == "regulated":
            if dk == "wa_regulated":
                entry["regulated_note"] = (
                    "Western Australia (SWIS/Synergy & regional Horizon Power) is outside the NEM and CDR Energy scheme. "
                    "Residential tariffs (A1 Home Plan and Midday Saver ToU) are set annually by the WA Government."
                )
            elif dk == "nt_regulated":
                entry["regulated_note"] = (
                    "Northern Territory (Jacana Energy) is outside the NEM and CDR Energy scheme. "
                    "Residential electricity tariffs are set by NT Government Pricing Order."
                )
            elif dk == "ergon":
                entry["regulated_note"] = (
                    "Regional Queensland (Ergon Energy distribution area) operates under notified regulated retail tariffs "
                    "determined annually by the Queensland Competition Authority (QCA), with very limited CDR market offers."
                )
        by_distributor[dk] = entry

    return {
        "gst_note": "CDR Energy PRD rates are published ex-GST and converted here to GST-inclusive retail c/kWh and c/day (×1.10); solar feed-in tariffs are GST-free.",
        "brands_queried": brand_totals,
        "detail_plans_fetched": len(to_fetch),
        "by_distributor": by_distributor,
    }


# ---------------------------------------------------------------------------
# 2. AEMO NEMWeb 24-Hour Wholesale Spot Price Profile
# ---------------------------------------------------------------------------


def ingest_aemo_wholesale(force: bool = False) -> Dict[str, Any]:
    idx_path = get_cache_path("bill_savers", "aemo_daily_index.html")
    idx_raw = fetch_cached_bytes(AEMO_DAILY_INDEX_URL, idx_path, force=force, timeout=30)
    html = idx_raw.decode("utf-8", errors="replace")
    zips = re.findall(r'HREF="([^"]+\.zip)"', html, flags=re.IGNORECASE)
    target_zips = zips[-3:] if len(zips) >= 3 else zips

    # Parse 5-min or 30-min regional RRP across the latest 3 full days
    # region -> hour (0..23) -> list of RRP values
    hourly_vals: Dict[str, Dict[int, List[float]]] = {
        reg: {h: [] for h in range(24)} for reg in ("NSW1", "QLD1", "VIC1", "SA1", "TAS1")
    }
    dates_used: List[str] = []

    for zhref in target_zips:
        zurl = urllib.parse.urljoin(AEMO_DAILY_INDEX_URL, zhref)
        zname = Path(urllib.parse.urlparse(zurl).path).name
        zpath = get_cache_path("bill_savers", f"aemo_{zname}")
        zraw = fetch_cached_bytes(zurl, zpath, force=force, timeout=60)
        with zipfile.ZipFile(io.BytesIO(zraw)) as zf:
            csv_name = zf.namelist()[0]
            text = zf.read(csv_name).decode("utf-8", errors="replace")

        # Locate exact column positions dynamically from I, header lines
        col_maps: Dict[Tuple[str, str], Tuple[int, int, int]] = {}
        day_found = False
        for line in text.splitlines():
            if line.startswith("I,"):
                cols = next(csv.reader([line]))
                if len(cols) > 6 and "SETTLEMENTDATE" in cols and "REGIONID" in cols and "RRP" in cols:
                    key = (cols[1], cols[2])
                    # Prefer DREGION or TRADING,PRICE or DISPATCH,PRICE
                    if key in (("DREGION", ""), ("TRADING", "PRICE"), ("DISPATCH", "PRICE")) or cols[2] == "PRICE":
                        col_maps[key] = (
                            cols.index("SETTLEMENTDATE"),
                            cols.index("REGIONID"),
                            cols.index("RRP"),
                        )
            elif line.startswith("D,"):
                # Quick prefix filter before csv.reader for speed
                parts = line.split(",", 4)
                if len(parts) < 4:
                    continue
                key = (parts[1], parts[2])
                if key not in col_maps:
                    continue
                # Avoid double-counting if both DISPATCH and TRADING exist; prefer DREGION or DISPATCH,PRICE
                if ("DREGION", "") in col_maps and key != ("DREGION", ""):
                    continue
                if ("DISPATCH", "PRICE") in col_maps and key != ("DISPATCH", "PRICE"):
                    continue
                cols = next(csv.reader([line]))
                si, ri, pi = col_maps[key]
                if max(si, ri, pi) >= len(cols):
                    continue
                reg = cols[ri].strip()
                if reg not in hourly_vals:
                    continue
                rrp = safe_float(cols[pi])
                dt_str = cols[si].strip().strip('"')  # YYYY/MM/DD HH:MM:SS
                if rrp is None or len(dt_str) < 13:
                    continue
                try:
                    hr = int(dt_str[11:13]) % 24
                except ValueError:
                    continue
                hourly_vals[reg][hr].append(rrp)
                day_found = True

        m_date = re.search(r"PUBLIC_DAILY_(\d{4})(\d{2})(\d{2})", zname)
        if m_date and day_found:
            dates_used.append(f"{m_date.group(1)}-{m_date.group(2)}-{m_date.group(3)}")

    by_region: Dict[str, Dict[str, Any]] = {}
    for reg in ("NSW1", "QLD1", "VIC1", "SA1", "TAS1"):
        hrs_map = hourly_vals[reg]
        hourly_avg = [
            round(sum(hrs_map[h]) / len(hrs_map[h]), 2) if hrs_map[h] else None
            for h in range(24)
        ]
        all_v = [v for h in range(24) for v in hrs_map[h]]
        neg_hrs = sum(1 for v in hourly_avg if v is not None and v < 0.0)
        neg_int_pct = (
            round((sum(1 for v in all_v if v < 0.0) / len(all_v)) * 100.0, 1)
            if all_v
            else None
        )
        midday_vals = [v for h in range(10, 15) for v in hrs_map[h]]
        eve_vals = [v for h in range(17, 21) for v in hrs_map[h]]
        mid_avg = round(sum(midday_vals) / len(midday_vals), 2) if midday_vals else None
        eve_avg = round(sum(eve_vals) / len(eve_vals), 2) if eve_vals else None

        by_region[reg] = {
            "region": reg,
            "hourly_avg_mwh": hourly_avg,
            "negative_price_hours_count": neg_hrs,
            "negative_intervals_pct": neg_int_pct,
            "midday_avg_mwh": mid_avg,
            "evening_peak_avg_mwh": eve_avg,
            "evening_minus_midday_mwh": (
                round(eve_avg - mid_avg, 2) if (eve_avg is not None and mid_avg is not None) else None
            ),
            "intervals_sampled": len(all_v),
        }

    return {
        "source_url": AEMO_DAILY_INDEX_URL,
        "dates_averaged": sorted(set(dates_used)),
        "days_averaged": len(set(dates_used)),
        "by_region": by_region,
    }


# ---------------------------------------------------------------------------
# 3. CDR Open Banking Live Home Loan & Savings Rates vs. RBA F6/F5
# ---------------------------------------------------------------------------


def _extract_lvr_max(tiers: List[Dict[str, Any]]) -> Optional[float]:
    for t in tiers or []:
        nm = (t.get("name") or "").lower()
        mv = safe_float(t.get("maximumValue"))
        if "lvr" in nm and mv is not None:
            return mv * 100.0 if mv <= 1.0 else mv
        m = re.search(r"(\d{2,3})%\s*lvr|lvr[^\d]{0,12}(\d{2,3})%", nm)
        if m:
            return float(m.group(1) or m.group(2))
    return None


def ingest_cdr_banking(force: bool = False) -> Dict[str, Any]:
    lenders_out: List[Dict[str, Any]] = []

    for bank_name, base_uri in CDR_BANKS:
        slug = re.sub(r"[^a-z0-9]+", "_", bank_name.lower()).strip("_")

        # 3A. Residential Mortgages
        m_list_url = f"{base_uri.rstrip('/')}/cds-au/v1/banking/products?product-category=RESIDENTIAL_MORTGAGES&page-size=25"
        m_list = http_get_cdr_banking_json(
            m_list_url,
            get_cache_path("bill_savers", f"bank_{slug}_mortgages_list.json"),
            versions=("5", "4", "3"),
            force=force,
        )
        m_prods = ((m_list or {}).get("data") or {}).get("products") or []

        best_oo: Optional[Dict[str, Any]] = None
        best_oo_80: Optional[Dict[str, Any]] = None
        best_inv: Optional[Dict[str, Any]] = None

        # Fetch details for up to 8 variable/standard mortgage products per bank
        def _mortgage_pick(prods: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            # Skip restricted specialty products (sustainable upgrades, defence/veterans, bridging, fixed-only)
            scored = []
            for p in prods:
                nm = (p.get("name") or "").lower()
                if any(k in nm for k in ("sustainable", "upgrade", "green", "defence", "veteran", "bridging", "construction")):
                    continue
                if "fixed" in nm and "variable" not in nm and "tailored" not in nm and "advantage" not in nm:
                    pri = 3
                elif any(k in nm for k in ("digi", "flexi", "simplicity", "base", "basic", "easy", "up home", "simplifier", "orange", "offset", "rocket", "express", "tailored")):
                    pri = 0
                else:
                    pri = 1
                scored.append((pri, p))
            scored.sort(key=lambda x: x[0])
            return [x[1] for x in scored[:8]]

        for p in _mortgage_pick(m_prods):
            pid = p.get("productId")
            if not pid:
                continue
            safe_pid = re.sub(r"[^A-Za-z0-9_.-]+", "_", pid)
            durl = f"{base_uri.rstrip('/')}/cds-au/v1/banking/products/{urllib.parse.quote(pid, safe='')}"
            det = http_get_cdr_banking_json(
                durl,
                get_cache_path("bill_savers", f"bank_{slug}_m_{safe_pid}.json"),
                versions=("7", "6", "5", "4", "3"),
                force=force,
            )
            if not det:
                continue
            pdata = det.get("data") or {}
            pname = pdata.get("name") or p.get("name") or pid
            for lr in pdata.get("lendingRates") or []:
                ltype = (lr.get("lendingRateType") or "").upper()
                if ltype not in ("VARIABLE", "DISCOUNT"):
                    continue
                rate_raw = safe_float(lr.get("rate"))
                if rate_raw is None:
                    continue
                rate_pct = round(rate_raw * 100.0, 2) if rate_raw < 1.0 else round(rate_raw, 2)
                if not (4.0 <= rate_pct <= 10.5):
                    continue
                comp_raw = safe_float(lr.get("comparisonRate"))
                comp_pct = (
                    round(comp_raw * 100.0, 2)
                    if (comp_raw is not None and comp_raw < 1.0)
                    else (round(comp_raw, 2) if comp_raw is not None else None)
                )
                rep_type = (lr.get("repaymentType") or "PRINCIPAL_AND_INTEREST").upper()
                if rep_type != "PRINCIPAL_AND_INTEREST":
                    continue
                purpose = (lr.get("loanPurpose") or "").upper()
                if not purpose:
                    purpose = "INVESTMENT" if "invest" in pname.lower() else "OWNER_OCCUPIED"
                lvr_max = _extract_lvr_max(lr.get("tiers") or [])
                cand = {
                    "rate_pct": rate_pct,
                    "comparison_rate_pct": comp_pct,
                    "product_name": pname,
                    "lvr_max_pct": lvr_max,
                }
                if purpose == "OWNER_OCCUPIED":
                    if best_oo is None or rate_pct < best_oo["rate_pct"]:
                        best_oo = cand
                    if (lvr_max is None or lvr_max >= 80.0) and (
                        best_oo_80 is None or rate_pct < best_oo_80["rate_pct"]
                    ):
                        best_oo_80 = cand
                elif purpose == "INVESTMENT":
                    if best_inv is None or rate_pct < best_inv["rate_pct"]:
                        best_inv = cand

        # 3B. Personal Savings Accounts
        s_list_url = f"{base_uri.rstrip('/')}/cds-au/v1/banking/products?product-category=TRANS_AND_SAVINGS_ACCOUNTS&page-size=50"
        s_list = http_get_cdr_banking_json(
            s_list_url,
            get_cache_path("bill_savers", f"bank_{slug}_savings_list.json"),
            versions=("5", "4", "3"),
            force=force,
        )
        s_prods = ((s_list or {}).get("data") or {}).get("products") or []
        personal_s = [
            p
            for p in s_prods
            if any(k in (p.get("name") or "").lower() for k in ("sav", "goal", "max", "reward", "life", "progress", "bonus", "netbank", "grow", "esaver", "accelerator"))
            and not any(k in (p.get("name") or "").lower() for k in ("business", "farm", "youth", "kid", "child", "bump", "piggy", "trust", "smsf", "foreign", "statutory", "pension", "retired"))
        ][:6]
        if not personal_s:
            personal_s = [
                p
                for p in s_prods
                if not any(k in (p.get("name") or "").lower() for k in ("business", "farm", "smsf", "foreign", "trust"))
            ][:4]

        best_sav: Optional[Dict[str, Any]] = None
        for p in personal_s:
            pid = p.get("productId")
            if not pid:
                continue
            safe_pid = re.sub(r"[^A-Za-z0-9_.-]+", "_", pid)
            durl = f"{base_uri.rstrip('/')}/cds-au/v1/banking/products/{urllib.parse.quote(pid, safe='')}"
            det = http_get_cdr_banking_json(
                durl,
                get_cache_path("bill_savers", f"bank_{slug}_s_{safe_pid}.json"),
                versions=("7", "6", "5", "4", "3"),
                force=force,
            )
            if not det:
                continue
            pdata = det.get("data") or {}
            pname = pdata.get("name") or p.get("name") or pid
            drates = pdata.get("depositRates") or []
            base_r = 0.0
            bonus_r = 0.0
            intro_r = 0.0
            for dr in drates:
                dtype = (dr.get("depositRateType") or "").upper()
                rv = safe_float(dr.get("rate"))
                if rv is None:
                    continue
                rp = round(rv * 100.0, 2) if rv < 1.0 else round(rv, 2)
                if rp > 9.0 or rp < 0.0:
                    continue
                if dtype == "VARIABLE":
                    base_r = max(base_r, rp)
                elif dtype == "BONUS":
                    bonus_r = max(bonus_r, rp)
                elif dtype == "INTRODUCTORY":
                    intro_r = max(intro_r, rp)
            # In CDR Banking, some banks encode BONUS as the *total* rate (e.g. 5.0%), others as the *delta* (+4.5%)
            if bonus_r > 0:
                total_bonus = round(bonus_r if bonus_r >= base_r and (base_r + bonus_r) > 7.5 else (base_r + bonus_r), 2)
                rate_kind = "bonus_total"
            elif intro_r > 0:
                total_bonus = round(intro_r if intro_r >= base_r and (base_r + intro_r) > 7.5 else (base_r + intro_r), 2)
                rate_kind = "introductory"
            else:
                total_bonus = round(base_r, 2)
                rate_kind = "ongoing_base"

            if total_bonus > 0 and (best_sav is None or total_bonus > best_sav["max_rate_pct"]):
                best_sav = {
                    "product_name": pname,
                    "max_rate_pct": total_bonus,
                    "base_rate_pct": round(base_r, 2),
                    "rate_type": rate_kind,
                }

        chosen_oo = best_oo_80 or best_oo
        lenders_out.append(
            {
                "lender": bank_name,
                "mortgage_products_count": len(m_prods),
                "best_oo_variable_pct": chosen_oo["rate_pct"] if chosen_oo else None,
                "best_oo_comparison_pct": chosen_oo["comparison_rate_pct"] if chosen_oo else None,
                "best_oo_product": chosen_oo["product_name"] if chosen_oo else None,
                "best_oo_lowest_any_lvr_pct": best_oo["rate_pct"] if best_oo else None,
                "best_inv_variable_pct": best_inv["rate_pct"] if best_inv else None,
                "best_inv_product": best_inv["product_name"] if best_inv else None,
                "best_savings_max_pct": best_sav["max_rate_pct"] if best_sav else None,
                "best_savings_base_pct": best_sav["base_rate_pct"] if best_sav else None,
                "best_savings_product": best_sav["product_name"] if best_sav else None,
                "best_savings_rate_type": best_sav["rate_type"] if best_sav else None,
            }
        )

    # Pull RBA F6 / F5 benchmarks from housing_living_floor.json (already verified)
    rba_benchmarks: Dict[str, Any] = {
        "rba_f6_new_owner_occ_variable_pct": 6.20,
        "rba_f6_existing_owner_occ_variable_pct": None,
        "rba_f5_discounted_owner_occ_variable_pct": 7.05,
        "rba_f5_standard_owner_occ_variable_pct": None,
    }
    hlf_path = PROCESSED_DIR / "housing_living_floor.json"
    if hlf_path.exists():
        try:
            hlf = json.loads(hlf_path.read_text(encoding="utf-8"))
            rr = hlf.get("rba_rates") or {}
            if rr.get("f6_new_oo_var") is not None:
                rba_benchmarks["rba_f6_new_owner_occ_variable_pct"] = rr["f6_new_oo_var"]
            if rr.get("f6_existing_oo_var") is not None:
                rba_benchmarks["rba_f6_existing_owner_occ_variable_pct"] = rr["f6_existing_oo_var"]
            if rr.get("f5_oo_disc_var") is not None:
                rba_benchmarks["rba_f5_discounted_owner_occ_variable_pct"] = rr["f5_oo_disc_var"]
            if rr.get("f5_oo_std_var") is not None:
                rba_benchmarks["rba_f5_standard_owner_occ_variable_pct"] = rr["f5_oo_std_var"]
        except Exception:
            pass

    oo_rates = [x["best_oo_variable_pct"] for x in lenders_out if x.get("best_oo_variable_pct") is not None]
    sav_rates = [x["best_savings_max_pct"] for x in lenders_out if x.get("best_savings_max_pct") is not None]
    lowest_live_oo = min(oo_rates) if oo_rates else None
    median_live_oo = round(statistics.median(oo_rates), 2) if oo_rates else None
    highest_live_sav = max(sav_rates) if sav_rates else None

    # Loyalty tax vs RBA F5 discounted rate (7.05%) and RBA F6 existing/new rate
    rba_ref_disc = rba_benchmarks["rba_f5_discounted_owner_occ_variable_pct"]
    loyalty_vs_disc_pp = (
        round(rba_ref_disc - lowest_live_oo, 2)
        if (rba_ref_disc is not None and lowest_live_oo is not None)
        else None
    )

    def annual_pi_saving(principal: float, r_high_pct: float, r_low_pct: float, years: int = 25) -> int:
        def pmt(r_pct: float) -> float:
            rm = (r_pct / 100.0) / 12.0
            n = years * 12
            return principal * (rm * (1 + rm) ** n) / ((1 + rm) ** n - 1)
        return int(round((pmt(r_high_pct) - pmt(r_low_pct)) * 12.0))

    loyalty_examples = {}
    if rba_ref_disc and lowest_live_oo and rba_ref_disc > lowest_live_oo:
        loyalty_examples = {
            "compared_rates": f"RBA F5 discounted variable ({rba_ref_disc}%) vs lowest live CDR variable ({lowest_live_oo}%)",
            "rate_gap_pp": loyalty_vs_disc_pp,
            "annual_saving_500k_25yr_aud": annual_pi_saving(500_000, rba_ref_disc, lowest_live_oo),
            "annual_saving_600k_25yr_aud": annual_pi_saving(600_000, rba_ref_disc, lowest_live_oo),
            "annual_saving_750k_25yr_aud": annual_pi_saving(750_000, rba_ref_disc, lowest_live_oo),
        }

    lenders_out.sort(key=lambda x: x["best_oo_variable_pct"] if x["best_oo_variable_pct"] is not None else 99.0)

    return {
        "rba_benchmarks": rba_benchmarks,
        "summary": {
            "lenders_checked": len(lenders_out),
            "lowest_live_oo_variable_pct": lowest_live_oo,
            "median_live_oo_variable_pct": median_live_oo,
            "highest_live_savings_pct": highest_live_sav,
            "loyalty_tax_vs_rba_discounted_pp": loyalty_vs_disc_pp,
        },
        "loyalty_tax_examples": loyalty_examples,
        "lenders": lenders_out,
    }


# ---------------------------------------------------------------------------
# 4. ACCC Measuring Broadband Australia Report 33 (Jun 2026)
# ---------------------------------------------------------------------------


def _parse_tier_speeds(tier_str: str) -> Tuple[Optional[str], Optional[float], Optional[float]]:
    s = (tier_str or "").strip()
    m = re.search(r"(\d+)\s*/\s*(\d+)", s)
    if m:
        dl = float(m.group(1))
        ul = float(m.group(2))
        return str(int(dl)), dl, ul
    m2 = re.search(r"(\d+)\s*Mbps", s, flags=re.I)
    if m2:
        dl = float(m2.group(1))
        return str(int(dl)), dl, None
    return None, None, None


def ingest_broadband_mba(force: bool = False) -> Dict[str, Any]:
    csv_path = get_cache_path("bill_savers", "mba_report_33_jun2026.csv")
    raw = fetch_cached_bytes(MBA_REPORT_33_CSV_URL, csv_path, force=force, timeout=60)
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig", errors="replace"))))

    def agg_group(items: List[Dict[str, Any]]) -> Dict[str, Any]:
        n = len(items)
        bh_dl = [x["bh_dl_pct"] for x in items if x["bh_dl_pct"] is not None]
        ah_dl = [x["ah_dl_pct"] for x in items if x["ah_dl_pct"] is not None]
        bh_ul = [x["bh_ul_pct"] for x in items if x["bh_ul_pct"] is not None]
        lat = [x["bh_lat"] for x in items if x["bh_lat"] is not None]
        outages = [x["outages"] for x in items if x["outages"] is not None]
        underperf = sum(1 for x in items if x["underperf"])
        return {
            "sample_count": n,
            "busy_hour_dl_pct": round(sum(bh_dl) / len(bh_dl), 1) if bh_dl else None,
            "all_hour_dl_pct": round(sum(ah_dl) / len(ah_dl), 1) if ah_dl else None,
            "busy_hour_ul_pct": round(sum(bh_ul) / len(bh_ul), 1) if bh_ul else None,
            "latency_ms": round(sum(lat) / len(lat), 1) if lat else None,
            "avg_daily_outages": round(sum(outages) / len(outages), 2) if outages else None,
            "underperforming_pct": round((underperf / n) * 100.0, 1) if n else None,
        }

    parsed = []
    for r in rows:
        t_lbl, adv_dl, adv_ul = _parse_tier_speeds(r.get("tier", ""))
        bh_dl = safe_float(r.get("Busy hour trimmed mean download speed"))
        ah_dl = safe_float(r.get("All hour trimmed mean download speed"))
        bh_ul = safe_float(r.get("Busy hour trimmed mean upload speed"))
        bh_lat = safe_float(r.get("Busy hour trimmed mean latency"))
        outages = safe_float(r.get("Average daily outages"))
        underperf = (r.get("is_this_service_underperforming") or "").strip().upper() == "TRUE"
        rsp = (r.get("rsp") or "").strip() or "Other RSPs"
        tech = (r.get("technology") or "").strip() or "Unknown"

        parsed.append(
            {
                "tier": t_lbl,
                "rsp": rsp,
                "tech": tech,
                "bh_dl_pct": (bh_dl / adv_dl) * 100.0 if (bh_dl is not None and adv_dl) else None,
                "ah_dl_pct": (ah_dl / adv_dl) * 100.0 if (ah_dl is not None and adv_dl) else None,
                "bh_ul_pct": (bh_ul / adv_ul) * 100.0 if (bh_ul is not None and adv_ul) else None,
                "bh_lat": bh_lat,
                "outages": outages,
                "underperf": underperf,
            }
        )

    # Aggregate by canonical NBN speed tier -> list of RSPs (sample_count >= 5)
    by_tier: Dict[str, List[Dict[str, Any]]] = {}
    for tier_lbl in ("25", "50", "100", "250", "500", "750", "1000"):
        t_items = [x for x in parsed if x["tier"] == tier_lbl and x["tech"] != "Satellite"]
        if not t_items:
            continue
        rsps_map: Dict[str, List[Dict[str, Any]]] = {}
        for x in t_items:
            rsps_map.setdefault(x["rsp"], []).append(x)
        rsp_list = []
        for rsp_name, r_items in rsps_map.items():
            if len(r_items) < 5:
                continue
            row = {"rsp": rsp_name}
            row.update(agg_group(r_items))
            rsp_list.append(row)
        rsp_list.sort(key=lambda x: -(x.get("busy_hour_dl_pct") or 0.0))
        if rsp_list:
            by_tier[f"{tier_lbl}_mbps"] = rsp_list

    # Aggregate by access technology
    tech_map: Dict[str, List[Dict[str, Any]]] = {}
    for x in parsed:
        tech_map.setdefault(x["tech"], []).append(x)
    by_technology: List[Dict[str, Any]] = []
    for tech_name, t_items in tech_map.items():
        row = {"technology": tech_name}
        row.update(agg_group(t_items))
        by_technology.append(row)
    by_technology.sort(key=lambda x: -(x.get("busy_hour_dl_pct") or 0.0))

    # Overall ISP leaderboard across fixed-line NBN (excluding Satellite)
    fixed = [x for x in parsed if x["tech"] not in ("Satellite", "Fixed Wireless") and x["bh_dl_pct"] is not None]
    isp_all_map: Dict[str, List[Dict[str, Any]]] = {}
    for x in fixed:
        isp_all_map.setdefault(x["rsp"], []).append(x)
    by_rsp_overall = []
    for rsp_name, items in isp_all_map.items():
        if len(items) < 10:
            continue
        row = {"rsp": rsp_name}
        row.update(agg_group(items))
        by_rsp_overall.append(row)
    by_rsp_overall.sort(key=lambda x: -(x.get("busy_hour_dl_pct") or 0.0))

    return {
        "report": "ACCC Measuring Broadband Australia — Report 33 (Jun 2026)",
        "source_url": MBA_REPORT_33_CSV_URL,
        "license": "CC BY 2.5 AU (ACCC)",
        "total_services_tested": len(parsed),
        "by_rsp_fixed_line_overall": by_rsp_overall,
        "by_tier": by_tier,
        "by_technology": by_technology,
    }


# ---------------------------------------------------------------------------
# 5. Official Federal & State Concessions, Energy Rebates, Transport Caps & PBS
# ---------------------------------------------------------------------------


def build_state_rebates() -> Dict[str, Any]:
    return {
        "national": {
            "energy_comparison": [
                {
                    "name": "Energy Made Easy (AER — NSW, QLD, SA, TAS, ACT)",
                    "url": "https://www.energymadeeasy.gov.au/",
                    "note": "Official government electricity and gas plan comparison tool (no commercial commissions).",
                },
                {
                    "name": "Victorian Energy Compare (VIC Government)",
                    "url": "https://compare.energy.vic.gov.au/",
                    "note": "Official Victorian Government energy comparison tool covering all 5 VIC distribution zones.",
                },
            ],
            "private_health": {
                "name": "PrivateHealth.gov.au (Commonwealth Ombudsman)",
                "url": "https://www.privatehealth.gov.au/",
                "note": "Independent government register of every registered Australian private health insurance policy (PHIS).",
            },
            "pbs_medicines": {
                "name": "PBS 60-Day Prescriptions & Safety Net",
                "url": "https://www.health.gov.au/cheaper-medicines",
                "note": "Eligible stable chronic conditions can be prescribed 60 days of medicine on one script (up to 50% off co-payments). Track family scripts at your pharmacy for the PBS Safety Net threshold.",
            },
        },
        "NSW": {
            "concessions_finder": {
                "name": "Service NSW Savings Finder",
                "url": "https://www.service.nsw.gov.au/campaign/savings-finder",
            },
            "energy_rebates": "NSW Low Income Household Rebate, Family Energy Rebate, Life Support & Medical Energy Rebates via Service NSW.",
            "public_transport_cap": "Opal weekly cap ($50/wk adult, $25/wk concession; daily cap $18.70 Mon–Thu, $9.35 Fri–Sun; half-price after 8 journeys/wk).",
            "fuel_checker": {
                "name": "NSW FuelCheck",
                "url": "https://www.fuelcheck.nsw.gov.au/",
            },
        },
        "VIC": {
            "concessions_finder": {
                "name": "Victorian Concessions & Benefits (DFFH)",
                "url": "https://services.dffh.vic.gov.au/concessions-and-benefits",
            },
            "energy_rebates": "Annual Electricity Concession (17.5% off usage/supply), Winter Gas Concession, Utility Relief Grant Scheme, and Solar Victoria rebates.",
            "public_transport_cap": "Myki regional & metro fare cap (daily cap $11.00 full fare / $5.50 concession across trains, trams, buses, and V/Line).",
            "energy_checker": {
                "name": "Victorian Energy Compare",
                "url": "https://compare.energy.vic.gov.au/",
            },
        },
        "QLD": {
            "concessions_finder": {
                "name": "Queensland Government Concessions",
                "url": "https://www.qld.gov.au/community/cost-of-living-support/concessions",
            },
            "energy_rebates": "Queensland Electricity Rebate for pensioners/seniors/concession holders, Medical Cooling & Heating Electricity Concession, and Home Energy Emergency Assistance.",
            "public_transport_cap": "Translink 50c flat fare across all South East Queensland trains, buses, ferries, and trams (plus regional qconnect buses).",
            "fuel_checker": {
                "name": "QLD Fuel Price Reporting",
                "url": "https://www.qld.gov.au/transport/projects/fuel-prices",
            },
        },
        "SA": {
            "concessions_finder": {
                "name": "SA.GOV.AU Concessions",
                "url": "https://www.sa.gov.au/topics/care-and-support/concessions",
            },
            "energy_rebates": "SA Energy Bill Concession, Cost of Living Concession (owner-occupiers and renters), Water & Sewerage Concession, and Medical Heating & Cooling Concession.",
            "public_transport_cap": "Adelaide Metro 28-day pass & off-peak interpeak discounts; Seniors Card free travel on Adelaide Metro.",
            "fuel_checker": {
                "name": "SA Fuel Pricing Information",
                "url": "https://www.cbs.sa.gov.au/campaigns/fuel-pricing",
            },
        },
        "WA": {
            "concessions_finder": {
                "name": "WA Concessions",
                "url": "https://www.wa.gov.au/organisation/department-of-communities/concessions-wa",
            },
            "energy_rebates": "WA Energy Assistance Payment, Air Conditioning Rebate (northern/remote WA), Dependent Child Rebate, and Seniors/Pensioner council & water rebates.",
            "public_transport_cap": "Transperth 2-zone fare cap across Perth trains, buses, and ferries; SmartRider 10–20% discount and free Sundays.",
            "fuel_checker": {
                "name": "WA FuelWatch (2:30 PM tomorrow's prices)",
                "url": "https://www.fuelwatch.wa.gov.au/",
            },
        },
        "TAS": {
            "concessions_finder": {
                "name": "Tasmanian Government Concessions",
                "url": "https://www.concessions.tas.gov.au/",
            },
            "energy_rebates": "Annual Electricity Concession, Heating Allowance, Life Support Concession, and Energy Saver Loan Scheme.",
            "public_transport_cap": "Metro Tasmania daily fare caps and Greencard 20% discount.",
            "fuel_checker": {
                "name": "FuelCheck TAS",
                "url": "https://www.fuelcheck.tas.gov.au/",
            },
        },
        "ACT": {
            "concessions_finder": {
                "name": "ACT Assistance & Concessions",
                "url": "https://www.assistance.act.gov.au/",
            },
            "energy_rebates": "ACT Utilities Concession (electricity, gas, water, sewerage combined) and Sustainable Household Scheme zero-interest loans.",
            "public_transport_cap": "Transport Canberra MyWay+ daily & monthly fare caps across buses and light rail.",
            "fuel_checker": {
                "name": "NSW/ACT FuelCheck",
                "url": "https://www.fuelcheck.nsw.gov.au/",
            },
        },
        "NT": {
            "concessions_finder": {
                "name": "NT Concession Scheme",
                "url": "https://nt.gov.au/community/concessions-and-payments",
            },
            "energy_rebates": "NT Concession Scheme electricity, water, sewerage, and council rates concessions; Home & Business Battery Scheme.",
            "public_transport_cap": "Darwin & Alice Springs public bus daily cap ($7.00 adult / free for NT Concession & Seniors Card holders).",
            "fuel_checker": {
                "name": "MyFuel NT",
                "url": "https://myfuelnt.nt.gov.au/",
            },
        },
    }


# ---------------------------------------------------------------------------
# Assemble final output
# ---------------------------------------------------------------------------


def run(force: bool = False) -> Dict[str, Any]:
    energy = ingest_cdr_energy(force=force)
    wholesale = ingest_aemo_wholesale(force=force)
    banking = ingest_cdr_banking(force=force)
    broadband = ingest_broadband_mba(force=force)
    rebates = build_state_rebates()

    # Build top-level headline savings summary
    best_tou_spreads = []
    for dk, dv in energy["by_distributor"].items():
        if dv["tou_plans"]:
            top_p = dv["tou_plans"][0]
            best_tou_spreads.append((top_p["spread_c_kwh"], dk, dv["state"], top_p["brand"], top_p["plan_name"]))
    best_tou_spreads.sort(reverse=True)

    payload: Dict[str, Any] = {
        "generated_at": utc_now_iso(),
        "sources": [
            {
                "id": "aer_cdr_energy_prd",
                "name": "AER Energy Made Easy — CDR Open Energy Product Reference Data (PRD)",
                "url": "https://www.energymadeeasy.gov.au/",
                "api_pattern": "https://cdr.energymadeeasy.gov.au/{brand}/cds-au/v1/energy/plans",
                "license": "CDR Public Product Reference Data (AER)",
            },
            {
                "id": "aemo_nemweb_daily",
                "name": "AEMO NEMWeb — Daily Wholesale Dispatch & Regional Spot Prices",
                "url": AEMO_DAILY_INDEX_URL,
                "license": "AEMO Public Market Data",
            },
            {
                "id": "cdr_open_banking_prd",
                "name": "CDR Open Banking Product Reference Data (CommBank, Westpac, ANZ, NAB, Macquarie, Up, ING, Bendigo)",
                "url": "https://api.cdr.gov.au/cdr-register/v1/banking/data-holders/brands/summary",
                "license": "CDR Public Product Reference Data",
            },
            {
                "id": "accc_mba_report33",
                "name": "ACCC Measuring Broadband Australia — Report 33 Dataset Release (Jun 2026)",
                "url": MBA_REPORT_33_CSV_URL,
                "license": "CC BY 2.5 AU — Australian Competition and Consumer Commission",
            },
        ],
        "methodology_note": (
            "- **Retail electricity plans (`AER CDR Energy PRD`):** Live residential electricity plans fetched via `cdr.energymadeeasy.gov.au` (`x-v: 1` list, `x-v: 3` detail) across 8 major and challenger retailers covering all 13 NEM distribution zones. CDR usage and daily supply prices are published ex-GST and converted to GST-inclusive retail `c/kWh` and `c/day` (`×1.10`); solar feed-in tariffs are GST-free. WA and NT are outside the NEM/CDR Energy scheme.\n"
            "- **Wholesale 24-hour price curve (`AEMO NEMWeb`):** Hourly mean Regional Reference Price (`$/MWh`) across the latest 3 complete days of `PUBLIC_DAILY` dispatch reports for `NSW1`, `QLD1`, `VIC1`, `SA1`, and `TAS1`.\n"
            "- **Home loans & savings (`CDR Open Banking PRD`):** Live variable owner-occupier P&I (`<=80%` LVR where tiered), investor variable, and personal savings rates from 8 Australian lenders (`x-v: 5` list / `x-v: 7` detail with `x-min-v: 3`), compared against RBA F6/F5 benchmarks.\n"
            "- **Broadband performance (`ACCC MBA Report 33`, Jun 2026):** Volunteer whitebox measurements aggregated by NBN speed tier × ISP (minimum 5 tested services per cell) and by access technology (`busy_hour_dl_pct` = busy-hour trimmed mean download ÷ advertised plan speed)."
        ),
        "headline_summary": {
            "nem_distributors_with_live_plans": sum(
                1 for dv in energy["by_distributor"].values() if dv["plans_sampled"] > 0
            ),
            "largest_tou_spread_c_kwh": best_tou_spreads[0][0] if best_tou_spreads else None,
            "largest_tou_spread_example": (
                f"{best_tou_spreads[0][3]} — {best_tou_spreads[0][4]} ({best_tou_spreads[0][2]})"
                if best_tou_spreads
                else None
            ),
            "lowest_live_oo_variable_pct": banking["summary"]["lowest_live_oo_variable_pct"],
            "highest_live_savings_pct": banking["summary"]["highest_live_savings_pct"],
            "mortgage_loyalty_tax_pp": banking["summary"]["loyalty_tax_vs_rba_discounted_pp"],
            "mortgage_saving_600k_yr_aud": banking["loyalty_tax_examples"].get("annual_saving_600k_25yr_aud"),
            "mba_services_tested": broadband["total_services_tested"],
        },
        "electricity_tariffs": energy,
        "aemo_wholesale_24h": wholesale,
        "banking_rates": banking,
        "broadband_mba": broadband,
        "state_rebates": rebates,
    }

    out_path = PROCESSED_DIR / "bill_savers.json"
    atomic_write_json(out_path, payload, indent=2)
    os.chmod(out_path, 0o644)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build data/processed/bill_savers.json from live CDR Energy, AEMO, CDR Banking, and ACCC MBA APIs."
    )
    parser.add_argument("--force", action="store_true", help="Re-fetch upstream APIs ignoring local cache.")
    args = parser.parse_args()

    res = run(force=args.force)
    hs = res["headline_summary"]
    print(
        f"[Bill Savers] {hs['nem_distributors_with_live_plans']} NEM distributors with live plans | "
        f"Top ToU spread: {hs['largest_tou_spread_c_kwh']} c/kWh ({hs['largest_tou_spread_example']})"
    )
    for reg, rv in res["aemo_wholesale_24h"]["by_region"].items():
        print(
            f"  AEMO {reg}: midday=${rv['midday_avg_mwh']}/MWh vs eve=${rv['evening_peak_avg_mwh']}/MWh "
            f"(neg hrs={rv['negative_price_hours_count']}, neg intervals={rv['negative_intervals_pct']}%)"
        )
    print(
        f"  CDR Banking: lowest OO var={hs['lowest_live_oo_variable_pct']}% | "
        f"top savings={hs['highest_live_savings_pct']}% | "
        f"loyalty tax vs RBA F5={hs['mortgage_loyalty_tax_pp']} pp "
        f"(saves ${hs['mortgage_saving_600k_yr_aud']}/yr on $600k)"
    )
    top_isps = res["broadband_mba"]["by_rsp_fixed_line_overall"][:4]
    print(
        "  ACCC MBA Top Fixed-Line ISPs:",
        [(x["rsp"], f"{x['busy_hour_dl_pct']}% BH DL", f"{x['underperforming_pct']}% underperf") for x in top_isps],
    )


if __name__ == "__main__":
    main()
