#!/usr/bin/env python3
"""
Wave 5A Pipeline: National Fuel Prices, Wholesale TGP Margins, Fuel Excise,
Fuel Tax Credits & Public Road Spending for openabundance.au.

100% pure Python 3.9+ stdlib, strictly keyless HTTP 200 official sources:
  1. WA FuelWatch Live JSON API (ULP & Diesel, today)
  2. QLD Fuel Price Reporting Monthly CSV (November 2026, CC BY 4.0)
  3. NSW & ACT FuelCheck Monthly Price History XLSX (November 2026, CC BY-SA)
  4. AIP Daily Terminal Gate Prices XLSX (to 27 November 2026, 7 capitals + National)
  5. ATO Taxation Statistics 2023-24 Excise Tables 1 & 4 (actuals to FY 2024-25)
  6. Commonwealth Budget 2026-27 BP1 Statement 5 Cash Receipts CSV (to 2029-30 est)
  7. BITRE Yearbook 2025 Chapter 3 Road-Related Expenditure & Revenue XLSX (to FY 2023-24)

Outputs (0644):
  - data/processed/fuel_and_excise.json
  - data/cache/fuel/fuel_points.json
"""
import csv
import datetime
import io
import json
import os
import re
import ssl
import statistics
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(REPO_ROOT, "data", "cache", "fuel")
OUT_MAIN = os.path.join(REPO_ROOT, "data", "processed", "fuel_and_excise.json")
OUT_POINTS = os.path.join(CACHE_DIR, "fuel_points.json")

ELECTORATES_GEOJSON = os.path.join(REPO_ROOT, "data", "processed", "electorates.geojson")
POA_WEIGHTS_JSON = os.path.join(REPO_ROOT, "data", "cache", "physical_energy", "poa_to_ced2025_weights.json")
POA_GEOJSON = os.path.join(REPO_ROOT, "data", "cache", "physical_energy", "abs_asgs2021_poa.geojson")

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
CTX = ssl.create_default_context()

URLS = {
    "wa_ulp": (
        "https://www.fuelwatch.wa.gov.au/api/sites?fuelType=ULP",
        "wa_fuelwatch_ulp.json",
    ),
    "wa_dsl": (
        "https://www.fuelwatch.wa.gov.au/api/sites?fuelType=DSL",
        "wa_fuelwatch_dsl.json",
    ),
    "qld_nov2026": (
        "https://www.data.qld.gov.au/dataset/0dfad294-f852-45a5-b86f-986773745fe2/resource/92666d04-099c-4943-81dc-3acdd435f513/download/queensland-fuel-price-november-2026.csv",
        "qld_fuel_nov2026.csv",
    ),
    "nsw_nov2026": (
        "https://data.nsw.gov.au/data/dataset/a97a46fc-2bdd-4b90-ac7f-0cb1e8d7ac3b/resource/82954960-6f34-427e-bce4-1a5157729dd7/download/fuelcheck_pricehistory_nov2026.xlsx",
        "nsw_act_fuelcheck_nov2026.xlsx",
    ),
    "aip_tgp": (
        "https://aip.com.au/wp-content/uploads/2026/11/AIP_TGP_Data_27-Nov-2026.xlsx",
        "aip_tgp_27nov2026.xlsx",
    ),
    "ato_excise_t1": (
        "https://data.gov.au/data/dataset/faea4485-f407-457d-97f8-3f0822ccd654/resource/ff3c84b6-3d76-4a7f-a404-1a72122d4d3e/download/ts24excise01liabilitiesbyyear.xlsx",
        "ato_ts24_excise_table1.xlsx",
    ),
    "ato_ftc_t4": (
        "https://data.gov.au/data/dataset/faea4485-f407-457d-97f8-3f0822ccd654/resource/c12e48ca-4b65-499c-8455-a3ced570e800/download/ts24excise04ftcbyindustryyear.xlsx",
        "ato_ts24_excise_table4_ftc.xlsx",
    ),
    "budget_s5_t1": (
        "https://budget.gov.au/content/bp1/download/bp1_s5-online_t1.csv",
        "budget_2026_27_bp1_s5_t1.csv",
    ),
    "bitre_ch3": (
        "https://www.bitre.gov.au/sites/default/files/documents/bitre-yearbook-2025-03-road-related-expenditure-and-revenue.xlsx",
        "bitre_yearbook_2025_ch3_roads.xlsx",
    ),
}

STATE_FULL_TO_ABBR = {
    "New South Wales": "NSW",
    "Victoria": "VIC",
    "Queensland": "QLD",
    "South Australia": "SA",
    "Western Australia": "WA",
    "Tasmania": "TAS",
    "Northern Territory": "NT",
    "Australian Capital Territory": "ACT",
}

STATE_TO_AIP_CITY = {
    "NSW": "Sydney",
    "ACT": "Sydney",
    "VIC": "Melbourne",
    "QLD": "Brisbane",
    "SA": "Adelaide",
    "WA": "Perth",
    "TAS": "Hobart",
    "NT": "Darwin",
}

EXCISE_CPL_AUG_2026 = 53.7
EXCISE_TEMP_CUT_CPL = 36.6
FTC_OFF_ROAD_CPL = 53.7
FTC_HEAVY_ROAD_CPL = 21.3
ROAD_USER_CHARGE_CPL = 32.4


def fetch_cached(key, force=False):
    os.makedirs(CACHE_DIR, exist_ok=True)
    url, fname = URLS[key]
    path = os.path.join(CACHE_DIR, fname)
    if not force and os.path.exists(path) and os.path.getsize(path) > 100:
        return path
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=45, context=CTX) as resp:
        data = resp.read()
    with open(path, "wb") as f:
        f.write(data)
    os.chmod(path, 0o644)
    return path


def col_to_idx(ref):
    m = re.match(r"([A-Z]+)", ref or "")
    if not m:
        return 0
    idx = 0
    for ch in m.group(1):
        idx = idx * 26 + (ord(ch) - 64)
    return idx - 1


def read_xlsx(path, sheet_filter=None):
    """Pure-stdlib streaming XLSX reader returning dict[sheet_name -> list[list[str]]]."""
    out = {}
    with zipfile.ZipFile(path) as zf:
        shared = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
            with zf.open("xl/sharedStrings.xml") as sf:
                for _, elem in ET.iterparse(sf, events=("end",)):
                    if elem.tag == ns + "si":
                        shared.append("".join(t.text or "" for t in elem.iter(ns + "t")))
                        elem.clear()
        wb = ET.fromstring(zf.read("xl/workbook.xml"))
        rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rid_map = {rel.attrib.get("Id"): rel.attrib.get("Target", "") for rel in rels}
        ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
        rns = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
        for sh in wb.findall(".//" + ns + "sheet"):
            name = sh.attrib.get("name")
            if sheet_filter and name not in sheet_filter:
                continue
            target = rid_map.get(sh.attrib.get(rns + "id"), "")
            sp = target.lstrip("/") if target.startswith("/") else (target if target.startswith("xl/") else "xl/" + target)
            if sp not in zf.namelist():
                continue
            rows = []
            with zf.open(sp) as sf:
                for _, elem in ET.iterparse(sf, events=("end",)):
                    if elem.tag == ns + "row":
                        rv = {}
                        mc = -1
                        for c in elem.findall(ns + "c"):
                            ci = col_to_idx(c.attrib.get("r", ""))
                            t = c.attrib.get("t", "")
                            v_el = c.find(ns + "v")
                            is_el = c.find(ns + "is")
                            val = ""
                            if t == "s" and v_el is not None and v_el.text is not None:
                                idx = int(v_el.text)
                                val = shared[idx] if idx < len(shared) else ""
                            elif t == "inlineStr" and is_el is not None:
                                val = "".join(x.text or "" for x in is_el.iter(ns + "t"))
                            elif v_el is not None and v_el.text is not None:
                                val = v_el.text
                            if val != "":
                                rv[ci] = val
                                if ci > mc:
                                    mc = ci
                        if rv:
                            rows.append([rv.get(i, "") for i in range(mc + 1)])
                        elem.clear()
            out[name] = rows
    return out


def excel_serial_to_date(val):
    try:
        n = int(float(val))
        return (datetime.date(1899, 12, 30) + datetime.timedelta(days=n)).isoformat()
    except Exception:
        return ""


def parse_float(val):
    if val is None:
        return None
    s = str(val).strip().replace(",", "")
    if not s or s.lower() in ("na", "n/a", "-", "null"):
        return None
    try:
        return float(s)
    except Exception:
        return None


# --- Spatial indexing (pure stdlib ray-casting + bounding box) ---

def point_in_ring(lon, lat, ring):
    inside = False
    n = len(ring)
    if n < 3:
        return False
    x1, y1 = ring[0][0], ring[0][1]
    for i in range(1, n + 1):
        x2, y2 = ring[i % n][0], ring[i % n][1]
        if ((y1 > lat) != (y2 > lat)):
            x_int = x1 + (lat - y1) * (x2 - x1) / (y2 - y1)
            if lon < x_int:
                inside = not inside
        x1, y1 = x2, y2
    return inside


def point_in_polygon(lon, lat, rings):
    if not rings or not point_in_ring(lon, lat, rings[0]):
        return False
    for hole in rings[1:]:
        if point_in_ring(lon, lat, hole):
            return False
    return True


def load_electorates():
    with open(ELECTORATES_GEOJSON, "r", encoding="utf-8") as f:
        gj = json.load(f)
    meta = {}
    polys = []
    for ft in gj["features"]:
        props = ft["properties"]
        key = props["key"]
        st_full = props["state"]
        st_abbr = STATE_FULL_TO_ABBR.get(st_full, st_full)
        meta[key] = {
            "key": key,
            "division": props["division"],
            "state": st_full,
            "state_abbr": st_abbr,
            "ced_code": props.get("ced_code", ""),
        }
        geom = ft["geometry"]
        gtype = geom["type"]
        poly_list = [geom["coordinates"]] if gtype == "Polygon" else geom["coordinates"]
        for rings in poly_list:
            outer = rings[0]
            xs = [p[0] for p in outer]
            ys = [p[1] for p in outer]
            polys.append((key, st_abbr, min(xs), max(xs), min(ys), max(ys), rings))
    return meta, polys


def locate_division(lon, lat, polys, allowed_states=None):
    for key, st_abbr, minx, maxx, miny, maxy, rings in polys:
        if allowed_states and st_abbr not in allowed_states:
            continue
        if minx <= lon <= maxx and miny <= lat <= maxy:
            if point_in_polygon(lon, lat, rings):
                return key
    return None


def load_poa_primary_ced():
    with open(POA_WEIGHTS_JSON, "r", encoding="utf-8") as f:
        weights = json.load(f)["weights"]
    primary = {}
    for poa, cmap in weights.items():
        if cmap:
            best_div = max(cmap.items(), key=lambda kv: kv[1])[0]
            primary[str(poa).zfill(4)] = best_div
    return primary


def load_poa_centroids():
    """Compute bounding-box/ring centroids for ASGS 2021 POAs from cached GeoJSON."""
    centroids = {}
    if not os.path.exists(POA_GEOJSON):
        return centroids
    with open(POA_GEOJSON, "r", encoding="utf-8") as f:
        gj = json.load(f)
    for ft in gj["features"]:
        geom = ft.get("geometry")
        if not geom:
            continue
        poa = str(ft["properties"].get("poa_code_2021", "")).zfill(4)
        gtype = geom["type"]
        poly_list = [geom["coordinates"]] if gtype == "Polygon" else geom["coordinates"]
        # pick largest outer ring by vertex count / bbox area for centroid
        best_ring = None
        best_area = -1.0
        for rings in poly_list:
            outer = rings[0]
            xs = [p[0] for p in outer]
            ys = [p[1] for p in outer]
            area = (max(xs) - min(xs)) * (max(ys) - min(ys))
            if area > best_area:
                best_area = area
                best_ring = outer
        if best_ring:
            lon = sum(p[0] for p in best_ring) / len(best_ring)
            lat = sum(p[1] for p in best_ring) / len(best_ring)
            centroids[poa] = (round(lat, 5), round(lon, 5))
    return centroids


# --- Parsers for Pillar 1: AIP TGP + WA + QLD + NSW/ACT ---

def parse_aip_tgp(path):
    sheets = read_xlsx(path, sheet_filter={"Petrol TGP", "Diesel TGP"})
    cities = ["Sydney", "Melbourne", "Brisbane", "Adelaide", "Perth", "Darwin", "Hobart", "National"]

    def extract_series(sheet_name):
        rows = sheets.get(sheet_name, [])
        series = []
        for row in rows[1:]:
            if not row or len(row) < 9:
                continue
            dt = excel_serial_to_date(row[0])
            if not dt or dt < "2004-01-01":
                continue
            vals = {}
            for i, city in enumerate(cities):
                v = parse_float(row[i + 1])
                if v is not None:
                    vals[city] = round(v, 1)
            if vals:
                series.append((dt, vals))
        series.sort(key=lambda x: x[0])
        return series

    ulp_s = extract_series("Petrol TGP")
    dsl_s = extract_series("Diesel TGP")
    latest_date = ulp_s[-1][0]
    latest_ulp = ulp_s[-1][1]
    latest_dsl = dsl_s[-1][1]

    # Sample weekly (every 5th trading day + exact latest) over the last 365 days
    cutoff = (datetime.date.fromisoformat(latest_date) - datetime.timedelta(days=366)).isoformat()
    ulp_12m = [x for x in ulp_s if x[0] >= cutoff]
    dsl_map = {dt: v for dt, v in dsl_s if dt >= cutoff}
    trend_12m = []
    for idx, (dt, uv) in enumerate(ulp_12m):
        if idx % 5 == 0 or idx == len(ulp_12m) - 1:
            dv = dsl_map.get(dt, {})
            trend_12m.append({
                "date": dt,
                "ulp_national_cpl": uv.get("National"),
                "diesel_national_cpl": dv.get("National"),
            })

    by_state = {}
    for st, city in STATE_TO_AIP_CITY.items():
        by_state[st] = {
            "terminal_city": city,
            "ulp_tgp_cpl": latest_ulp.get(city),
            "diesel_tgp_cpl": latest_dsl.get(city),
        }

    return {
        "latest_date": latest_date,
        "unit": "cents_per_litre_incl_excise_and_gst",
        "rows_parsed": len(ulp_s),
        "by_city": {
            city: {
                "ulp_tgp_cpl": latest_ulp.get(city),
                "diesel_tgp_cpl": latest_dsl.get(city),
            }
            for city in cities
        },
        "by_state": by_state,
        "trend_12m_national": trend_12m,
    }


def parse_wa_fuelwatch(ulp_path, dsl_path, polys, div_meta, poa_primary):
    today_iso = datetime.date.today().isoformat()
    ulp_stations = []
    dsl_stations = []

    def ingest(path, target_list, fuel_label):
        with open(path, "r", encoding="utf-8") as f:
            arr = json.load(f)
        for st in arr:
            prod = st.get("product") or {}
            if prod.get("isOutOfSupply"):
                continue
            price = parse_float(prod.get("priceToday"))
            if price is None or not (80.0 <= price <= 600.0):
                continue
            addr = st.get("address") or {}
            lat = parse_float(addr.get("latitude"))
            lon = parse_float(addr.get("longitude"))
            pc = str(addr.get("postCode") or "").strip().zfill(4)
            div = None
            if lat is not None and lon is not None:
                div = locate_division(lon, lat, polys, allowed_states={"WA"})
            if not div and pc in poa_primary:
                cand = poa_primary[pc]
                if div_meta.get(cand, {}).get("state_abbr") == "WA":
                    div = cand
            if not div:
                continue
            target_list.append({
                "div": div,
                "state": "WA",
                "station_id": "wa_" + str(st.get("id", "")),
                "name": (st.get("siteName") or "").strip(),
                "brand": (st.get("brandName") or "").strip(),
                "suburb": (addr.get("location") or "").strip().title(),
                "postcode": pc,
                "lat": round(lat, 6) if lat is not None else None,
                "lon": round(lon, 6) if lon is not None else None,
                "price_cpl": round(price, 1),
                "date": today_iso,
                "fuel_code": fuel_label,
            })

    ingest(ulp_path, ulp_stations, "ULP")
    ingest(dsl_path, dsl_stations, "DSL")
    return ulp_stations, dsl_stations


def parse_qld_csv(path, polys, div_meta, poa_primary):
    """Parse QLD Nov 2026 monthly CSV, keeping latest observation per station for ULP (Unleaded/e10) and Diesel."""
    # Map (site_id, bucket) -> (sort_key_dt, record)
    latest_ulp = {}
    latest_e10 = {}
    latest_dsl = {}

    def parse_dt(s):
        s = (s or "").strip()
        # format: DD/MM/YYYY HH:MM or YYYY-MM-DDTHH:MM:SS
        m = re.match(r"^(\d{2})/(\d{2})/(\d{4})\s+(\d{2}):(\d{2})", s)
        if m:
            dd, mm, yyyy, hh, mi = m.groups()
            return f"{yyyy}-{mm}-{dd} {hh}:{mi}", f"{yyyy}-{mm}-{dd}"
        m2 = re.match(r"^(\d{4}-\d{2}-\d{2})", s)
        if m2:
            return s, m2.group(1)
        return s, ""

    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            ftype = (row.get("Fuel_Type") or "").strip().lower()
            if ftype in ("unleaded", "ulp", "unleaded 91", "u91"):
                target = latest_ulp
                fcode = "U91"
            elif ftype in ("e10", "e10 unleaded"):
                target = latest_e10
                fcode = "E10"
            elif ftype == "diesel":
                target = latest_dsl
                fcode = "DL"
            else:
                continue

            raw_p = parse_float(row.get("Price"))
            if raw_p is None:
                continue
            cpl = raw_p / 10.0 if raw_p > 600.0 else raw_p
            if not (80.0 <= cpl <= 600.0):
                continue

            sid = (row.get("SiteId") or "").strip()
            if not sid:
                continue
            sort_dt, date_iso = parse_dt(row.get("TransactionDateutc"))
            prev = target.get(sid)
            if prev is not None and sort_dt < prev[0]:
                continue
            target[sid] = (sort_dt, {
                "site_id": sid,
                "name": (row.get("Site_Name") or "").strip(),
                "brand": (row.get("Site_Brand") or "").strip(),
                "suburb": (row.get("Site_Suburb") or "").strip().title(),
                "postcode": (row.get("Site_Post_Code") or "").strip().zfill(4),
                "lat": parse_float(row.get("Site_Latitude")),
                "lon": parse_float(row.get("Site_Longitude")),
                "price_cpl": round(cpl, 1),
                "date": date_iso,
                "fuel_code": fcode,
            })

    # Combine ULP (prefer Unleaded 91; fallback to E10 only if station has no Unleaded 91)
    combined_ulp = dict(latest_ulp)
    for sid, item in latest_e10.items():
        if sid not in combined_ulp:
            combined_ulp[sid] = item

    # Resolve division once per unique SiteId
    sid_to_div = {}
    all_recs = {}
    for d in (combined_ulp, latest_dsl):
        for sid, (_, rec) in d.items():
            if sid not in all_recs:
                all_recs[sid] = rec

    for sid, rec in all_recs.items():
        lat, lon, pc = rec["lat"], rec["lon"], rec["postcode"]
        div = None
        if lat is not None and lon is not None:
            div = locate_division(lon, lat, polys, allowed_states={"QLD"})
        if not div and pc in poa_primary:
            cand = poa_primary[pc]
            if div_meta.get(cand, {}).get("state_abbr") == "QLD":
                div = cand
        if div:
            sid_to_div[sid] = div

    def finalize(store):
        out = []
        for sid, (_, rec) in store.items():
            div = sid_to_div.get(sid)
            if not div:
                continue
            out.append({
                "div": div,
                "state": "QLD",
                "station_id": "qld_" + sid,
                "name": rec["name"],
                "brand": rec["brand"],
                "suburb": rec["suburb"],
                "postcode": rec["postcode"],
                "lat": round(rec["lat"], 6) if rec["lat"] is not None else None,
                "lon": round(rec["lon"], 6) if rec["lon"] is not None else None,
                "price_cpl": rec["price_cpl"],
                "date": rec["date"],
                "fuel_code": rec["fuel_code"],
            })
        return out

    return finalize(combined_ulp), finalize(latest_dsl)


def parse_nsw_act_xlsx(path, div_meta, poa_primary, poa_centroids):
    """Parse NSW+ACT FuelCheck Nov 2026 XLSX, keeping latest observation per (station, postcode)."""
    sheets = read_xlsx(path)
    rows = next(iter(sheets.values()))
    # Header: ServiceStationName, Address, Suburb, Postcode, Brand, FuelCode, PriceUpdatedDate, Price
    latest_u91 = {}
    latest_e10 = {}
    latest_dl = {}

    for row in rows[1:]:
        if len(row) < 8:
            continue
        fcode = (row[5] or "").strip().upper()
        if fcode == "U91":
            target = latest_u91
        elif fcode == "E10":
            target = latest_e10
        elif fcode == "DL":
            target = latest_dl
        else:
            continue

        price = parse_float(row[7])
        if price is None or not (80.0 <= price <= 600.0):
            continue
        ts = parse_float(row[6]) or 0.0
        name = (row[0] or "").strip()
        addr = (row[1] or "").strip()
        suburb = (row[2] or "").strip().title()
        pc = str(row[3] or "").strip()
        if "." in pc:
            pc = pc.split(".")[0]
        pc = pc.zfill(4)
        brand = (row[4] or "").strip()

        key = (name.lower(), pc)
        prev = target.get(key)
        if prev is not None and ts < prev[0]:
            continue
        target[key] = (ts, {
            "name": name,
            "address": addr,
            "suburb": suburb,
            "postcode": pc,
            "brand": brand,
            "price_cpl": round(price, 1),
            "date": excel_serial_to_date(ts) if ts > 0 else "2026-11-30",
            "fuel_code": fcode,
        })

    combined_ulp = dict(latest_u91)
    for k, v in latest_e10.items():
        if k not in combined_ulp:
            combined_ulp[k] = v

    def finalize(store):
        out = []
        for idx, ((_, pc), (_, rec)) in enumerate(store.items()):
            div = poa_primary.get(pc)
            if not div:
                continue
            st_abbr = div_meta.get(div, {}).get("state_abbr")
            # Keep strictly NSW and ACT divisions (avoid border VIC/QLD postcodes)
            if st_abbr not in ("NSW", "ACT"):
                continue
            cent = poa_centroids.get(pc)
            out.append({
                "div": div,
                "state": st_abbr,
                "station_id": f"{st_abbr.lower()}_{pc}_{idx}",
                "name": rec["name"],
                "brand": rec["brand"],
                "suburb": rec["suburb"],
                "postcode": pc,
                "lat": cent[0] if cent else None,
                "lon": cent[1] if cent else None,
                "price_cpl": rec["price_cpl"],
                "date": rec["date"],
                "fuel_code": rec["fuel_code"],
            })
        return out

    return finalize(combined_ulp), finalize(latest_dl)


# --- Parsers for Pillar 2: ATO Excise/FTC, Budget BP1 S5, BITRE Ch. 3 ---

def parse_ato_excise_table1(path):
    sheets = read_xlsx(path, sheet_filter={"Table 1"})
    rows = sheets["Table 1"]
    header = rows[1]
    # Find index for 2023–24 and 2024–25 (en-dash or hyphen)
    yr_idx = {}
    for i, h in enumerate(header):
        hs = h.strip().replace("\u2013", "-").replace("\u2014", "-")
        if re.match(r"^\d{4}-\d{2}$", hs):
            yr_idx[hs] = i

    def extract_year(fy):
        ci = yr_idx[fy]
        vals = {
            "petrol_ml": 0.0,
            "petrol_aud_m": 0.0,
            "diesel_ml": 0.0,
            "diesel_aud_m": 0.0,
            "other_petroleum_aud_m": 0.0,
            "crude_condensate_aud_m": 0.0,
        }
        for row in rows[2:22]:
            if len(row) <= ci:
                continue
            prod = (row[0] or "").strip().lower()
            unit = (row[1] or "").strip().lower()
            v = parse_float(row[ci]) or 0.0
            if prod == "petrol" and unit == "ml":
                vals["petrol_ml"] += v
            elif prod == "petrol" and unit == "$m":
                vals["petrol_aud_m"] += v
            elif prod == "diesel" and unit == "ml":
                vals["diesel_ml"] += v
            elif prod == "diesel" and unit == "$m":
                vals["diesel_aud_m"] += v
            elif prod.startswith("other petroleum") and unit == "$m":
                vals["other_petroleum_aud_m"] += v
            elif prod.startswith("crude") and unit == "$m":
                vals["crude_condensate_aud_m"] += v
        vals["gross_petroleum_excise_aud_m"] = round(
            vals["petrol_aud_m"] + vals["diesel_aud_m"] + vals["other_petroleum_aud_m"] + vals["crude_condensate_aud_m"],
            1,
        )
        for k in list(vals.keys()):
            vals[k] = round(vals[k], 1)
        return vals

    return {
        "fy2023_24": extract_year("2023-24"),
        "fy2024_25": extract_year("2024-25"),
    }


def parse_ato_ftc_table4(path):
    sheets = read_xlsx(path, sheet_filter={"Table 4"})
    rows = sheets["Table 4"]
    by_fy = {}
    for row in rows[2:]:
        if len(row) < 6:
            continue
        fy = row[0].strip().replace("\u2013", "-").replace("\u2014", "-")
        ind = row[1].strip()
        amt = parse_float(row[5])
        if amt is None:
            continue
        by_fy.setdefault(fy, {})
        by_fy[fy][ind] = by_fy[fy].get(ind, 0.0) + amt

    def summarize(fy):
        m = by_fy.get(fy, {})
        tot = sum(m.values())
        items = []
        for ind, val in sorted(m.items(), key=lambda kv: -kv[1]):
            clean_ind = re.sub(r"^[A-Za-z]\.\s*", "", ind)
            items.append({
                "industry": clean_ind,
                "aud_m": round(val / 1e6, 1),
                "share_pct": round((val / tot) * 100.0, 1) if tot > 0 else 0.0,
            })
        return {
            "total_ftc_paid_aud_m": round(tot / 1e6, 1),
            "by_industry": items,
        }

    return {
        "fy2023_24": summarize("2023-24"),
        "fy2024_25": summarize("2024-25"),
    }


def parse_budget_bp1_s5(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    header = [c.strip() for c in rows[0]]
    fuel_row = None
    total_excise_row = None
    for row in rows[1:]:
        if not row:
            continue
        lbl = row[0].strip().lower()
        if lbl == "fuel excise":
            fuel_row = row
        elif lbl == "total excise duty":
            total_excise_row = row

    series = {}
    for i in range(1, len(header)):
        col = header[i].replace(" ($m)", "").strip()
        # keep from 2019-20 through 2029-30 (est)
        if col >= "2019-20":
            v = parse_float(fuel_row[i]) if fuel_row and i < len(fuel_row) else None
            if v is not None:
                series[col] = round(v, 1)
    return {
        "source_table": "Budget 2026-27 BP1 Statement 5 Table 1 (Australian Government Cash Receipts)",
        "consolidated_revenue_note": (
            "Fuel excise flows into the Commonwealth Consolidated Revenue Fund (general revenue) "
            "and is not legally hypothecated to roads. The 2025-26 dip ($22.94B) reflects the temporary "
            "2026 fuel excise cut before returning to $27.80B in 2026-27."
        ),
        "fuel_excise_cash_receipts_aud_m": series,
    }


def parse_bitre_ch3(path):
    sheets = read_xlsx(path)
    t31 = sheets["Table 3.1a-l COMF"]
    t32 = sheets["Table 3.2 a-j COMF"]

    # Locate Table 3.1a (Commonwealth), 3.1b (State), 3.1c (Local), 3.1d (All Gov)
    state_cols = ["NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT"]

    def find_section_fy(rows, title_prefix, target_fy="2023-24"):
        in_sec = False
        for row in rows:
            first = (row[0] or "").strip() if row else ""
            if first.startswith(title_prefix):
                in_sec = True
                continue
            if in_sec and first.replace("\u2013", "-") == target_fy:
                return row
            if in_sec and first.startswith("Table 3.") and not first.startswith(title_prefix):
                break
        return None

    r_cth = find_section_fy(t31, "Table 3.1a")
    r_sta = find_section_fy(t31, "Table 3.1b")
    r_loc = find_section_fy(t31, "Table 3.1c")
    r_all = find_section_fy(t31, "Table 3.1d")

    # Note: 3.1a & 3.1d have 8 states + Other + Total (idx 10); 3.1b & 3.1c have 8 states + Total (idx 9)
    cth_tot = round(parse_float(r_cth[10]) or 0.0, 1)
    sta_tot = round(parse_float(r_sta[9]) or 0.0, 1)
    loc_tot = round(parse_float(r_loc[9]) or 0.0, 1)
    all_tot = round(parse_float(r_all[10]) or 0.0, 1)

    exp_by_state = {}
    for idx, st in enumerate(state_cols):
        c_v = round(parse_float(r_cth[idx + 1]) or 0.0, 1)
        s_v = round(parse_float(r_sta[idx + 1]) or 0.0, 1)
        l_v = round(parse_float(r_loc[idx + 1]) or 0.0, 1)
        t_v = round(parse_float(r_all[idx + 1]) or 0.0, 1)
        exp_by_state[st] = {
            "commonwealth_aud_m": c_v,
            "state_aud_m": s_v,
            "local_aud_m": l_v,
            "total_aud_m": t_v,
        }

    # Table 3.2a (2023-24 row)
    # Columns: 0=FY, 1=Net road petroleum excise, 2=FIRS, 3=PMV customs, 4='', 5=Rego, 6=Licence, 7=Stamp duty, 8=Parking, 9='', 10=Tolls
    r_tax = find_section_fy(t32, "3.2a")
    net_excise = round(parse_float(r_tax[1]) or 0.0, 1)
    pmv_customs = round(parse_float(r_tax[3]) or 0.0, 1)
    rego = round(parse_float(r_tax[5]) or 0.0, 1)
    licences = round(parse_float(r_tax[6]) or 0.0, 1)
    stamp_duty = round(parse_float(r_tax[7]) or 0.0, 1)
    parking = round(parse_float(r_tax[8]) or 0.0, 1)
    tolls = round(parse_float(r_tax[10]) or 0.0, 1)
    public_road_taxes = round(net_excise + pmv_customs + rego + licences + stamp_duty + parking, 1)
    taxes_plus_tolls = round(public_road_taxes + tolls, 1)

    # Table 3.2b (Gross excise + FTC check)
    r_32b = find_section_fy(t32, "3.2b")
    gross_32b = round(parse_float(r_32b[4]) or 0.0, 1) if r_32b and len(r_32b) > 4 else None
    ftc_32b = round(parse_float(r_32b[6]) or 0.0, 1) if r_32b and len(r_32b) > 6 else None

    return {
        "financial_year": "2023-24",
        "price_basis": "constant 2023-24 prices ($ million, CPI-adjusted)",
        "expenditure_by_tier_aud_m": {
            "commonwealth": cth_tot,
            "state_territory": sta_tot,
            "local_government": loc_tot,
            "total_public_road_spend": all_tot,
        },
        "expenditure_by_state_aud_m": exp_by_state,
        "taxes_and_charges_aud_m": {
            "commonwealth_net_road_petroleum_excise": net_excise,
            "commonwealth_pmv_customs_duty": pmv_customs,
            "state_vehicle_registration_fees": rego,
            "state_drivers_licence_fees": licences,
            "state_vehicle_stamp_duty": stamp_duty,
            "state_parking_levies": parking,
            "total_public_road_taxes": public_road_taxes,
            "road_tolls_public_and_private": tolls,
            "total_road_taxes_and_tolls": taxes_plus_tolls,
            "bitre_gross_petroleum_excise_check": gross_32b,
            "bitre_ftc_check": ftc_32b,
        },
        "reconciliation_aud_m": {
            "commonwealth_net_excise_minus_cth_road_spend": round(net_excise - cth_tot, 1),
            "all_gov_road_spend_minus_public_road_taxes": round(all_tot - public_road_taxes, 1),
            "all_gov_road_spend_minus_taxes_and_tolls": round(all_tot - taxes_plus_tolls, 1),
        },
    }


def main():
    print("Fetching / loading cached official keyless datasets...")
    paths = {k: fetch_cached(k) for k in URLS}

    print("Loading ASGS 2025 electorate boundaries & POA weights/centroids...")
    div_meta, polys = load_electorates()
    poa_primary = load_poa_primary_ced()
    poa_centroids = load_poa_centroids()

    print("Parsing AIP Daily Terminal Gate Prices...")
    wholesale_tgp = parse_aip_tgp(paths["aip_tgp"])

    print("Parsing WA FuelWatch live JSON (ULP & Diesel)...")
    wa_ulp, wa_dsl = parse_wa_fuelwatch(paths["wa_ulp"], paths["wa_dsl"], polys, div_meta, poa_primary)
    print(f"  WA mapped: {len(wa_ulp)} ULP stations, {len(wa_dsl)} Diesel stations")

    print("Parsing QLD Nov 2026 Fuel Price CSV...")
    qld_ulp, qld_dsl = parse_qld_csv(paths["qld_nov2026"], polys, div_meta, poa_primary)
    print(f"  QLD mapped: {len(qld_ulp)} ULP stations, {len(qld_dsl)} Diesel stations")

    print("Parsing NSW + ACT Nov 2026 FuelCheck XLSX...")
    nsw_ulp, nsw_dsl = parse_nsw_act_xlsx(paths["nsw_nov2026"], div_meta, poa_primary, poa_centroids)
    print(f"  NSW+ACT mapped: {len(nsw_ulp)} ULP stations, {len(nsw_dsl)} Diesel stations")

    all_ulp = wa_ulp + qld_ulp + nsw_ulp
    all_dsl = wa_dsl + qld_dsl + nsw_dsl

    # Group stations by division
    ulp_by_div = {}
    for st in all_ulp:
        ulp_by_div.setdefault(st["div"], []).append(st)
    dsl_by_div = {}
    for st in all_dsl:
        dsl_by_div.setdefault(st["div"], []).append(st)

    SOURCE_TAG_BY_STATE = {
        "WA": "wa_live_fuelwatch",
        "QLD": "qld_nov2026_fpp",
        "NSW": "nsw_act_nov2026_fuelcheck",
        "ACT": "nsw_act_nov2026_fuelcheck",
    }

    by_division_key = {}
    fuel_points = []
    station_covered_divs = 0
    all_ulp_prices = []

    for div_key in sorted(div_meta.keys()):
        meta = div_meta[div_key]
        st_abbr = meta["state_abbr"]
        tgp_info = wholesale_tgp["by_state"][st_abbr]
        tgp_ulp = tgp_info["ulp_tgp_cpl"]
        tgp_dsl = tgp_info["diesel_tgp_cpl"]

        u_list = ulp_by_div.get(div_key, [])
        d_list = dsl_by_div.get(div_key, [])

        if u_list:
            station_covered_divs += 1
            prices = sorted(s["price_cpl"] for s in u_list)
            all_ulp_prices.extend(prices)
            med_u = round(statistics.median(prices), 1)
            min_u = round(prices[0], 1)
            max_u = round(prices[-1], 1)
            spread_u = round(max_u - min_u, 1)
            margin_u = round(med_u - tgp_ulp, 1) if tgp_ulp is not None else None
            annual_save = round(((med_u - min_u) / 100.0) * 50.0 * 52.0, 0)

            # Top 5 cheapest local ULP stations
            u_sorted = sorted(u_list, key=lambda s: (s["price_cpl"], s["name"]))
            cheapest = []
            for s in u_sorted[:5]:
                cheapest.append({
                    "name": s["name"],
                    "brand": s["brand"],
                    "suburb": s["suburb"],
                    "postcode": s["postcode"],
                    "price_cpl": s["price_cpl"],
                    "margin_cpl": round(s["price_cpl"] - tgp_ulp, 1) if tgp_ulp is not None else None,
                    "date": s["date"],
                    "fuel_code": s["fuel_code"],
                })

            # Emit compact points for subdivision_index.json
            for s in u_list:
                if s["lat"] is not None and s["lon"] is not None:
                    fuel_points.append({
                        "div": div_key,
                        "lat": s["lat"],
                        "lon": s["lon"],
                        "name": s["name"],
                        "brand": s["brand"],
                        "suburb": s["suburb"],
                        "ulp_cpl": s["price_cpl"],
                        "margin_cpl": round(s["price_cpl"] - tgp_ulp, 1) if tgp_ulp is not None else None,
                    })

            if d_list:
                d_prices = [s["price_cpl"] for s in d_list]
                med_d = round(statistics.median(d_prices), 1)
                margin_d = round(med_d - tgp_dsl, 1) if tgp_dsl is not None else None
            else:
                med_d = None
                margin_d = None

            by_division_key[div_key] = {
                "division": meta["division"],
                "state": meta["state"],
                "state_abbr": st_abbr,
                "station_data_available": True,
                "source_tag": SOURCE_TAG_BY_STATE.get(st_abbr, "tgp_only"),
                "station_count": len(u_list),
                "ulp_median_cpl": med_u,
                "ulp_min_cpl": min_u,
                "ulp_max_cpl": max_u,
                "ulp_spread_cpl": spread_u,
                "state_tgp_ulp_cpl": tgp_ulp,
                "ulp_margin_above_tgp_cpl": margin_u,
                "diesel_station_count": len(d_list),
                "diesel_median_cpl": med_d,
                "state_tgp_diesel_cpl": tgp_dsl,
                "diesel_margin_above_tgp_cpl": margin_d,
                "annual_saving_cheapest_vs_median_aud": annual_save,
                "cheapest_stations": cheapest,
            }
        else:
            by_division_key[div_key] = {
                "division": meta["division"],
                "state": meta["state"],
                "state_abbr": st_abbr,
                "station_data_available": False,
                "source_tag": "tgp_only",
                "station_count": 0,
                "ulp_median_cpl": None,
                "ulp_min_cpl": None,
                "ulp_max_cpl": None,
                "ulp_spread_cpl": None,
                "state_tgp_ulp_cpl": tgp_ulp,
                "ulp_margin_above_tgp_cpl": None,
                "diesel_station_count": 0,
                "diesel_median_cpl": None,
                "state_tgp_diesel_cpl": tgp_dsl,
                "diesel_margin_above_tgp_cpl": None,
                "annual_saving_cheapest_vs_median_aud": None,
                "cheapest_stations": [],
            }

    # National bowser breakdown using observed median ULP across covered stations vs National AIP TGP
    nat_tgp_ulp = wholesale_tgp["by_city"]["National"]["ulp_tgp_cpl"]
    obs_retail_med = round(statistics.median(all_ulp_prices), 1)
    # AIP TGP includes 53.7 c/L excise + 10% GST on (wholesale_ex_tax + excise)
    wholesale_ex_tax = round((nat_tgp_ulp / 1.1) - EXCISE_CPL_AUG_2026, 1)
    gst_on_retail = round(obs_retail_med / 11.0, 1)
    gross_margin_incl_gst = round(obs_retail_med - nat_tgp_ulp, 1)
    gross_margin_ex_gst = round(gross_margin_incl_gst / 1.1, 1)

    bowser_breakdown_national = {
        "observed_median_retail_ulp_cpl": obs_retail_med,
        "national_aip_tgp_ulp_cpl": nat_tgp_ulp,
        "national_aip_tgp_date": wholesale_tgp["latest_date"],
        "wholesale_ex_tax_cpl": wholesale_ex_tax,
        "federal_excise_cpl": EXCISE_CPL_AUG_2026,
        "gst_cpl": gst_on_retail,
        "gross_retail_margin_ex_gst_cpl": gross_margin_ex_gst,
        "gross_retail_margin_incl_gst_cpl": gross_margin_incl_gst,
        "total_tax_share_pct": round(((EXCISE_CPL_AUG_2026 + gst_on_retail) / obs_retail_med) * 100.0, 1),
        "excise_effective_from": "2026-08-03",
        "formula_note": (
            "AIP Terminal Gate Price (TGP) already includes federal fuel excise (53.7 c/L from 3 Aug 2026) "
            "and 10% GST. Wholesale ex-tax = (TGP / 1.1) - 53.7; GST = Retail / 11; "
            "Gross retail margin (ex-GST) = (Retail - TGP) / 1.1."
        ),
    }

    print("Parsing ATO Excise Table 1, ATO FTC Table 4, Budget BP1 S5 & BITRE Yearbook 2025 Ch. 3...")
    ato_t1 = parse_ato_excise_table1(paths["ato_excise_t1"])
    ato_t4 = parse_ato_ftc_table4(paths["ato_ftc_t4"])
    budget_s5 = parse_budget_bp1_s5(paths["budget_s5_t1"])
    bitre_ch3 = parse_bitre_ch3(paths["bitre_ch3"])

    fy25_gross = ato_t1["fy2024_25"]["gross_petroleum_excise_aud_m"]
    fy25_ftc = ato_t4["fy2024_25"]["total_ftc_paid_aud_m"]

    excise_and_roads = {
        "statutory_rates_2026_27": {
            "effective_from": "2026-08-03",
            "petrol_diesel_excise_cpl": EXCISE_CPL_AUG_2026,
            "prior_temp_cut_1jul_2aug_2026_cpl": EXCISE_TEMP_CUT_CPL,
            "ftc_off_road_business_cpl": FTC_OFF_ROAD_CPL,
            "ftc_heavy_vehicles_public_roads_cpl": FTC_HEAVY_ROAD_CPL,
            "heavy_vehicle_road_user_charge_cpl": ROAD_USER_CHARGE_CPL,
            "cpi_indexation_factor_aug_2026": 1.020,
        },
        "ato_fy2024_25_excise": {
            **ato_t1["fy2024_25"],
            "total_ftc_paid_aud_m": fy25_ftc,
            "net_petroleum_excise_retained_aud_m": round(fy25_gross - fy25_ftc, 1),
            "ftc_share_of_gross_pct": round((fy25_ftc / fy25_gross) * 100.0, 1),
        },
        "ato_fy2023_24_excise": {
            **ato_t1["fy2023_24"],
            "total_ftc_paid_aud_m": ato_t4["fy2023_24"]["total_ftc_paid_aud_m"],
            "net_petroleum_excise_retained_aud_m": round(
                ato_t1["fy2023_24"]["gross_petroleum_excise_aud_m"] - ato_t4["fy2023_24"]["total_ftc_paid_aud_m"],
                1,
            ),
        },
        "ato_fy2024_25_ftc_by_industry": ato_t4["fy2024_25"]["by_industry"],
        "budget_bp1_s5_fuel_excise": budget_s5,
        "bitre_fy2023_24_roads_reconciliation": bitre_ch3,
    }

    payload = {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": [
            {
                "id": "wa_fuelwatch_live_json",
                "name": "WA FuelWatch Live JSON API (ULP & Diesel)",
                "url": URLS["wa_ulp"][0],
                "license": "WA Government Open Data (DEMIRS)",
                "period": datetime.date.today().isoformat(),
            },
            {
                "id": "qld_fuel_nov2026_csv",
                "name": "QLD Fuel Price Reporting Monthly CSV (November 2026)",
                "url": URLS["qld_nov2026"][0],
                "license": "CC BY 4.0 (Queensland Government)",
                "period": "2026-11",
            },
            {
                "id": "nsw_act_fuelcheck_nov2026_xlsx",
                "name": "NSW & ACT FuelCheck Monthly Price History XLSX (November 2026)",
                "url": URLS["nsw_nov2026"][0],
                "license": "CC BY-SA (NSW Fair Trading)",
                "period": "2026-11",
            },
            {
                "id": "aip_daily_tgp_xlsx",
                "name": "AIP Daily Terminal Gate Prices (7 Capitals + National Average)",
                "url": URLS["aip_tgp"][0],
                "license": "Australian Institute of Petroleum (ORIMA Research)",
                "period": wholesale_tgp["latest_date"],
            },
            {
                "id": "ato_taxstats_excise_t1_t4",
                "name": "ATO Taxation Statistics 2023-24 Excise Table 1 & Table 4 (FTC by Industry)",
                "url": URLS["ato_ftc_t4"][0],
                "license": "CC BY 3.0 AU (ATO)",
                "period": "FY 2024-25 actuals",
            },
            {
                "id": "budget_2026_27_bp1_s5",
                "name": "Commonwealth Budget 2026-27 BP1 Statement 5 Cash Receipts CSV",
                "url": URLS["budget_s5_t1"][0],
                "license": "CC BY 4.0 (Treasury)",
                "period": "2005-06 to 2029-30 (est)",
            },
            {
                "id": "bitre_yearbook_2025_ch3",
                "name": "BITRE Australian Infrastructure & Transport Statistics Yearbook 2025 Ch. 3",
                "url": URLS["bitre_ch3"][0],
                "license": "CC BY 3.0 AU (BITRE)",
                "period": "FY 2023-24 actuals",
            },
        ],
        "methodology_note": (
            "Station-level fuel prices combine keyless WA FuelWatch live JSON (today) with keyless November 2026 "
            "government price-history archives for QLD (exact lat/lon point-in-polygon) and NSW+ACT (primary ASGS 2025 "
            "CED per postcode via POA-to-CED weights). VIC (24h delayed Servo Saver API), SA (FPP API), and TAS "
            "(API.NSW FuelCheck v2) require free government API keys, while NT lacks a public developer REST API; "
            "all 55 VIC/SA/TAS/NT divisions are honestly flagged station_data_available=false with state AIP TGP only. "
            "Annual cheapest-vs-median savings assume 50L/week x 52 weeks (2,600L/year)."
        ),
        "coverage_summary": {
            "total_divisions": len(by_division_key),
            "station_covered_divisions": station_covered_divs,
            "tgp_only_divisions": len(by_division_key) - station_covered_divs,
            "states_with_station_data": ["WA", "QLD", "NSW", "ACT"],
            "states_tgp_only": ["VIC", "SA", "TAS", "NT"],
            "total_ulp_stations": len(all_ulp),
            "total_diesel_stations": len(all_dsl),
            "fuel_points_exported": len(fuel_points),
            "state_station_counts": {
                "WA": len(wa_ulp),
                "QLD": len(qld_ulp),
                "NSW": sum(1 for s in nsw_ulp if s["state"] == "NSW"),
                "ACT": sum(1 for s in nsw_ulp if s["state"] == "ACT"),
            },
        },
        "wholesale_tgp": wholesale_tgp,
        "bowser_breakdown_national": bowser_breakdown_national,
        "excise_and_roads": excise_and_roads,
        "by_division_key": by_division_key,
    }

    os.makedirs(os.path.dirname(OUT_MAIN), exist_ok=True)
    with open(OUT_MAIN, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    os.chmod(OUT_MAIN, 0o644)

    with open(OUT_POINTS, "w", encoding="utf-8") as f:
        json.dump(fuel_points, f, separators=(",", ":"), ensure_ascii=False)
    os.chmod(OUT_POINTS, 0o644)

    print(f"\nWrote {OUT_MAIN} ({os.path.getsize(OUT_MAIN)/1024:.1f} KB)")
    print(f"Wrote {OUT_POINTS} ({os.path.getsize(OUT_POINTS)/1024:.1f} KB, {len(fuel_points)} points)")
    print(f"Divisions: {station_covered_divs}/{len(by_division_key)} with station data")
    for dk in ("longman", "perth", "sydney", "canberra", "melbourne"):
        d = by_division_key[dk]
        print(
            f"  [{dk}] avail={d['station_data_available']} src={d['source_tag']} n={d['station_count']} "
            f"ULP med={d['ulp_median_cpl']} min={d['ulp_min_cpl']} max={d['ulp_max_cpl']} "
            f"TGP={d['state_tgp_ulp_cpl']} margin={d['ulp_margin_above_tgp_cpl']} "
            f"save/yr=${d['annual_saving_cheapest_vs_median_aud']}"
        )


if __name__ == "__main__":
    main()
