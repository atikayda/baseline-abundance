#!/usr/bin/env python3
"""Fetch official upcoming Federal Parliament sittings, active bills, and open Senate inquiries.

Ingests 3 keyless HTTP 200 Parliament of Australia (aph.gov.au) feeds:
  1. 2027 Parliamentary Sitting Calendar iCal (.ics)
  2. APH Bills before Parliament (paginated HTML -> all active House & Senate bills)
  3. APH Senate New Committee Inquiries RSS XML

Caches raw downloads under data/cache/upcoming_parliament/ and writes:
  - data/processed/upcoming_parliament.json (mode 0644)
"""

from __future__ import annotations

import argparse
import email.utils
import html as html_lib
import json
import os
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from collections import OrderedDict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.common import (
    PROCESSED_DIR,
    atomic_write_json,
    fetch_cached_bytes,
    get_cache_path,
    utc_now_iso,
)

APH_BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-AU,en;q=0.9",
}

SITTING_CALENDAR_ICS_URL = (
    "https://static.aph.gov.au/-/media/05_About_Parliament/58_Sitting_Calendars/2026/Parliamentary_Sittings_2027.ics"
)
BILLS_BEFORE_PARLIAMENT_URL = (
    "https://www.aph.gov.au/Parliamentary_Business/Bills_Legislation/Bills_before_Parliament?ps=100&st=2&sr=1"
)
SENATE_NEW_INQUIRIES_RSS_URL = "https://www.aph.gov.au/senate/rss/new_inquiries"

OUTPUT_PATH = PROCESSED_DIR / "upcoming_parliament.json"
CACHE_TTL_SECONDS = 12 * 3600

DOMAIN_ORDER: List[str] = [
    "housing",
    "medical",
    "education",
    "energy_water",
    "safety_net",
    "cost_of_living_tax",
    "integrity",
    "other",
]

DOMAIN_RULES: Dict[str, List[str]] = OrderedDict(
    [
        (
            "housing",
            [
                "housing",
                "family homes",
                "home buyer",
                "first home",
                "mortgage",
                "rent ",
                "rental",
                "renter",
                "homeless",
                "build to rent",
                "social housing",
                "public housing",
                "tenancy",
                "residential",
            ],
        ),
        (
            "medical",
            [
                "health",
                "medicare",
                "medicine",
                "pharmaceutical",
                "pbs",
                "hospital",
                "aged care",
                "mental health",
                "therapeutic goods",
                "medical",
                "dental",
                "clinic",
                "tobacco",
                "vaping",
                "veterans' healthcare",
            ],
        ),
        (
            "education",
            [
                "universit",
                "education",
                "school",
                "student",
                "hecs",
                "help debt",
                "tafe",
                "childcare",
                "early childhood",
                "vocational",
                "skills",
                "apprenticeship",
            ],
        ),
        (
            "energy_water",
            [
                "energy",
                "electricity",
                "gas ",
                "gas reservation",
                "renewable",
                "solar",
                "battery",
                "climate",
                "carbon",
                "emissions",
                "water",
                "murray-darling",
                "river",
                "environment",
                "biodiversity",
                "native forest",
                "deforestation",
                "safeguard",
                "fuel efficiency",
                "offshore",
            ],
        ),
        (
            "safety_net",
            [
                "ndis",
                "disability",
                "child support",
                "family assistance",
                "social security",
                "social services",
                "pension",
                "jobseeker",
                "carer",
                "veterans",
                "paid parental",
                "domestic violence",
                "financial abuse",
            ],
        ),
        (
            "cost_of_living_tax",
            [
                "tax",
                "treasury",
                "superannuation",
                "fair super",
                "competition",
                "consumer",
                "supermarket",
                "grocery",
                "fuel excise",
                "banking",
                "banks ",
                "insurance",
                "cost of living",
                "wages",
                "workplace",
                "fair work",
                "financial",
                "cash distribution",
                "payday",
                "widows and spouses",
                "appropriation",
                "budget",
            ],
        ),
        (
            "integrity",
            [
                "whistleblower",
                "electoral",
                "anti-corruption",
                "corruption",
                "integrity",
                "freedom of information",
                "foi",
                "transparency",
                "lobby",
                "political donation",
                "truth in political",
                "accountability",
                "consultation",
                "audit",
                "parliamentary standards",
                "privacy",
                "public interest disclosure",
            ],
        ),
    ]
)


def _clean_text(text: str) -> str:
    """Strip HTML tags, unescape entities, collapse whitespace, and remove em/en dashes."""
    if not text:
        return ""
    s = re.sub(r"<[^>]+>", " ", text)
    s = html_lib.unescape(s)
    s = re.sub(r"\s*[—–]\s*", " - ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


ENERGY_WATER_EXCLUSIONS_RE = re.compile(
    r"\b(?:online\s+environment|construction\s+forestry\s+manufacturing\s+and\s+energy\s+union|cfmeu)\b",
    re.I,
)

STEM_WORD_PATTERNS: Dict[str, str] = {
    "universit": r"\buniversit\w*\b",
    "health": r"\bhealth(?:care)?\b",
    "tax": r"\btax(?:es|ation)?\b",
    "lobby": r"\blobb(?:y|ying|yists?)\b",
    "school": r"\bschools?\b",
    "hospital": r"\bhospitals?\b",
    "student": r"\bstudents?\b",
    "medicine": r"\bmedicines?\b",
    "wage": r"\bwages?\b",
    "wages": r"\bwages?\b",
    "rent": r"\brents?\b",
    "renter": r"\brenters?\b",
    "mortgage": r"\bmortgages?\b",
    "pension": r"\bpensions?\b|\bpensioners?\b",
    "carer": r"\bcarers?\b",
    "supermarket": r"\bsupermarkets?\b",
    "grocery": r"\bgrocer(?:y|ies)\b",
    "whistleblower": r"\bwhistleblowers?\b",
    "forest": r"\bforests?\b",
    "river": r"\brivers?\b",
    "renewable": r"\brenewables?\b",
    "battery": r"\bbatter(?:y|ies)\b",
    "safeguard": r"\bsafeguard\s+mechanism\b",
}


def _compile_keyword_pattern(kw: str) -> re.Pattern[str]:
    term = kw.strip().lower().replace("\u2019", "'")
    if term in STEM_WORD_PATTERNS:
        return re.compile(STEM_WORD_PATTERNS[term], re.I)
    return re.compile(r"\b" + re.escape(term) + r"\b", re.I)


COMPILED_DOMAIN_RULES: Dict[str, List[re.Pattern[str]]] = OrderedDict(
    (domain, [_compile_keyword_pattern(kw) for kw in keywords])
    for domain, keywords in DOMAIN_RULES.items()
    if domain in DOMAIN_ORDER and domain != "domain_order"
)


def classify_domain(title: str, extra: str = "") -> str:
    """Classify a bill or inquiry into one of the everyday-abundance domains.

    Matches against title first with word-boundary regexes (preventing substring false positives
    such as 'wagering' -> 'wage') and excludes known false-positive phrases ('online environment',
    'Construction Forestry Manufacturing and Energy Union' / 'CFMEU') from energy_water.
    """
    for raw_text in (title or "", extra or ""):
        if not raw_text:
            continue
        norm_text = raw_text.replace("\u2019", "'")
        sanitized_energy = ENERGY_WATER_EXCLUSIONS_RE.sub(" ", norm_text)
        for domain, patterns in COMPILED_DOMAIN_RULES.items():
            haystack = sanitized_energy if domain == "energy_water" else norm_text
            for pat in patterns:
                if pat.search(haystack):
                    return domain
    return "other"


def _parse_ics_date(val: str) -> Optional[date]:
    m = re.search(r"(\d{4})(\d{2})(\d{2})", val or "")
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _derive_chamber(summary: str) -> str:
    low = (summary or "").lower()
    if "both houses" in low:
        return "Both Houses"
    if "house" in low and "estimate" in low:
        return "House + Senate Estimates"
    if "house" in low and "senate" in low:
        return "Both Houses"
    if "house" in low:
        return "House of Representatives"
    if "estimate" in low:
        return "Senate Estimates"
    if "senate" in low:
        return "Senate"
    return "Parliament"


def _is_sitting_event(summary: str) -> bool:
    """Return True for actual Parliamentary sitting or Estimates blocks (exclude public holidays & cut-offs)."""
    low = (summary or "").lower()
    if "cut-off" in low or "cutoff" in low:
        return False
    return "sitting" in low or "estimates" in low


def parse_sitting_calendar_ics(ics_bytes: bytes, ref_date: Optional[date] = None) -> Dict[str, Any]:
    """Parse RFC 5545 APH Sitting Calendar .ics into upcoming sitting blocks."""
    raw = ics_bytes.decode("utf-8", errors="replace")
    # Unfold RFC 5545 line continuations
    unfolded = re.sub(r"\r?\n[ \t]", "", raw)
    lines = unfolded.splitlines()

    all_events_count = 0
    events: List[Dict[str, Any]] = []
    in_event = False
    cur: Dict[str, str] = {}

    for line in lines:
        if line == "BEGIN:VEVENT":
            in_event = True
            cur = {}
            continue
        if line == "END:VEVENT":
            in_event = False
            all_events_count += 1
            start_d = _parse_ics_date(cur.get("DTSTART", ""))
            end_d = _parse_ics_date(cur.get("DTEND", ""))
            summary = _clean_text(cur.get("SUMMARY", "").replace("\\,", ",").replace("\\;", ";"))
            if start_d and summary and _is_sitting_event(summary):
                # APH Sitting Calendar .ics encodes sitting blocks with inclusive DTEND (e.g. Tue 20270202 .. Fri 20270205)
                # whereas single-day items use next-day exclusive DTEND (e.g. 20270212..20270213 for Additional Estimates).
                if end_d and (end_d - start_d).days == 1 and "estimates" in summary.lower() and "sitting" not in summary.lower():
                    inclusive_end = start_d
                else:
                    inclusive_end = end_d or start_d
                events.append(
                    {
                        "start_date": start_d.isoformat(),
                        "end_date": inclusive_end.isoformat(),
                        "chamber": _derive_chamber(summary),
                        "summary": summary,
                    }
                )
            continue
        if in_event and ":" in line:
            k_part, val = line.split(":", 1)
            key = k_part.split(";", 1)[0].upper().strip()
            cur[key] = val.strip()

    # Deduplicate and sort chronologically
    seen = set()
    unique_events: List[Dict[str, Any]] = []
    for ev in sorted(events, key=lambda e: (e["start_date"], e["end_date"], e["summary"])):
        sig = (ev["start_date"], ev["end_date"], ev["summary"])
        if sig not in seen:
            seen.add(sig)
            unique_events.append(ev)

    today = ref_date or date.today()
    today_iso = today.isoformat()
    upcoming = [ev for ev in unique_events if ev["end_date"] >= today_iso]

    return {
        "total_calendar_events": all_events_count,
        "total_sitting_blocks": len(unique_events),
        "reference_date": today_iso,
        "next_sitting": upcoming[0] if upcoming else (unique_events[0] if unique_events else None),
        "upcoming_sittings": upcoming[:8],
    }


def _parse_au_date(raw_date: str) -> str:
    """Convert dates like '26 Nov 2026' or '26 November 2026' -> '2026-11-26'."""
    s = _clean_text(raw_date)
    for fmt in ("%d %b %Y", "%d %B %Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return s


def _normalize_chamber(raw_chamber: str, status: str = "") -> str:
    combined = f"{raw_chamber} {status}".lower()
    if "before senate" in combined:
        return "Senate"
    if "before house" in combined:
        return "House"
    if "senate" in (raw_chamber or "").lower():
        return "Senate"
    if "house" in (raw_chamber or "").lower():
        return "House"
    return _clean_text(raw_chamber) or "Parliament"


def _parse_bills_html_page(html_text: str, current_url: str) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Extract bills and next-page URL from one APH Bills_before_Parliament HTML page."""
    bills: List[Dict[str, Any]] = []

    # Locate each <li> block containing a Bill search result link (Result?bId=...)
    li_blocks = re.findall(r"<li\b[^>]*>.*?</li>", html_text, flags=re.S | re.I)
    for block in li_blocks:
        m_link = re.search(
            r'href="([^"]*Bills_Search_Results/Result\?bId=([a-zA-Z0-9]+)[^"]*)"[^>]*>(.*?)</a>',
            block,
            flags=re.S | re.I,
        )
        if not m_link:
            continue
        href, bid, raw_title = m_link.group(1), m_link.group(2).strip(), m_link.group(3)
        title = _clean_text(raw_title)
        url = urllib.parse.urljoin("https://www.aph.gov.au", html_lib.unescape(href))

        # Parse <dt>Label</dt><dd>Value</dd> pairs cleanly
        meta_pairs: Dict[str, str] = {}
        for dt_m, dd_m in re.findall(r"<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", block, flags=re.S | re.I):
            k = _clean_text(dt_m).rstrip(":").lower()
            v = _clean_text(dd_m)
            if k:
                meta_pairs[k] = v

        summary = meta_pairs.get("summary") or ""
        if not summary:
            m_sum = re.search(r'<p[^>]*class="[^"]*summary[^"]*"[^>]*>(.*?)</p>', block, flags=re.S | re.I)
            if m_sum:
                summary = _clean_text(m_sum.group(1))

        # Extract Explanatory Memorandum link if listed in <p class="extra">
        em_url: Optional[str] = None
        m_em = re.search(r'href="([^"]+)"[^>]*>\s*Explanatory Memorandum\s*</a>', block, flags=re.I)
        if m_em:
            em_url = html_lib.unescape(m_em.group(1)).strip()

        intro_raw = (
            meta_pairs.get("introduced")
            or meta_pairs.get("date")
            or meta_pairs.get("intro date")
            or ""
        )
        chamber_raw = meta_pairs.get("chamber") or meta_pairs.get("originating chamber") or ""
        status_raw = meta_pairs.get("status") or meta_pairs.get("progress") or ""
        sponsor_raw = (
            meta_pairs.get("sponsor")
            or meta_pairs.get("portfolio")
            or meta_pairs.get("sponsor / portfolio")
            or meta_pairs.get("sponsor(s)")
            or ""
        )

        if not intro_raw:
            m_dt = re.search(r"\b(\d{1,2}\s+[A-Z][a-z]{2,8}\s+\d{4})\b", _clean_text(block))
            if m_dt:
                intro_raw = m_dt.group(1)

        intro_date = _parse_au_date(intro_raw)
        chamber = _normalize_chamber(chamber_raw, status_raw)
        status_clean = status_raw or f"Before {chamber}"
        if not summary:
            parts = [status_clean]
            if sponsor_raw:
                parts.append(f"Sponsor/Portfolio: {sponsor_raw}")
            if intro_date:
                parts.append(f"Introduced: {intro_date}")
            summary = ". ".join(parts) + "."
        domain = classify_domain(title, sponsor_raw)

        bills.append(
            {
                "bill_id": bid,
                "title": title,
                "introduced_date": intro_date,
                "chamber": chamber,
                "originating_chamber": _clean_text(chamber_raw) or chamber,
                "status": status_clean,
                "sponsor_portfolio": sponsor_raw,
                "summary": summary[:360],
                "domain": domain,
                "url": url,
                "explanatory_memo_url": em_url,
            }
        )

    # Detect explicit "Next" pagination link resolved against current_url (preserving path!)
    next_url: Optional[str] = None
    m_next = re.search(
        r'<a[^>]+href="([^"]+)"[^>]*>\s*(?:Next|&rsaquo;|&raquo;|›|»)\s*</a>',
        html_text,
        flags=re.I,
    )
    if not m_next:
        m_next = re.search(
            r'<li[^>]*class="[^"]*next[^"]*"[^>]*>\s*<a[^>]+href="([^"]+)"',
            html_text,
            flags=re.S | re.I,
        )
    if m_next:
        cand_href = html_lib.unescape(m_next.group(1)).strip()
        if cand_href and cand_href != "#" and not cand_href.lower().startswith("javascript"):
            next_url = urllib.parse.urljoin(current_url, cand_href)

    return bills, next_url


def fetch_all_active_bills(force: bool = False) -> List[Dict[str, Any]]:
    """Fetch all pages of APH Bills before Parliament (cached locally)."""
    all_bills: List[Dict[str, Any]] = []
    seen_ids = set()
    visited_urls = set()

    url: Optional[str] = BILLS_BEFORE_PARLIAMENT_URL
    page_num = 1
    while url and url not in visited_urls and page_num <= 10:
        visited_urls.add(url)
        cache_file = get_cache_path("upcoming_parliament", f"bills_page_{page_num}.html")
        raw_bytes = fetch_cached_bytes(
            url,
            cache_file,
            force=force,
            max_age_seconds=CACHE_TTL_SECONDS,
            timeout=30,
            headers=APH_BROWSER_HEADERS,
        )
        html_text = raw_bytes.decode("utf-8", errors="replace")
        page_bills, next_url = _parse_bills_html_page(html_text, url)
        added = 0
        for b in page_bills:
            if b["bill_id"] not in seen_ids:
                seen_ids.add(b["bill_id"])
                all_bills.append(b)
                added += 1
        print(f"[upcoming] Bills page {page_num}: parsed {len(page_bills)} rows ({added} new), next={bool(next_url)}")
        if added == 0:
            break
        url = next_url
        page_num += 1

    # Sort newest first
    all_bills.sort(key=lambda b: (b.get("introduced_date") or "", b.get("bill_id") or ""), reverse=True)
    return all_bills


def _select_featured_bills(all_bills: List[Dict[str, Any]], max_items: int = 15) -> List[Dict[str, Any]]:
    """Select top 12-15 newest everyday-basics bills with balanced domain coverage."""
    everyday_domains = [
        "housing",
        "medical",
        "education",
        "energy_water",
        "cost_of_living_tax",
        "safety_net",
        "integrity",
    ]
    selected: List[Dict[str, Any]] = []
    seen_ids = set()

    # Round-robin newest bills across everyday domains so no single domain crowds out housing/health/energy
    by_dom: Dict[str, List[Dict[str, Any]]] = {d: [] for d in everyday_domains}
    for b in all_bills:
        if b["domain"] in by_dom:
            by_dom[b["domain"]].append(b)

    for slot in range(4):
        for dom in everyday_domains:
            if len(selected) >= max_items:
                break
            bucket = by_dom[dom]
            if slot < len(bucket) and bucket[slot]["bill_id"] not in seen_ids:
                selected.append(bucket[slot])
                seen_ids.add(bucket[slot]["bill_id"])

    # Sort featured list newest first for clean reading
    selected.sort(key=lambda b: (b.get("introduced_date") or "", b.get("bill_id") or ""), reverse=True)
    return selected[:max_items]


def _committee_from_url(link: str) -> str:
    m = re.search(r"/Committees/Senate/([^/]+)/", link or "", re.I)
    if not m:
        return "Senate Committee"
    raw = m.group(1).replace("_", " ").strip()
    return f"Senate {raw}"


def parse_senate_inquiries_rss(rss_bytes: bytes) -> List[Dict[str, Any]]:
    """Parse APH Senate New Committee Inquiries RSS XML."""
    root = ET.fromstring(rss_bytes)
    inquiries: List[Dict[str, Any]] = []
    seen_links = set()

    for item in root.findall(".//item"):
        title = _clean_text(item.findtext("title") or "")
        link = (item.findtext("link") or "").strip()
        pub_raw = (item.findtext("pubDate") or "").strip()
        desc = _clean_text(item.findtext("description") or "")
        if not title or (link and link in seen_links):
            continue
        if link:
            seen_links.add(link)

        pub_iso = ""
        if pub_raw:
            try:
                pub_iso = email.utils.parsedate_to_datetime(pub_raw).strftime("%Y-%m-%d")
            except Exception:
                pub_iso = _parse_au_date(pub_raw)

        # Classify inquiries strictly by inquiry title (avoiding committee name 'Environment and Communications' collisions)
        domain = classify_domain(title)
        inquiries.append(
            {
                "title": title,
                "pub_date": pub_iso,
                "committee": _committee_from_url(link),
                "link": link,
                "description": desc[:320] if desc else "",
                "domain": domain,
            }
        )

    inquiries.sort(key=lambda x: (x.get("pub_date") or "", x.get("title") or ""), reverse=True)
    return inquiries


def build_upcoming_parliament(force: bool = False) -> Dict[str, Any]:
    print("[upcoming] Fetching APH 2027 Sitting Calendar (.ics)...")
    ics_bytes = fetch_cached_bytes(
        SITTING_CALENDAR_ICS_URL,
        get_cache_path("upcoming_parliament", "Parliamentary_Sittings_2027.ics"),
        force=force,
        max_age_seconds=CACHE_TTL_SECONDS,
        timeout=30,
        headers=APH_BROWSER_HEADERS,
    )
    sitting_calendar = parse_sitting_calendar_ics(ics_bytes)
    print(
        f"[upcoming] Sitting calendar: {sitting_calendar['total_calendar_events']} events; "
        f"next={sitting_calendar['next_sitting']}"
    )

    print("[upcoming] Fetching APH Bills before Parliament (all active pages)...")
    all_bills = fetch_all_active_bills(force=force)
    counts_by_domain = {d: 0 for d in DOMAIN_ORDER}
    counts_by_chamber: Dict[str, int] = {}
    for b in all_bills:
        counts_by_domain[b["domain"]] = counts_by_domain.get(b["domain"], 0) + 1
        ch = b["chamber"]
        counts_by_chamber[ch] = counts_by_chamber.get(ch, 0) + 1
    featured_bills = _select_featured_bills(all_bills, max_items=15)

    print("[upcoming] Fetching APH Senate New Committee Inquiries RSS...")
    rss_bytes = fetch_cached_bytes(
        SENATE_NEW_INQUIRIES_RSS_URL,
        get_cache_path("upcoming_parliament", "senate_new_inquiries.xml"),
        force=force,
        max_age_seconds=CACHE_TTL_SECONDS,
        timeout=30,
        headers=APH_BROWSER_HEADERS,
    )
    all_inquiries = parse_senate_inquiries_rss(rss_bytes)
    inquiries_by_domain = {d: 0 for d in DOMAIN_ORDER}
    for inq in all_inquiries:
        inquiries_by_domain[inq["domain"]] = inquiries_by_domain.get(inq["domain"], 0) + 1
    featured_inquiries = [inq for inq in all_inquiries if inq["domain"] != "other"][:12]

    payload: Dict[str, Any] = {
        "generated_at": utc_now_iso(),
        "sources": {
            "sitting_calendar_ics": SITTING_CALENDAR_ICS_URL,
            "bills_before_parliament": BILLS_BEFORE_PARLIAMENT_URL,
            "senate_new_inquiries_rss": SENATE_NEW_INQUIRIES_RSS_URL,
        },
        "license": "Commonwealth of Australia (Parliament of Australia)",
        "methodology_note": (
            "Ingested directly from official Parliament of Australia public feeds: the 2027 "
            "Parliamentary Sitting Calendar iCal file, the live Bills before Parliament register, "
            "and the Senate New Committee Inquiries RSS feed. Bills and inquiries are tagged into "
            "everyday domains using transparent keyword rules published in domain_rules."
        ),
        "domain_rules": {
            "domain_order": DOMAIN_ORDER,
            "keywords_by_domain": dict(DOMAIN_RULES),
        },
        "next_sitting": sitting_calendar["next_sitting"],
        "upcoming_sittings": sitting_calendar["upcoming_sittings"],
        "total_calendar_events": sitting_calendar["total_calendar_events"],
        "total_active_bills": len(all_bills),
        "counts_by_domain": counts_by_domain,
        "counts_by_chamber": counts_by_chamber,
        "featured_upcoming_bills": featured_bills,
        "all_bills": all_bills,
        "inquiries_total": len(all_inquiries),
        "inquiries_by_domain": inquiries_by_domain,
        "featured_inquiries": featured_inquiries,
        "all_inquiries": all_inquiries,
    }

    # Verify zero em-dashes or en-dashes in notes
    serialized = json.dumps(payload, ensure_ascii=False)
    if "—" in serialized or "–" in serialized:
        raise AssertionError("Em-dash or en-dash found in serialized upcoming_parliament.json")

    atomic_write_json(OUTPUT_PATH, payload, indent=None)
    os.chmod(OUTPUT_PATH, 0o644)
    print(f"[upcoming] Wrote {OUTPUT_PATH} ({OUTPUT_PATH.stat().st_size:,} bytes, mode 0644)")
    print(f"[upcoming] Active bills: {len(all_bills)}, by_domain: {json.dumps(counts_by_domain)}")
    print(f"[upcoming] Inquiries: {len(all_inquiries)}, featured: {len(featured_inquiries)}")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch upcoming Australian Parliament sittings, bills, and Senate inquiries.")
    parser.add_argument("--force", action="store_true", help="Ignore local cache and re-download all APH feeds.")
    args = parser.parse_args()
    build_upcoming_parliament(force=args.force)


if __name__ == "__main__":
    main()
