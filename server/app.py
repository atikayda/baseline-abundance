#!/usr/bin/env python3
"""
Baseline Abundance — Local Civic Web Server & API Proxy

Serves the open-source interactive Australian federal electorate map (Pure Vector SVG
default + optional OpenStreetMap ODbL tiles — zero proprietary basemaps) and exposes:
  - /data/divisions_dataset.json     (150 divisions + They Vote For You policy votes)
  - /data/electorates.geojson        (ABS ASGS 2025 CED vector polygons)
  - /data/compass_presets.json       (Evidence-cited Survival & Abundance compass presets)
  - /data/parliament_direct.json     (APH Parliamentary Handbook + Register of Interests)
  - /data/money_and_da.json          (AEC disclosures + AusTender OCDS + Moreton Bay DAs)
  - /api/hansard_fts                 (Local SQLite FTS5 Hansard search — instant, zero 500s)
  - /api/hansard                     (Live OpenAustralia Hansard + TVFY fallback)
  - /api/policy_divisions            (They Vote For You bill/division drill-down)
  - /api/planning                    (Live PlanningAlerts council DA lookup)
  - /api/health                      (Service & dataset readiness)

API keys are read from environment variables (`OPENAUST_KEY`, `THEYVOTE_KEY`, `PLANALERT_KEY`)
and are NEVER exposed to the browser.
"""

import html
import json
import os
import re
import sqlite3
import sys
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
        if path == "/api/hansard_fts":
            return self._handle_hansard_fts(qs)
        if path == "/api/hansard":
            return self._handle_hansard(qs)
        if path == "/api/planning":
            return self._handle_planning(qs)
        if path == "/api/policy_divisions":
            return self._handle_policy_divisions(qs)
        if path == "/api/health":
            db_path = DATA_DIR / "hansard_fts.sqlite"
            return self.send_json({
                "ok": True,
                "port": int(os.environ.get("PORT", "8770")),
                "has_openaust_key": bool(os.environ.get("OPENAUST_KEY")),
                "has_planalert_key": bool(os.environ.get("PLANALERT_KEY")),
                "has_theyvote_key": bool(os.environ.get("THEYVOTE_KEY")),
                "files": {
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
                },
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
        tv_key = os.environ.get("THEYVOTE_KEY")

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
                "Showing recent House of Representatives divisions via They Vote For You & OpenAustralia getDebates(date)."
            )

        related_divisions = []
        if upstream_note and tv_key:
            try:
                div_cache = CACHE_DIR / "tvfy_recent_reps_divisions.json"
                CACHE_DIR.mkdir(parents=True, exist_ok=True)
                if div_cache.exists():
                    all_divs = json.loads(div_cache.read_text(encoding="utf-8"))
                else:
                    div_url = (
                        "https://theyvoteforyou.org.au/api/v1/divisions.json?"
                        + urllib.parse.urlencode({
                            "key": tv_key,
                            "house": "representatives",
                            "start_date": "2025-01-01",
                        })
                    )
                    all_divs = fetch_json(div_url, timeout=25)
                    div_cache.write_text(json.dumps(all_divs), encoding="utf-8")

                q_terms = [w for w in re.split(r"\s+", query.lower()) if len(w) >= 3]
                matched_divs = [
                    d for d in (all_divs or [])
                    if not q_terms or any(t in (d.get("name") or "").lower() for t in q_terms)
                ]
                for d in matched_divs[:12]:
                    h = d.get("house", "representatives")
                    dt = d.get("date", "")
                    nm = d.get("number")
                    related_divisions.append({
                        "date": dt,
                        "name": d.get("name"),
                        "aye_votes": d.get("aye_votes"),
                        "no_votes": d.get("no_votes"),
                        "url": f"https://theyvoteforyou.org.au/divisions/{h}/{dt}/{nm}",
                        "oa_date_url": f"https://www.openaustralia.org.au/debates/?d={dt}",
                    })
            except Exception as fb_exc:
                upstream_note += f" (Fallback note: {fb_exc})"

        return self.send_json({
            "source": "OpenAustralia Hansard (openaustralia.org.au) & They Vote For You (theyvoteforyou.org.au)",
            "license": "Hansard: © Commonwealth of Australia (CC BY-NC-ND 3.0 AU); Platform metadata: CC BY-SA 2.5 AU / 4.0",
            "query": query,
            "person_id": person_id,
            "oa_search_url": oa_search_url,
            "oa_mp_url": oa_mp_url,
            "upstream_note": upstream_note,
            "total_results": total if total is not None else len(speeches),
            "speeches": speeches,
            "related_divisions": related_divisions,
        })

    def _open_planning_cache(self):
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_db = CACHE_DIR / "planning_cache.sqlite"
        conn = sqlite3.connect(str(cache_db), timeout=10)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS planning_cache (
                cache_key TEXT PRIMARY KEY,
                fetched_at REAL NOT NULL,
                payload_json TEXT NOT NULL
            )
            """
        )
        return conn

    def _handle_planning(self, qs: dict):
        postcode = (qs.get("postcode") or [""])[0].strip()
        lat = (qs.get("lat") or [""])[0].strip()
        lng = (qs.get("lng") or [""])[0].strip()
        radius = (qs.get("radius") or ["5000"])[0].strip()

        if postcode:
            cache_key = f"pc:{postcode}"
        elif lat and lng:
            try:
                rlat = f"{float(lat):.3f}"
                rlng = f"{float(lng):.3f}"
            except ValueError:
                rlat, rlng = lat, lng
            cache_key = f"geo:{rlat},{rlng},{radius}"
        else:
            return self.send_json({"error": "Provide postcode or lat/lng."}, 400)

        ttl_seconds = 86400  # 24-hour local SQLite cache
        now = time.time()
        stale_payload = None

        try:
            conn = self._open_planning_cache()
            row = conn.execute(
                "SELECT fetched_at, payload_json FROM planning_cache WHERE cache_key = ?",
                (cache_key,),
            ).fetchone()
            conn.close()
            if row:
                fetched_at, payload_json = row
                cached_obj = json.loads(payload_json)
                age_sec = max(0, int(now - fetched_at))
                if age_sec < ttl_seconds:
                    cached_obj["cached"] = True
                    cached_obj["cache_age_seconds"] = age_sec
                    return self.send_json(cached_obj, 200)
                stale_payload = cached_obj
                stale_payload["cache_age_seconds"] = age_sec
        except Exception:
            stale_payload = None

        pa_key = os.environ.get("PLANALERT_KEY")
        if not pa_key:
            if stale_payload is not None:
                stale_payload["cached"] = True
                stale_payload["stale_fallback"] = True
                return self.send_json(stale_payload, 200)
            return self.send_json({
                "source": "PlanningAlerts (planningalerts.org.au)",
                "license": "CC BY 3.0 AU — OpenAustralia Foundation",
                "query": {"postcode": postcode or None, "lat": lat or None, "lng": lng or None, "radius": radius},
                "count": 0,
                "category_counts": {},
                "applications": [],
                "cached": False,
                "note": "PLANALERT_KEY is not set in the server environment. Set PLANALERT_KEY (from planningalerts.org.au) or inspect the Direct State/Council DA feed above.",
            }, 200)

        params = {"key": pa_key, "count": "25"}
        if postcode:
            params["postcode"] = postcode
        else:
            params["lat"] = lat
            params["lng"] = lng
            params["radius"] = radius

        url = "https://api.planningalerts.org.au/applications.json?" + urllib.parse.urlencode(params)
        try:
            raw = fetch_json(url, timeout=20)
        except Exception as exc:
            if stale_payload is not None:
                stale_payload["cached"] = True
                stale_payload["stale_fallback"] = True
                stale_payload["note"] = f"Upstream PlanningAlerts temporarily unavailable ({exc}); serving cached results."
                return self.send_json(stale_payload, 200)
            is_429 = "429" in str(exc)
            return self.send_json({
                "source": "PlanningAlerts (planningalerts.org.au)",
                "license": "CC BY 3.0 AU — OpenAustralia Foundation",
                "query": {"postcode": postcode or None, "lat": lat or None, "lng": lng or None, "radius": radius},
                "count": 0,
                "category_counts": {},
                "applications": [],
                "cached": False,
                "rate_limited": is_429,
                "note": (
                    "PlanningAlerts API is temporarily rate-limiting requests (HTTP 429). Use the Direct State/Council DA feed above or retry shortly."
                    if is_429
                    else f"PlanningAlerts API temporarily unavailable ({exc}). Use the Direct State/Council DA feed above."
                ),
            }, 200)

        apps = []
        counts = {}
        if isinstance(raw, list):
            for item in raw:
                app = item.get("application", item) if isinstance(item, dict) else {}
                desc = (app.get("description") or "").strip()
                cat = classify_da(desc)
                counts[cat] = counts.get(cat, 0) + 1
                authority = app.get("authority") or {}
                auth_name = authority.get("full_name") if isinstance(authority, dict) else None
                app_id = app.get("id")
                apps.append({
                    "id": app_id,
                    "council_reference": app.get("council_reference"),
                    "address": app.get("address"),
                    "description": desc[:320] + ("..." if len(desc) > 320 else ""),
                    "category": cat,
                    "date_received": app.get("date_received") or app.get("date_scraped"),
                    "authority_name": auth_name,
                    "info_url": app.get("info_url"),
                    "planningalerts_url": f"https://www.planningalerts.org.au/applications/{app_id}" if app_id else None,
                    "rtk_search_url": (
                        "https://www.righttoknow.org.au/list/all?query=" + urllib.parse.quote(auth_name)
                        if auth_name
                        else None
                    ),
                    "lat": app.get("lat"),
                    "lng": app.get("lng"),
                })

        payload = {
            "source": "PlanningAlerts (planningalerts.org.au)",
            "license": "CC BY 3.0 AU — OpenAustralia Foundation",
            "query": {"postcode": postcode or None, "lat": lat or None, "lng": lng or None, "radius": radius},
            "count": len(apps),
            "category_counts": counts,
            "applications": apps,
            "cached": False,
            "cache_age_seconds": 0,
        }

        try:
            conn = self._open_planning_cache()
            conn.execute(
                "INSERT OR REPLACE INTO planning_cache (cache_key, fetched_at, payload_json) VALUES (?, ?, ?)",
                (cache_key, now, json.dumps(payload)),
            )
            conn.commit()
            conn.close()
        except Exception:
            pass

        return self.send_json(payload, 200)

    def _handle_policy_divisions(self, qs: dict):
        tv_key = os.environ.get("THEYVOTE_KEY")
        if not tv_key:
            return self.send_json({"error": "THEYVOTE_KEY not loaded in server environment."}, 500)

        policy_id = (qs.get("policy_id") or [""])[0].strip()
        if not policy_id.isdigit():
            return self.send_json({"error": "Valid numeric policy_id required."}, 400)

        pol_cache_dir = CACHE_DIR / "tvfy_policy_details"
        pol_cache_dir.mkdir(parents=True, exist_ok=True)
        cache_file = pol_cache_dir / f"{policy_id}.json"

        try:
            if cache_file.exists():
                raw = json.loads(cache_file.read_text(encoding="utf-8"))
            else:
                url = (
                    f"https://theyvoteforyou.org.au/api/v1/policies/{policy_id}.json"
                    f"?key={urllib.parse.quote(tv_key)}"
                )
                raw = fetch_json(url, timeout=25)
                cache_file.write_text(json.dumps(raw), encoding="utf-8")
        except Exception as exc:
            return self.send_json({"error": f"They Vote For You API error: {exc}"}, 502)

        divisions = []
        for pd in raw.get("policy_divisions") or []:
            div = pd.get("division") or {}
            house = div.get("house") or ""
            date = div.get("date") or ""
            number = div.get("number")
            div_url = (
                f"https://theyvoteforyou.org.au/divisions/{house}/{date}/{number}"
                if house and date and number is not None
                else f"https://theyvoteforyou.org.au/policies/{policy_id}"
            )
            divisions.append({
                "id": div.get("id"),
                "house": house,
                "date": date,
                "number": number,
                "name": div.get("name"),
                "aye_votes": div.get("aye_votes"),
                "no_votes": div.get("no_votes"),
                "policy_vote": pd.get("vote"),
                "strong": bool(pd.get("strong")),
                "url": div_url,
            })

        divisions.sort(key=lambda d: d.get("date") or "", reverse=True)
        reps_divs = [d for d in divisions if d["house"] == "representatives"]
        senate_count = len(divisions) - len(reps_divs)

        return self.send_json({
            "source": "They Vote For You (theyvoteforyou.org.au)",
            "license": "CC BY-SA 4.0 — OpenAustralia Foundation",
            "policy": {
                "id": raw.get("id"),
                "name": raw.get("name"),
                "description": raw.get("description"),
                "last_edited_at": raw.get("last_edited_at"),
                "url": f"https://theyvoteforyou.org.au/policies/{policy_id}",
            },
            "representatives_divisions": reps_divs[:25],
            "total_representatives_divisions": len(reps_divs),
            "total_senate_divisions": senate_count,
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
