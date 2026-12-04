#!/usr/bin/env python3
"""
openabundance.au — Local Civic Web Server & SQLite FTS5 Search

Serves the open-source explainer homepage (/), interactive 15-layer Australian
federal electorate map (/map — Pure Vector SVG default + optional OpenStreetMap
ODbL tiles), prebuilt official public datasets (/data/*.json), and:
  - /api/hansard_fts                 (Local SQLite FTS5 Hansard search — instant, keyless)
  - /api/hansard                     (Optional live OpenAustralia Hansard fallback if OPENAUST_KEY is set)
  - /api/health                      (Service & dataset readiness)

The server runs completely keyless using prebuilt datasets + local SQLite FTS5.
An optional OPENAUST_KEY environment variable enables the secondary live Hansard fallback
and is NEVER exposed to the browser.
"""

import html
import json
import os
import re
import sqlite3
import sys
import threading
import time
import urllib.parse
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data" / "processed"
CACHE_DIR = ROOT / "data" / "cache"
USER_AGENT = "baseline-abundance/1.0 (open-source Australian civic data viewer)"

_SUBDIVISION_LOCK = threading.Lock()
_SUBDIVISION_CACHE = {"mtime": None, "data": None}


def load_subdivision_index():
    fpath = DATA_DIR / "subdivision_index.json"
    if not fpath.exists():
        return None
    mtime = fpath.stat().st_mtime
    with _SUBDIVISION_LOCK:
        if _SUBDIVISION_CACHE["data"] is not None and _SUBDIVISION_CACHE["mtime"] == mtime:
            return _SUBDIVISION_CACHE["data"]
        data = json.loads(fpath.read_text(encoding="utf-8"))
        _SUBDIVISION_CACHE["mtime"] = mtime
        _SUBDIVISION_CACHE["data"] = data
        return data

# Transparent, inspectable keyword lexicons for Hansard speech topic tagging.
# Shown verbatim alongside original parliamentary quotes — never hidden scores.
HANSARD_LEXICONS = {
    "supply_and_investment": [
        "build", "supply", "invest", "renewable", "solar", "battery", "storage",
        "public housing", "social housing", "affordable", "medicare", "bulk bill",
        "tafe", "fee-free", "csiro", "research", "fibre", "public transport",
        "transparency", "integrity", "whistleblower", "clean energy", "grid",
        "infrastructure", "transmission", "apprentice", "housing", "hospital",
    ],
    "constraint_and_caution": [
        "oppose", "reject", "block", "burden", "red tape", "moratorium",
        "nuclear", "coal", "gas", "subsidy", "privatise", "privatize",
        "cut", "repeal", "delay", "inflationary", "costly", "tax hike",
        "cancel", "freeze", "cap",
    ],
}

DA_CATEGORIES = [
    ("Secondary / Modular Dwelling", [
        "secondary dwelling", "granny flat", "ancillary dwelling", "tiny house",
        "relocatable", "modular", "demountable", "dual occupancy",
    ]),
    ("Housing & Residential", [
        "dwelling", "residential", "townhouse", "apartment", "multi-unit",
        "multiple dwelling", "unit", "house", "home", "boarding house", "build to rent",
    ]),
    ("Subdivision & Land Reconfig", [
        "subdivision", "reconfiguring a lot", "reconfiguration", "lot", "boundary realignment",
        "community title", "strata",
    ]),
    ("Energy, Water & Infrastructure", [
        "solar", "battery", "substation", "stormwater", "sewer", "water",
        "telecommunications", "roadworks", "operational works", "ev charger", "microgrid",
    ]),
    ("Commercial & Industrial", [
        "commercial", "industrial", "warehouse", "retail", "shop", "office",
        "hotel", "motel", "childcare", "service station", "medical centre",
    ]),
]


def strip_html(raw: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", raw or "")
    txt = html.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def classify_da(description: str) -> str:
    low = (description or "").lower()
    for label, terms in DA_CATEGORIES:
        if any(t in low for t in terms):
            return label
    return "Other"


def tag_hansard_text(text: str) -> dict:
    low = (text or "").lower()
    matched = {}
    for bucket, terms in HANSARD_LEXICONS.items():
        hits = [t for t in terms if re.search(r"\b" + re.escape(t) + r"\b", low)]
        matched[bucket] = hits
    return matched


def fetch_json(url: str, timeout: int = 20):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def build_parlinfo_search_url(date: str = "", speaker: str = "", heading: str = "") -> str:
    parts = []
    if date:
        parts.append(date)
    if speaker:
        parts.append(speaker)
    elif heading:
        parts.append(heading[:80])
    q = " ".join(parts).strip() or "House of Representatives Hansard"
    return (
        "https://parlinfo.aph.gov.au/parlInfo/search/summary/summary.w3p;adv=yes;query="
        + urllib.parse.quote(q)
    )


def sanitize_fts_tokens(raw_query: str) -> list:
    tokens = re.findall(r"[A-Za-z0-9]+", (raw_query or "").lower())
    seen = set()
    out = []
    for tok in tokens:
        if len(tok) < 2:
            continue
        if tok not in seen:
            seen.add(tok)
            out.append(tok)
    return out[:10]


def make_excerpt(body: str, tokens: list, max_len: int = 440) -> str:
    text = re.sub(r"\s+", " ", (body or "")).strip()
    if len(text) <= max_len:
        return text
    if tokens:
        low = text.lower()
        first_pos = -1
        for tok in tokens:
            idx = low.find(tok)
            if idx != -1 and (first_pos == -1 or idx < first_pos):
                first_pos = idx
        if first_pos > 90:
            start = max(0, first_pos - 90)
            # snap to word boundary
            space_idx = text.find(" ", start)
            if space_idx != -1 and space_idx < first_pos:
                start = space_idx + 1
            snippet = text[start : start + max_len].strip()
            return ("..." if start > 0 else "") + snippet + ("..." if start + max_len < len(text) else "")
    return text[:max_len].strip() + "..."


def read_fts_meta(db_path: Path) -> dict:
    if not db_path.exists():
        return {}
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        tables = {r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        meta = {}
        if "meta" in tables:
            for row in cur.execute("SELECT key, value FROM meta").fetchall():
                meta[row["key"]] = row["value"]
        conn.close()
        return meta
    except Exception:
        return {}


class BaselineAbundanceHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def send_header(self, keyword, value):
        if keyword.lower() == "cache-control":
            self._has_cache_control = True
        super().send_header(keyword, value)

    def end_headers(self):
        if not getattr(self, "_has_cache_control", False):
            req_path = urllib.parse.urlparse(getattr(self, "path", "") or "").path.lower()
            if req_path.endswith((".html", ".js", ".css")):
                super().send_header("Cache-Control", "no-cache")
        self._has_cache_control = False
        super().end_headers()

    def send_json(self, payload: dict, status: int = 200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/favicon.ico":
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path in ("/", "/guide", "/guide/", "/guide.html"):
            return self._serve_html_file(WEB_DIR / "guide.html")
        if path in ("/map", "/map/", "/map.html", "/index.html"):
            return self._serve_html_file(WEB_DIR / "index.html")
        if path in ("/save", "/save/", "/save.html"):
            return self._serve_html_file(WEB_DIR / "save.html")
        if path.startswith("/topics/"):
            slug = path[len("/topics/"):].strip("/")
            if slug.endswith(".html"):
                slug = slug[:-5]
            if re.fullmatch(r"[a-z0-9-]+", slug):
                topic_file = WEB_DIR / "topics" / f"{slug}.html"
                if topic_file.is_file():
                    return self._serve_html_file(topic_file)
            self.send_error(404, "Topic page not found")
            return
        if path == "/data/divisions_dataset.json":
            return self._serve_data_file(DATA_DIR / "divisions_dataset.json")
        if path == "/data/electorates.geojson":
            return self._serve_data_file(DATA_DIR / "electorates.geojson")
        if path in ("/data/compass_presets.json", "/config/compass_presets.json"):
            return self._serve_optional_json(
                CONFIG_DIR / "compass_presets.json",
                fallback={"available": False, "presets": []},
            )
        if path == "/data/parliament_direct.json":
            return self._serve_optional_json(
                DATA_DIR / "parliament_direct.json",
                fallback={"available": False, "by_person_id": {}, "by_division_key": {}},
            )
        if path == "/data/money_and_da.json":
            return self._serve_optional_json(
                DATA_DIR / "money_and_da.json",
                fallback={
                    "available": False,
                    "aec": None,
                    "austender": None,
                    "moreton_bay_direct_das": None,
                },
            )
        if path == "/data/physical_energy.json":
            return self._serve_optional_json(
                DATA_DIR / "physical_energy.json",
                fallback={"available": False, "by_division_key": {}, "national_totals": {}},
            )
        if path == "/data/physical_housing.json":
            return self._serve_optional_json(
                DATA_DIR / "physical_housing.json",
                fallback={"available": False, "by_division_key": {}, "national_summary": {}},
            )
        if path == "/data/direct_votes.json":
            return self._serve_optional_json(
                DATA_DIR / "direct_votes.json",
                fallback={"available": False, "by_division_key": {}, "divisions_catalog": []},
            )
        if path == "/data/building_approvals.json":
            return self._serve_optional_json(
                DATA_DIR / "building_approvals.json",
                fallback={"available": False, "by_division_key": {}, "national_totals": {}},
            )
        if path == "/data/national_direct_das.json":
            return self._serve_optional_json(
                DATA_DIR / "national_direct_das.json",
                fallback={"available": False, "by_division_key": {}, "state_feeds_status": [], "national_summary": {}},
            )
        if path == "/data/health_env_integrity.json":
            return self._serve_optional_json(
                DATA_DIR / "health_env_integrity.json",
                fallback={
                    "available": False,
                    "by_division_key": {},
                    "ato_tax_transparency": None,
                    "oaic_foi": None,
                    "national_summary": {},
                },
            )
        if path == "/data/equity_survival.json":
            return self._serve_optional_json(
                DATA_DIR / "equity_survival.json",
                fallback={
                    "available": False,
                    "dss_by_division": None,
                    "wgea_gender_pay_gap": None,
                    "nger_emissions": None,
                },
            )
        if path == "/data/mobility_waits.json":
            return self._serve_optional_json(
                DATA_DIR / "mobility_waits.json",
                fallback={
                    "available": False,
                    "national_summary": {},
                    "da_wait_times_summary": {},
                    "by_division_key": {},
                },
            )
        if path == "/data/parliament_attention.json":
            return self._serve_optional_json(
                DATA_DIR / "parliament_attention.json",
                fallback={
                    "available": False,
                    "window": {},
                    "domain_summary": [],
                    "headline_findings": [],
                    "by_division_key": {},
                },
            )
        if path in ("/api/housing-living-floor", "/data/housing_living_floor.json"):
            return self._serve_optional_json(
                DATA_DIR / "housing_living_floor.json",
                fallback={
                    "available": False,
                    "rba_rates": {},
                    "wage_benchmarks": [],
                    "national_summary": {},
                    "state_macro_housing": {},
                    "by_division_key": {},
                },
            )
        if path in ("/api/income-labour", "/data/income_and_labour.json"):
            return self._serve_optional_json(
                DATA_DIR / "income_and_labour.json",
                fallback={
                    "available": False,
                    "national_summary": {},
                    "by_division_key": {},
                },
            )
        if path in ("/api/headline-vs-reality", "/data/headline_vs_reality.json"):
            return self._serve_optional_json(
                DATA_DIR / "headline_vs_reality.json",
                fallback={
                    "available": False,
                    "national_summary": {},
                    "national_macro": {},
                    "state_macro": {},
                    "blind_spots": [],
                    "by_division_key": {},
                },
            )
        if path in ("/api/medicare-health", "/data/medicare_health.json"):
            return self._serve_optional_json(
                DATA_DIR / "medicare_health.json",
                fallback={
                    "available": False,
                    "national_summary": {},
                    "correlations": {},
                    "by_division_key": {},
                },
            )
        if path in ("/api/education", "/data/education.json"):
            return self._serve_optional_json(
                DATA_DIR / "education.json",
                fallback={
                    "available": False,
                    "national_summary": {},
                    "state_benchmarks": {},
                    "by_division_key": {},
                },
            )
        if path in ("/api/bill-savers", "/data/bill_savers.json"):
            return self._serve_optional_json(
                DATA_DIR / "bill_savers.json",
                fallback={
                    "available": False,
                    "headline_summary": {},
                    "electricity_tariffs": {},
                    "aemo_wholesale_24h": {},
                    "banking_rates": {},
                    "broadband_mba": {},
                    "state_rebates": {},
                },
            )
        if path in ("/api/fuel-excise", "/data/fuel_and_excise.json"):
            return self._serve_optional_json(
                DATA_DIR / "fuel_and_excise.json",
                fallback={
                    "available": False,
                    "coverage_summary": {},
                    "wholesale_tgp": {},
                    "bowser_breakdown_national": {},
                    "excise_and_roads": {},
                    "by_division_key": {},
                },
            )
        if path in ("/api/food-prices", "/data/food_prices.json"):
            return self._serve_optional_json(
                DATA_DIR / "food_prices.json",
                fallback={
                    "available": False,
                    "national_summary": {},
                    "categories_national": [],
                    "by_state": {},
                    "farm_gate_vs_retail": {},
                    "regional_remote_basket": {},
                },
            )
        if path in ("/api/insurance", "/data/insurance.json"):
            return self._serve_optional_json(
                DATA_DIR / "insurance.json",
                fallback={
                    "available": False,
                    "national_summary": {},
                    "cpi_insurance": {},
                    "private_health_insurance": {},
                    "general_insurance": {},
                    "life_insurance": {},
                },
            )
        if path in ("/api/bills-spotlight", "/data/bills_spotlight.json"):
            return self._serve_optional_json(
                DATA_DIR / "bills_spotlight.json",
                fallback={
                    "available": False,
                    "window": {},
                    "absent_from_floor_gaps": {},
                    "spotlight_bills": [],
                    "by_division_key": {},
                },
            )
        if path in ("/api/upcoming-parliament", "/data/upcoming_parliament.json"):
            return self._serve_optional_json(
                DATA_DIR / "upcoming_parliament.json",
                fallback={
                    "available": False,
                    "next_sitting": None,
                    "upcoming_sittings": [],
                    "total_active_bills": 0,
                    "counts_by_domain": {},
                    "featured_upcoming_bills": [],
                    "all_bills": [],
                    "inquiries_total": 0,
                    "featured_inquiries": [],
                    "all_inquiries": [],
                },
            )
        if path in ("/api/insurance-providers", "/data/insurance_providers.json"):
            return self._serve_optional_json(
                DATA_DIR / "insurance_providers.json",
                fallback={
                    "available": False,
                    "headline_summary": {},
                    "private_health_pricing": {},
                    "private_health_funds_apra": {},
                    "life_insurers_apra": {},
                },
            )
        if path in ("/api/pay-gaps", "/data/pay_gaps.json"):
            return self._serve_optional_json(
                DATA_DIR / "pay_gaps.json",
                fallback={
                    "available": False,
                    "headline": {},
                    "pillar_1_gender": {},
                    "pillar_2_ethnicity_background": {},
                    "pillar_3_class_capital_area": {},
                    "by_division_key": {},
                },
            )
        if path in ("/api/pay-gaps/directory", "/data/pay_gaps_directory.json"):
            return self._serve_optional_json(
                DATA_DIR / "pay_gaps_directory.json",
                fallback={
                    "available": False,
                    "wgea_employers": [],
                    "ato_occupations": [],
                },
            )
        if path in ("/api/stats-registry", "/data/stats_registry.json"):
            return self._serve_optional_json(
                DATA_DIR / "stats_registry.json",
                fallback={
                    "available": False,
                    "generated_at": None,
                    "stat_count": 0,
                    "stats": {},
                },
            )
        if path in ("/api/parliament-semantic-review", "/data/parliament_semantic_review.json"):
            return self._serve_optional_json(
                DATA_DIR / "parliament_semantic_review.json",
                fallback={
                    "available": False,
                    "bills": [],
                    "substantive_non_bill_motions": [],
                },
            )
        if path.startswith("/api/subdivision/"):
            div_key = urllib.parse.unquote(path[len("/api/subdivision/"):]).strip().lower().strip("/")
            return self._handle_subdivision(div_key)
        if path == "/api/hansard_fts":
            return self._handle_hansard_fts(qs)
        if path == "/api/hansard":
            return self._handle_hansard(qs)
        if path == "/api/health":
            db_path = DATA_DIR / "hansard_fts.sqlite"
            files_map = {
                "divisions_dataset": (DATA_DIR / "divisions_dataset.json").exists(),
                "electorates_geojson": (DATA_DIR / "electorates.geojson").exists(),
                "compass_presets": (CONFIG_DIR / "compass_presets.json").exists(),
                "parliament_direct": (DATA_DIR / "parliament_direct.json").exists(),
                "hansard_fts": db_path.exists(),
                "money_and_da": (DATA_DIR / "money_and_da.json").exists(),
                "physical_energy": (DATA_DIR / "physical_energy.json").exists(),
                "physical_housing": (DATA_DIR / "physical_housing.json").exists(),
                "direct_votes": (DATA_DIR / "direct_votes.json").exists(),
                "building_approvals": (DATA_DIR / "building_approvals.json").exists(),
                "national_direct_das": (DATA_DIR / "national_direct_das.json").exists(),
                "health_env_integrity": (DATA_DIR / "health_env_integrity.json").exists(),
                "equity_survival": (DATA_DIR / "equity_survival.json").exists(),
                "mobility_waits": (DATA_DIR / "mobility_waits.json").exists(),
                "parliament_attention": (DATA_DIR / "parliament_attention.json").exists(),
                "housing_living_floor": (DATA_DIR / "housing_living_floor.json").exists(),
                "income_and_labour": (DATA_DIR / "income_and_labour.json").exists(),
                "headline_vs_reality": (DATA_DIR / "headline_vs_reality.json").exists(),
                "medicare_health": (DATA_DIR / "medicare_health.json").exists(),
                "education": (DATA_DIR / "education.json").exists(),
                "subdivision_index": (DATA_DIR / "subdivision_index.json").exists(),
                "bill_savers": (DATA_DIR / "bill_savers.json").exists(),
                "fuel_and_excise": (DATA_DIR / "fuel_and_excise.json").exists(),
                "food_prices": (DATA_DIR / "food_prices.json").exists(),
                "insurance": (DATA_DIR / "insurance.json").exists(),
                "bills_spotlight": (DATA_DIR / "bills_spotlight.json").exists(),
                "upcoming_parliament": (DATA_DIR / "upcoming_parliament.json").exists(),
                "insurance_providers": (DATA_DIR / "insurance_providers.json").exists(),
                "pay_gaps": (DATA_DIR / "pay_gaps.json").exists(),
                "pay_gaps_directory": (DATA_DIR / "pay_gaps_directory.json").exists(),
                "stats_registry": (DATA_DIR / "stats_registry.json").exists(),
                "parliament_semantic_review": (DATA_DIR / "parliament_semantic_review.json").exists(),
            }
            return self.send_json({
                "ok": True,
                "all_ok": all(files_map.values()),
                "port": int(os.environ.get("PORT", "8770")),
                "has_openaust_key": bool(os.environ.get("OPENAUST_KEY")),
                "files": files_map,
                "hansard_fts_meta": read_fts_meta(db_path),
            })

        return super().do_GET()

    def _serve_html_file(self, fpath: Path):
        if not fpath.exists():
            return self.send_json({"error": f"Missing {fpath.name}"}, 404)
        data = fpath.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def _serve_data_file(self, fpath: Path):
        if not fpath.exists():
            return self.send_json({"error": f"Missing {fpath.name}. Run pipeline/fetch_all.py first."}, 404)
        data = fpath.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _serve_optional_json(self, fpath: Path, fallback: dict):
        if not fpath.exists():
            return self.send_json(fallback, 200)
        try:
            data = fpath.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
        except Exception as exc:
            out = dict(fallback)
            out["error"] = str(exc)
            return self.send_json(out, 200)

    def _handle_subdivision(self, div_key: str):
        if not div_key or not re.fullmatch(r"[a-z0-9]+", div_key):
            return self.send_json({"error": "Invalid division key"}, 404)
        idx = load_subdivision_index()
        if idx is None:
            return self.send_json({"available": False, "error": "subdivision_index.json not built yet"}, 404)
        entry = (idx.get("by_division_key") or {}).get(div_key)
        if not entry:
            return self.send_json({"error": f"Unknown division key: {div_key}"}, 404)
        payload = {
            "available": True,
            "division_key": div_key,
            "division": entry.get("division"),
            "state": entry.get("state"),
            "metric_grain_map": idx.get("metric_grain_map") or {},
            "sa2": entry.get("sa2") or [],
            "poa": entry.get("poa") or [],
            "sa3": entry.get("sa3") or [],
            "hospitals": entry.get("hospitals") or [],
            "schools": entry.get("schools") or [],
            "fuel": entry.get("fuel") or [],
            "spreads": entry.get("spreads") or {},
        }
        return self.send_json(payload, 200)

    def _handle_hansard_fts(self, qs: dict):
        q = (qs.get("q") or qs.get("query") or [""])[0].strip()
        person_id = (qs.get("person_id") or [""])[0].strip()
        speaker = (qs.get("speaker") or [""])[0].strip()
        scope = (qs.get("scope") or ["auto"])[0].strip().lower()
        try:
            limit = max(1, min(int((qs.get("limit") or ["15"])[0]), 40))
        except ValueError:
            limit = 15

        oa_search_url = (
            "https://www.openaustralia.org.au/search/?"
            + urllib.parse.urlencode({
                "s": q or "housing",
                **({"pid": person_id} if person_id else {}),
            })
        )
        oa_mp_url = (
            f"https://www.openaustralia.org.au/mp/?p={urllib.parse.quote(person_id)}"
            if person_id
            else "https://www.openaustralia.org.au/"
        )

        db_path = DATA_DIR / "hansard_fts.sqlite"
        if not db_path.exists():
            return self.send_json({
                "available": False,
                "source": "Local OpenAustralia XML Hansard Index (SQLite FTS5)",
                "license": "Hansard: © Commonwealth of Australia (CC BY-NC-ND 3.0 AU); OpenAustralia XML metadata: CC BY-SA 2.5 AU",
                "query": q,
                "person_id": person_id,
                "oa_search_url": oa_search_url,
                "oa_mp_url": oa_mp_url,
                "note": "Local Hansard FTS5 index (hansard_fts.sqlite) has not been generated yet. Run pipeline/ingest_openaustralia_xml.py or use the live OpenAustralia fallback below.",
                "meta": {},
                "mp_speeches": [],
                "house_speeches": [],
                "speeches": [],
                "divisions": [],
            }, 200)

        tokens = sanitize_fts_tokens(q)
        fts_and = " AND ".join(f'"{t}"' for t in tokens) if tokens else ""
        fts_or = " OR ".join(f'"{t}"' for t in tokens) if tokens else ""

        mp_speeches = []
        house_speeches = []
        divisions = []
        mp_recent_votes = []
        meta = {}
        query_note = None

        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()

            tables = {r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            if "meta" in tables:
                for row in cur.execute("SELECT key, value FROM meta").fetchall():
                    meta[row["key"]] = row["value"]

            # Inspect speeches columns so we remain resilient across schema variants
            speech_cols = {
                r[1] for r in cur.execute("PRAGMA table_info(speeches)").fetchall()
            } if "speeches" in tables else set()

            def format_speech(row, match_scope: str) -> dict:
                d = dict(row)
                body = strip_html(d.get("body") or "")
                heading = strip_html(d.get("heading") or "House of Representatives Debate")
                dt = d.get("date") or ""
                sp_name = d.get("speaker_name") or ""
                oa_url = d.get("openaustralia_url") or (
                    f"https://www.openaustralia.org.au/debates/?d={dt}" if dt else oa_mp_url
                )
                parlinfo = d.get("parlinfo_url") or build_parlinfo_search_url(dt, sp_name, heading)
                return {
                    "gid": d.get("gid"),
                    "date": dt,
                    "person_id": d.get("person_id"),
                    "speaker_name": sp_name,
                    "heading": heading,
                    "excerpt": make_excerpt(body, tokens),
                    "openaustralia_url": oa_url,
                    "source_url": oa_url,
                    "parlinfo_url": parlinfo,
                    "lexicon_matches": tag_hansard_text(f"{heading} {body}"),
                    "scope": match_scope,
                }

            def run_speech_query(fts_expr: str, filter_person: bool, max_rows: int) -> list:
                if "speeches" not in tables:
                    return []
                where_clauses = []
                params = []

                if filter_person and (person_id or speaker):
                    p_sub = []
                    if person_id:
                        p_sub.append("s.person_id = ?")
                        params.append(person_id)
                        p_sub.append("s.person_id LIKE ?")
                        params.append(f"%/{person_id}")
                    if speaker:
                        p_sub.append("LOWER(s.speaker_name) LIKE ?")
                        params.append(f"%{speaker.lower()}%")
                    where_clauses.append("(" + " OR ".join(p_sub) + ")")

                if fts_expr and "speeches_fts" in tables:
                    where_clauses.append("speeches_fts MATCH ?")
                    params.append(fts_expr)
                    where_sql = "WHERE " + " AND ".join(where_clauses)
                    sql = f"""
                        SELECT s.*
                        FROM speeches_fts
                        JOIN speeches s ON s.rowid = speeches_fts.rowid
                        {where_sql}
                        ORDER BY s.date DESC, bm25(speeches_fts)
                        LIMIT ?
                    """
                    params.append(max_rows)
                    return cur.execute(sql, params).fetchall()
                else:
                    if tokens:
                        like_sub = []
                        for t in tokens[:4]:
                            like_sub.append("(LOWER(s.body) LIKE ? OR LOWER(s.heading) LIKE ?)")
                            params.extend([f"%{t}%", f"%{t}%"])
                        where_clauses.append("(" + " AND ".join(like_sub) + ")")
                    where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
                    sql = f"SELECT s.* FROM speeches s {where_sql} ORDER BY s.date DESC LIMIT ?"
                    params.append(max_rows)
                    return cur.execute(sql, params).fetchall()

            # 1) MP-scoped search (when person_id or speaker provided and scope != 'house')
            if (person_id or speaker) and scope != "house":
                rows = run_speech_query(fts_and, filter_person=True, max_rows=limit)
                if not rows and fts_or and len(tokens) > 1:
                    rows = run_speech_query(fts_or, filter_person=True, max_rows=limit)
                mp_speeches = [format_speech(r, "mp") for r in rows]

                # Also check recent speeches by this MP regardless of query if query had 0 MP hits
                if not mp_speeches:
                    recent_mp_rows = run_speech_query("", filter_person=True, max_rows=5) if tokens else []
                    date_range = (
                        f' ({meta.get("earliest_date", "")} to {meta.get("latest_date", "")})'
                        if meta.get("earliest_date") and meta.get("latest_date")
                        else ""
                    )
                    mp_label = speaker or f"person {person_id}"
                    if recent_mp_rows:
                        query_note = (
                            f'No speeches by {mp_label} matched "{q}" in the latest '
                            f'{meta.get("sitting_days_indexed", "indexed")} sitting days{date_range}. '
                            "Showing recent speeches by this MP and House-wide debates matching your topic."
                        )
                        mp_speeches = [format_speech(r, "mp_recent") for r in recent_mp_rows]
                    else:
                        query_note = (
                            f'No floor speeches recorded for {mp_label} in the latest '
                            f'{meta.get("sitting_days_indexed", "indexed")} sitting days{date_range}. '
                            "Showing House-wide Hansard debates matching your topic (and recorded division votes where available)."
                        )

            # 2) House-wide search (always fetched when scope=='house' or MP hits < 5)
            if scope == "house" or len(mp_speeches) < 5 or not (person_id or speaker):
                h_rows = run_speech_query(fts_and, filter_person=False, max_rows=limit)
                if not h_rows and fts_or and len(tokens) > 1:
                    h_rows = run_speech_query(fts_or, filter_person=False, max_rows=limit)
                seen_gids = {s["gid"] for s in mp_speeches if s.get("gid")}
                house_speeches = [
                    format_speech(r, "house")
                    for r in h_rows
                    if dict(r).get("gid") not in seen_gids
                ][:limit]

            # 3) Divisions table search (optionally annotated with MP's vote from division_votes)
            mp_vote_by_div = {}
            mp_recent_votes = []
            if "division_votes" in tables and (person_id or speaker):
                v_where = []
                v_params = []
                if person_id:
                    v_where.append("dv.person_id = ?")
                    v_params.append(person_id)
                if speaker:
                    v_where.append("LOWER(dv.speaker_name) LIKE ?")
                    v_params.append(f"%{speaker.lower()}%")
                v_rows = cur.execute(
                    f"""
                    SELECT dv.division_gid, dv.vote, d.date, d.heading, d.aye_count, d.no_count, d.openaustralia_url
                    FROM division_votes dv
                    LEFT JOIN divisions d ON d.gid = dv.division_gid
                    WHERE {' OR '.join(v_where)}
                    ORDER BY d.date DESC
                    LIMIT 15
                    """,
                    v_params,
                ).fetchall()
                for vr in v_rows:
                    vd = dict(vr)
                    mp_vote_by_div[vd["division_gid"]] = vd.get("vote")
                    dt = vd.get("date") or ""
                    mp_recent_votes.append({
                        "gid": vd.get("division_gid"),
                        "date": dt,
                        "heading": strip_html(vd.get("heading") or "Division"),
                        "mp_vote": vd.get("vote"),
                        "aye_count": vd.get("aye_count"),
                        "no_count": vd.get("no_count"),
                        "openaustralia_url": vd.get("openaustralia_url") or (
                            f"https://www.openaustralia.org.au/debates/?d={dt}" if dt else "https://www.openaustralia.org.au/"
                        ),
                        "parlinfo_url": build_parlinfo_search_url(dt, speaker, vd.get("heading") or ""),
                    })

            if "divisions" in tables:
                div_cols = {r[1] for r in cur.execute("PRAGMA table_info(divisions)").fetchall()}
                if tokens:
                    d_where = " OR ".join("LOWER(heading) LIKE ?" for _ in tokens)
                    d_params = [f"%{t}%" for t in tokens] + [12]
                    d_rows = cur.execute(
                        f"SELECT * FROM divisions WHERE {d_where} ORDER BY date DESC LIMIT ?",
                        d_params,
                    ).fetchall()
                else:
                    d_rows = cur.execute(
                        "SELECT * FROM divisions ORDER BY date DESC LIMIT 12"
                    ).fetchall()
                for r in d_rows:
                    d = dict(r)
                    dt = d.get("date") or ""
                    oa_url = d.get("openaustralia_url") or (
                        f"https://www.openaustralia.org.au/debates/?d={dt}" if dt else "https://www.openaustralia.org.au/"
                    )
                    divisions.append({
                        "gid": d.get("gid"),
                        "date": dt,
                        "heading": strip_html(d.get("heading") or "Division"),
                        "aye_count": d.get("aye_count") if "aye_count" in div_cols else d.get("aye_votes"),
                        "no_count": d.get("no_count") if "no_count" in div_cols else d.get("no_votes"),
                        "mp_vote": mp_vote_by_div.get(d.get("gid")),
                        "openaustralia_url": oa_url,
                        "parlinfo_url": build_parlinfo_search_url(dt, "", d.get("heading") or ""),
                    })

            conn.close()
        except Exception as exc:
            query_note = f"Local SQLite FTS5 query note: {exc}"

        combined = mp_speeches if scope == "mp" else (house_speeches if scope == "house" else (mp_speeches + house_speeches)[:limit])

        return self.send_json({
            "available": True,
            "source": "Local OpenAustralia XML Hansard Index (SQLite FTS5)",
            "license": "Hansard: © Commonwealth of Australia (CC BY-NC-ND 3.0 AU); OpenAustralia XML metadata: CC BY-SA 2.5 AU",
            "query": q,
            "person_id": person_id,
            "speaker": speaker,
            "scope": scope,
            "oa_search_url": oa_search_url,
            "oa_mp_url": oa_mp_url,
            "note": query_note,
            "meta": meta,
            "mp_speeches": mp_speeches,
            "house_speeches": house_speeches,
            "speeches": combined,
            "divisions": divisions,
            "mp_recent_votes": mp_recent_votes,
            "total_results": len(combined),
        }, 200)

    def _handle_hansard(self, qs: dict):
        oa_key = os.environ.get("OPENAUST_KEY")

        person_id = (qs.get("person_id") or [""])[0].strip()
        query = (qs.get("query") or qs.get("q") or ["housing"])[0].strip()
        try:
            num = min(int((qs.get("num") or ["8"])[0]), 20)
        except ValueError:
            num = 8

        oa_search_url = (
            "https://www.openaustralia.org.au/search/?"
            + urllib.parse.urlencode({"s": query, **({"pid": person_id} if person_id else {})})
        )
        oa_mp_url = f"https://www.openaustralia.org.au/mp/?p={person_id}" if person_id else "https://www.openaustralia.org.au/"

        if not oa_key:
            return self.send_json({
                "source": "OpenAustralia Hansard (openaustralia.org.au)",
                "license": "Hansard: © Commonwealth of Australia (CC BY-NC-ND 3.0 AU)",
                "query": query,
                "person_id": person_id,
                "oa_search_url": oa_search_url,
                "oa_mp_url": oa_mp_url,
                "upstream_note": "OPENAUST_KEY is not loaded in server environment. Use local SQLite FTS5 search or open OpenAustralia links directly.",
                "total_results": 0,
                "speeches": [],
                "related_divisions": [],
            }, 200)

        params = {
            "key": oa_key,
            "output": "js",
            "search": query,
            "order": "d",
            "num": str(num),
        }
        if person_id:
            params["person"] = person_id

        url = "https://www.openaustralia.org.au/api/getHansard?" + urllib.parse.urlencode(params)
        upstream_note = None
        speeches = []
        total = None

        try:
            raw = fetch_json(url, timeout=15)
            rows = raw.get("rows") if isinstance(raw, dict) else []
            for r in (rows or []):
                body = strip_html(r.get("body", ""))
                listurl = r.get("listurl") or ""
                source_url = (
                    f"https://www.openaustralia.org.au{listurl}"
                    if listurl.startswith("/")
                    else listurl or oa_mp_url
                )
                parent = r.get("parent") or {}
                heading = strip_html(parent.get("body", "")) or r.get("major", "Hansard")
                dt = r.get("hdate", "")
                speeches.append({
                    "date": dt,
                    "heading": heading,
                    "excerpt": body[:500] + ("..." if len(body) > 500 else ""),
                    "source_url": source_url,
                    "parlinfo_url": r.get("source_url") or build_parlinfo_search_url(dt, "", heading),
                    "lexicon_matches": tag_hansard_text(body),
                })
            if isinstance(raw, dict) and isinstance(raw.get("info"), dict):
                total = raw["info"].get("total_results")
        except Exception as exc:
            upstream_note = (
                f"OpenAustralia's live full-text API returned an upstream error ({exc}). "
                "Use the local SQLite FTS5 Hansard search or open OpenAustralia links directly."
            )

        return self.send_json({
            "source": "OpenAustralia Hansard (openaustralia.org.au)",
            "license": "Hansard: © Commonwealth of Australia (CC BY-NC-ND 3.0 AU)",
            "query": query,
            "person_id": person_id,
            "oa_search_url": oa_search_url,
            "oa_mp_url": oa_mp_url,
            "upstream_note": upstream_note,
            "total_results": total if total is not None else len(speeches),
            "speeches": speeches,
            "related_divisions": [],
        })

    def log_message(self, fmt, *args):
        sys.stderr.write(f"[baseline-abundance] {self.address_string()} - {fmt % args}\n")


class CivicHTTPServer(ThreadingHTTPServer):
    request_queue_size = 128
    allow_reuse_address = True
    daemon_threads = True


def main():
    port = int(os.environ.get("PORT", "8770"))
    host = os.environ.get("HOST", "127.0.0.1")
    server = CivicHTTPServer((host, port), BaselineAbundanceHandler)
    print(f"Baseline Abundance running at http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")


if __name__ == "__main__":
    main()
