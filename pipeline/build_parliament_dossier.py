#!/usr/bin/env python3
"""
Wave 10 Stage 1: Build the complete 2026 Parliamentary Reading Dossier
for true semantic reading (not keyword-matching!) of every voted bill,
speech, amendment, argument, and disagreement.

Pure Python 3.9+ stdlib. Caches official APH Bill Homepages under
data/cache/parliament/aph_bills/<bill_id>.html and writes:
  data/cache/parliament/bills_reading_dossier.json (0644)
"""
import datetime
import html
import json
import os
import re
import sqlite3
import ssl
import time
import urllib.error
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIRECT_VOTES_JSON = os.path.join(REPO_ROOT, "data", "processed", "direct_votes.json")
PARLIAMENT_DIRECT_JSON = os.path.join(REPO_ROOT, "data", "processed", "parliament_direct.json")
UPCOMING_JSON = os.path.join(REPO_ROOT, "data", "processed", "upcoming_parliament.json")
HANSARD_DB = os.path.join(REPO_ROOT, "data", "processed", "hansard_fts.sqlite")

APH_CACHE_DIR = os.path.join(REPO_ROOT, "data", "cache", "parliament", "aph_bills")
OUT_DOSSIER = os.path.join(REPO_ROOT, "data", "cache", "parliament", "bills_reading_dossier.json")

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
CTX = ssl.create_default_context()

PROCEDURAL_PATTERNS = [
    (r"\bquestion be now put\b", "closure_question_now_put"),
    (r"\bmember be no longer heard\b", "gag_member_no_longer_heard"),
    (r"\bminister be no longer heard\b", "gag_member_no_longer_heard"),
    (r"\bno longer heard\b", "gag_member_no_longer_heard"),
    (r"\bclosure of (?:debate|member)\b", "closure_of_debate"),
    (r"\bsuspend(?:ed)? so much of the standing\b|\bso much of the standing (?:and sessional )?orders be suspended\b|\bsuspension of standing\b", "suspension_of_standing_orders"),
    (r"\bdissent from (?:the )?(?:speaker|deputy speaker|chair)'?s? ruling\b|\bdissent from ruling\b", "dissent_from_ruling"),
    (r"\bdebate be (?:now )?adjourned\b|\bhouse do now adjourn\b|\badjournment of debate\b", "adjournment_motion"),
    (r"\bextension of time\b|\bfurther heard\b|\bbe granted leave\b", "procedural_time_or_leave"),
    (r"\btime (?:for debate|allotted)\b|\bguillotine\b|\ballotment of time\b", "guillotine_time_allotment"),
    (r"\bquestion be put\b", "closure_question_now_put"),
    (r"\bdo now divide\b", "procedural_divide"),
    (r"\bbusiness of the day be called on\b", "closure_business_of_the_day"),
    (r"^business\s*[\u2014-]\s*(?:rearrangement|consideration of legislation)\b", "business_rearrangement"),
    (r"\bsuspended from the service of the house\b", "disciplinary_suspension"),
    (r"\bgovernment (?:business )?order of the day no\.|\bbring on notice no\.", "business_rearrangement"),
]

CHAIR_NAMES = {
    "milton dick",
    "sharon claydon",
    "the speaker",
    "the deputy speaker",
    "deputy speaker",
    "speaker",
}


def clean_html(s):
    s = re.sub(r"<script.*?</script>|<style.*?</style>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</p>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n\s*\n+", "\n", s)
    return s.strip()


def gid_sort_key(gid):
    """Parse 'uk.org.publicwhip/debate/2026-11-24.94.1' -> ('2026-11-24', 94, 1)."""
    m = re.search(r"(\d{4}-\d{2}-\d{2})\.(\d+)\.(\d+)$", gid or "")
    if m:
        return (m.group(1), int(m.group(2)), int(m.group(3)))
    return (gid or "", 0, 0)


def party_bloc(party_name, speaker_name=""):
    p = (party_name or "").strip().lower()
    sn = (speaker_name or "").strip().lower()
    if sn in CHAIR_NAMES or "speaker" in sn:
        return "chair"
    if "labor" in p:
        return "government"
    if any(k in p for k in ("liberal", "national", "lnp", "country liberal")):
        return "opposition"
    if "green" in p:
        return "greens"
    if p:
        return "crossbench"
    return "unknown"


def fetch_aph_bill_html(bill_id):
    os.makedirs(APH_CACHE_DIR, exist_ok=True)
    path = os.path.join(APH_CACHE_DIR, bill_id + ".html")
    if os.path.exists(path) and os.path.getsize(path) > 5000:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read(), True
    url = "https://www.aph.gov.au/Parliamentary_Business/Bills_Legislation/Bills_Search_Results/Result?bId=" + bill_id
    last_err = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
            with urllib.request.urlopen(req, timeout=25, context=CTX) as resp:
                txt = resp.read().decode("utf-8", errors="replace")
            with open(path, "w", encoding="utf-8") as f:
                f.write(txt)
            os.chmod(path, 0o644)
            return txt, False
        except Exception as e:
            last_err = e
            time.sleep(0.6 * (attempt + 1))
    return "", False


def parse_aph_bill_html(bill_id, raw_html):
    url = "https://www.aph.gov.au/Parliamentary_Business/Bills_Legislation/Bills_Search_Results/Result?bId=" + bill_id
    out = {
        "bill_id": bill_id,
        "aph_bill_url": url,
        "fetched_ok": bool(raw_html and len(raw_html) > 5000),
        "title": None,
        "type": None,
        "portfolio": None,
        "sponsor": None,
        "originating_house": None,
        "status": None,
        "parliament_no": None,
        "introduced_date": None,
        "passed_both_houses_date": None,
        "assent_date": None,
        "aph_summary": None,
        "explanatory_memorandum_url": None,
        "bills_digest_url": None,
    }
    if not raw_html:
        return out

    # Title from main <h1>
    h1s = re.findall(r"<h1[^>]*>(.*?)</h1>", raw_html, re.S | re.I)
    for h in h1s:
        t = clean_html(h)
        if t and len(t) > 5:
            out["title"] = t
            break

    # Metadata <dt>...</dt><dd>...</dd>
    for dt_raw, dd_raw in re.findall(r"<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", raw_html, re.S | re.I):
        k = clean_html(dt_raw).lower()
        v = clean_html(dd_raw)
        if not v:
            continue
        if k == "type":
            out["type"] = v
        elif k == "portfolio":
            out["portfolio"] = v
        elif "sponsor" in k:
            out["sponsor"] = v
        elif "originating house" in k:
            out["originating_house"] = v
        elif k == "status":
            out["status"] = v
        elif "parliament" in k:
            out["parliament_no"] = v

    # Progress dates
    for stage_raw, date_raw in re.findall(r"<tr[^>]*>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>\s*</tr>", raw_html, re.S | re.I):
        st = clean_html(stage_raw).lower()
        dt = clean_html(date_raw)
        if not dt or not re.search(r"\d{4}", dt):
            continue
        if "introduced and read a first time" in st and not out["introduced_date"]:
            out["introduced_date"] = dt
        elif "finally passed both houses" in st:
            out["passed_both_houses_date"] = dt
        elif st == "assent" or "assent" in st:
            out["assent_date"] = dt

    # Summary block (<h2>Summary</h2> or <h3>Summary</h3>)
    m_sum = re.search(
        r"<h[234][^>]*>\s*Summary\s*</h[234]>(.*?)(?=<h[234]|</div\s*>|</section>)",
        raw_html,
        re.S | re.I,
    )
    if m_sum:
        s_txt = clean_html(m_sum.group(1))
        if s_txt and len(s_txt) > 15:
            out["aph_summary"] = s_txt

    # Explanatory Memorandum link
    m_em = re.search(
        r'id="main_0_explanatoryMemorandaControl[^"]*"[^>]*>.*?<a[^>]+href=["\']([^"\']+)["\']',
        raw_html,
        re.S | re.I,
    )
    if m_em:
        href = html.unescape(m_em.group(1)).strip()
        if href.startswith("/"):
            href = "https://www.aph.gov.au" + href
        out["explanatory_memorandum_url"] = href

    # Bills Digest link
    m_bd = re.search(
        r'id="main_0_billsDigestReadingControl[^"]*"[^>]*>.*?<a[^>]+href=["\']([^"\']+)["\']',
        raw_html,
        re.S | re.I,
    )
    if m_bd:
        href = html.unescape(m_bd.group(1)).strip()
        if href.startswith("/"):
            href = "https://www.aph.gov.au" + href
        out["bills_digest_url"] = href

    return out


def classify_procedural(heading, pre_speeches):
    """Detect whether a division is procedural (gag, closure, suspension, dissent, adjournment) vs substantive."""
    h_low = (heading or "").lower()
    # Look at the last 2 speeches right before the division (typically Chair putting the question & mover)
    tail_text = " ".join((s.get("body") or "")[-450:] for s in pre_speeches[-2:]).lower()
    combined = h_low + " " + tail_text

    # First check explicit procedural wording in the chair's question (last speech) or heading
    last_body = (pre_speeches[-1].get("body") or "").lower() if pre_speeches else ""
    for pat, label in PROCEDURAL_PATTERNS:
        if re.search(pat, h_low, re.I) or re.search(pat, last_body, re.I):
            return True, label
    # Check second-to-last speech (mover moving 'That the question be now put' or 'no longer heard')
    prev_body = (pre_speeches[-2].get("body") or "").lower() if len(pre_speeches) >= 2 else ""
    for pat, label in PROCEDURAL_PATTERNS[:8]:
        if re.search(pat, prev_body, re.I):
            return True, label
    return False, "substantive"


def extract_question_text(pre_speeches):
    """Extract the verbatim question put by the Chair or mover immediately before the division."""
    for s in reversed(pre_speeches[-3:]):
        body = (s.get("body") or "").strip()
        if not body:
            continue
        # Find "The question is..." or "I move:"
        m = re.search(r"(The question (?:now )?is[^.\n]{10,450}\.?)", body, re.I)
        if m:
            return re.sub(r"\s+", " ", m.group(1)).strip()
        m2 = re.search(r"(I move:?.{10,450})", body, re.I | re.S)
        if m2:
            return re.sub(r"\s+", " ", m2.group(1)).strip()[:420]
    if pre_speeches:
        return re.sub(r"\s+", " ", (pre_speeches[-1].get("body") or "")).strip()[:360]
    return ""


def trim_speech(text, max_chars=950):
    t = re.sub(r"\s+", " ", (text or "")).strip()
    if len(t) <= max_chars:
        return t
    # Keep first ~680 chars + last ~240 chars so both thesis and conclusion/amendment are preserved
    head = t[:680].rsplit(" ", 1)[0]
    tail = t[-230:].split(" ", 1)[-1]
    return head + " [...] " + tail


ENERGY_EXCLUSIONS_RE = re.compile(
    r"\b(?:online\s+environment|construction\s+forestry\s+manufacturing\s+and\s+energy\s+union|cfmeu)\b",
    re.I,
)

STEM_KW_PATTERNS = {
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
    "forest": r"\bforests?\b",
    "renewable": r"\brenewables?\b",
    "battery": r"\bbatter(?:y|ies)\b",
    "whistleblower": r"\bwhistleblowers?\b",
}


def _kw_matches(kw, text):
    term = (kw or "").strip().lower().replace("\u2019", "'")
    if not term:
        return False
    norm_text = (text or "").replace("\u2019", "'")
    if term in STEM_KW_PATTERNS:
        return bool(re.search(STEM_KW_PATTERNS[term], norm_text, re.I))
    return bool(re.search(r"\b" + re.escape(term) + r"\b", norm_text, re.I))


def run_keyword_classifiers(text, dv_topic_rules, up_domain_rules):
    raw_text = text or ""
    sanitized_energy = ENERGY_EXCLUSIONS_RE.sub(" ", raw_text)
    # 1. Existing direct_votes.json topic classifier (first-match-wins, word-boundary regex)
    dv_first = "other"
    dv_all = []
    for topic in dv_topic_rules.get("topic_order", []):
        kws = dv_topic_rules.get("keywords_by_topic", {}).get(topic, [])
        haystack = sanitized_energy if topic == "energy_climate" else raw_text
        hits = [kw for kw in kws if _kw_matches(kw, haystack)]
        if hits:
            dv_all.append({"topic": topic, "matched_keywords": hits[:5]})
            if dv_first == "other":
                dv_first = topic
    # 2. Existing upcoming_parliament.json domain classifier (read keywords_by_domain, never domain_order)
    up_first = "other"
    up_all = []
    up_kw_map = (
        up_domain_rules.get("keywords_by_domain", {})
        if isinstance(up_domain_rules, dict) and "keywords_by_domain" in up_domain_rules
        else (up_domain_rules or {})
    )
    up_order = (
        up_domain_rules.get("domain_order", list(up_kw_map.keys()))
        if isinstance(up_domain_rules, dict)
        else list(up_kw_map.keys())
    )
    for dom in up_order:
        if dom in ("domain_order", "other"):
            continue
        kws = up_kw_map.get(dom, [])
        if not isinstance(kws, list):
            continue
        haystack = sanitized_energy if dom == "energy_water" else raw_text
        hits = [kw for kw in kws if _kw_matches(kw, haystack)]
        if hits:
            up_all.append({"domain": dom, "matched_keywords": hits[:5]})
            if up_first == "other":
                up_first = dom
    return {
        "direct_votes_heading_topic_first_match": dv_first,
        "direct_votes_all_keyword_hits": dv_all,
        "upcoming_domain_first_match": up_first,
        "upcoming_domain_all_hits": up_all,
    }


def parlinfo_day_url(date_iso):
    parts = (date_iso or "").split("-")
    if len(parts) == 3:
        yyyy, mm, dd = parts
        return (
            "https://parlinfo.aph.gov.au/parlInfo/search/display/display.w3p;"
            "adv=yes;orderBy=_fragment_number,doc_date-rev;page=0;"
            f"query=Dataset%3Ahansardr,hansardr80%20Date%3A{dd}%2F{mm}%2F{yyyy};rec=0;resCount=Default"
        )
    return ""


def openaustralia_xml_url(date_iso):
    if re.match(r"^\d{4}-\d{2}-\d{2}$", date_iso or ""):
        return f"https://data.openaustralia.org.au/scrapedxml/representatives_debates/{date_iso}.xml"
    return ""


def enrich_division_citations(d, imm):
    return None


def main():
    print("Loading direct_votes.json, parliament_direct.json, upcoming_parliament.json...")
    with open(DIRECT_VOTES_JSON, "r", encoding="utf-8") as f:
        dv = json.load(f)
    with open(PARLIAMENT_DIRECT_JSON, "r", encoding="utf-8") as f:
        pd = json.load(f)
    with open(UPCOMING_JSON, "r", encoding="utf-8") as f:
        up = json.load(f)

    # Build person_id -> party/division AND speaker_name -> party lookup
    pid_info = {}
    name_info = {}
    for pid, info in pd.get("by_person_id", {}).items():
        rec = {
            "person_id": str(pid),
            "name": info.get("name") or info.get("speaker_name") or "",
            "party": info.get("party") or "",
            "division": info.get("division") or "",
        }
        pid_info[str(pid)] = rec
        if rec["name"]:
            name_info[rec["name"].lower()] = rec

    for dkey, info in dv.get("by_division_key", {}).items():
        pid = str(info.get("person_id") or "")
        sn = (info.get("speaker_name") or "").strip()
        if pid in pid_info:
            pid_info[pid]["is_minister"] = bool(info.get("is_minister"))
            pid_info[pid]["is_speaker"] = bool(info.get("is_speaker"))
            pid_info[pid]["division"] = pid_info[pid].get("division") or info.get("division") or dkey
            if sn:
                name_info[sn.lower()] = pid_info[pid]
        elif sn:
            name_info.setdefault(
                sn.lower(),
                {
                    "person_id": pid,
                    "name": sn,
                    "party": "",
                    "division": info.get("division") or dkey,
                    "is_minister": bool(info.get("is_minister")),
                    "is_speaker": bool(info.get("is_speaker")),
                },
            )

    # Load all speeches and division votes from hansard_fts.sqlite
    print("Indexing 10,965 speeches & 199 division vote tallies from hansard_fts.sqlite...")
    con = sqlite3.connect(HANSARD_DB)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    speeches_by_date = {}
    all_speeches = []
    for row in cur.execute("SELECT gid, date, person_id, speaker_name, heading, body FROM speeches"):
        s = dict(row)
        s["_sort"] = gid_sort_key(s["gid"])
        pinfo = pid_info.get(str(s["person_id"] or "")) or name_info.get((s["speaker_name"] or "").lower()) or {}
        s["party"] = pinfo.get("party", "")
        s["division"] = pinfo.get("division", "")
        s["bloc"] = party_bloc(s["party"], s["speaker_name"])
        speeches_by_date.setdefault(s["date"], []).append(s)
        all_speeches.append(s)
    for dt in speeches_by_date:
        speeches_by_date[dt].sort(key=lambda x: x["_sort"])

    # Division votes by division_gid -> party bloc tallies
    votes_by_div = {}
    for row in cur.execute("SELECT division_gid, person_id, speaker_name, vote FROM division_votes"):
        dg = row["division_gid"]
        pinfo = pid_info.get(str(row["person_id"] or "")) or name_info.get((row["speaker_name"] or "").lower()) or {}
        bloc = party_bloc(pinfo.get("party", ""), row["speaker_name"])
        v = (row["vote"] or "").lower()
        dmap = votes_by_div.setdefault(dg, {})
        bmap = dmap.setdefault(bloc, {"aye": 0, "no": 0})
        if v == "aye":
            bmap["aye"] += 1
        elif v == "no":
            bmap["no"] += 1
    con.close()

    # Group all 199 divisions from direct_votes.json catalog
    catalog = dv.get("divisions_catalog", [])
    bill_ids = sorted(set(d["bill_id"] for d in catalog if d.get("bill_id")))
    print(f"Fetching/loading {len(bill_ids)} official APH Bill Homepages...")

    aph_meta = {}
    fetched_live = 0
    for idx, bid in enumerate(bill_ids, 1):
        raw_html, from_cache = fetch_aph_bill_html(bid)
        if not from_cache:
            fetched_live += 1
            time.sleep(0.12)
        aph_meta[bid] = parse_aph_bill_html(bid, raw_html)
    print(f"  APH Bill Homepages ready: {sum(1 for v in aph_meta.values() if v['fetched_ok'])}/{len(bill_ids)} (live fetched this run: {fetched_live})")

    dv_topic_rules = dv.get("topic_rules", {})
    up_domain_rules = up.get("domain_rules", {})

    def enrich_division(d):
        gid = d["gid"]
        dt = d["date"]
        d_sort = gid_sort_key(gid)
        day_sp = speeches_by_date.get(dt, [])
        # Speeches immediately preceding this division on the same sitting day
        before = [s for s in day_sp if s["_sort"] < d_sort]
        pre_window = before[-12:]
        is_proc, proc_type = classify_procedural(d.get("heading", ""), pre_window)
        q_text = extract_question_text(pre_window)

        # Identify mover (first non-chair speaker in last 4 speeches who says "I move")
        mover = None
        for s in reversed(pre_window[-5:]):
            if s["bloc"] != "chair" and re.search(r"\bI move\b", s.get("body") or "", re.I):
                mover = {
                    "speaker_name": s["speaker_name"],
                    "party": s["party"],
                    "bloc": s["bloc"],
                    "division": s["division"],
                }
                break

        # Immediate pre-division speeches (last 3 short/relevant speeches right before the vote)
        imm = []
        for s in pre_window[-3:]:
            s_dt = s.get("date") or dt
            imm.append({
                "speech_id": s["gid"],
                "gid": s["gid"],
                "date": s_dt,
                "speaker_name": s["speaker_name"],
                "party": s["party"],
                "division": s["division"],
                "bloc": s["bloc"],
                "hansard_url": parlinfo_day_url(s_dt),
                "openaustralia_xml_url": openaustralia_xml_url(s_dt),
                "excerpt": trim_speech(s["body"], 480),
            })

        ayes = int(d.get("aye_count") or 0)
        noes = int(d.get("no_count") or 0)
        outcome = "Passed" if ayes > noes else "Defeated"

        return {
            "gid": gid,
            "date": dt,
            "divnumber": d.get("divnumber"),
            "bill_id": d.get("bill_id"),
            "heading": d.get("heading"),
            "aye_count": ayes,
            "no_count": noes,
            "outcome": outcome,
            "is_procedural": is_proc,
            "division_type": proc_type,
            "mover": mover,
            "question_text": q_text,
            "by_bloc": votes_by_div.get(gid, {}),
            "existing_direct_votes_topic": d.get("topic"),
            "aph_bill_url": d.get("aph_bill_url"),
            "hansard_url": d.get("hansard_url") or parlinfo_day_url(dt),
            "openaustralia_xml_url": openaustralia_xml_url(dt),
            "immediate_pre_division_speeches": imm,
            "_pre_window": pre_window,
        }

    enriched = [enrich_division(d) for d in catalog]

    def pick_debate_speeches(candidate_speeches, bill_title=None):
        """Select substantive verbatim speeches across introducer/mover, government, opposition, greens, crossbench."""
        # Deduplicate by gid
        seen = {}
        for s in candidate_speeches:
            seen[s["gid"]] = s
        pool = list(seen.values())
        # Filter out trivial chair/procedural one-liners (<120 chars) for main arguments
        substantive = [s for s in pool if s["bloc"] != "chair" and len((s.get("body") or "").strip()) >= 120]
        if not substantive:
            substantive = [s for s in pool if len((s.get("body") or "").strip()) >= 40]

        selected = {}
        # 1. Introducer / Second Reading mover (earliest speech containing "be now read a second time" or "I move")
        substantive_chrono = sorted(substantive, key=lambda x: x["_sort"])
        for s in substantive_chrono:
            if re.search(r"be now read a second time|present the explanatory memorandum|I move:", s.get("body") or "", re.I):
                selected["introducer_or_mover"] = s
                break

        # 2. Best substantive speech per political bloc (prefer longer substantive debate speeches, avoiding duplicate with introducer)
        used_gids = {selected["introducer_or_mover"]["gid"]} if "introducer_or_mover" in selected else set()
        for bloc in ("government", "opposition", "greens", "crossbench"):
            cands = [s for s in substantive if s["bloc"] == bloc and s["gid"] not in used_gids]
            if not cands:
                cands = [s for s in substantive if s["bloc"] == bloc]
            if cands:
                # Pick longest substantive speech (capped at sensible debate speech)
                best = max(cands, key=lambda x: len((x.get("body") or "").strip()))
                selected[bloc] = best
                used_gids.add(best["gid"])

        out = {}
        for role, s in selected.items():
            s_dt = s["date"]
            out[role] = {
                "speech_id": s["gid"],
                "gid": s["gid"],
                "date": s_dt,
                "speaker_name": s["speaker_name"],
                "party": s["party"],
                "division": s["division"],
                "bloc": s["bloc"],
                "word_count": len((s.get("body") or "").split()),
                "hansard_url": parlinfo_day_url(s_dt),
                "openaustralia_xml_url": openaustralia_xml_url(s_dt),
                "excerpt": trim_speech(s["body"], 1050),
            }
        return out, len(pool)

    # Build 39 voted_bills entries
    divs_by_bill = {}
    non_bill_divs = []
    for ed in enriched:
        bid = ed.get("bill_id")
        if bid:
            divs_by_bill.setdefault(bid, []).append(ed)
        else:
            non_bill_divs.append(ed)

    voted_bills = []
    for bid in sorted(divs_by_bill.keys(), key=lambda k: max(x["date"] for x in divs_by_bill[k]), reverse=True):
        b_divs = sorted(divs_by_bill[bid], key=lambda x: gid_sort_key(x["gid"]))
        meta = aph_meta[bid]
        title = meta["title"] or re.sub(r"^BILLS\s*[\u2014-]\s*", "", b_divs[0]["heading"]).split(";")[0].strip()

        # Gather ALL Hansard speeches matching this bill's title in heading + pre-division windows
        title_core = re.sub(r"\s+202\d.*$", "", title).strip().lower()
        cand_sp = []
        if len(title_core) >= 8:
            for s in all_speeches:
                if title_core in (s.get("heading") or "").lower():
                    cand_sp.append(s)
        for d in b_divs:
            cand_sp.extend(d["_pre_window"])

        debate_speeches, total_matched_sp = pick_debate_speeches(cand_sp, title)

        # Strip private _pre_window before serialization
        clean_divs = []
        for d in b_divs:
            cd = {k: v for k, v in d.items() if k != "_pre_window"}
            clean_divs.append(cd)

        sub_cnt = sum(1 for d in clean_divs if not d["is_procedural"])
        proc_cnt = sum(1 for d in clean_divs if d["is_procedural"])

        # Compare existing keyword classifier on heading vs heading+APH summary
        kw_heading = run_keyword_classifiers(b_divs[0]["heading"], dv_topic_rules, up_domain_rules)
        kw_with_summary = run_keyword_classifiers(
            title + " " + (meta.get("aph_summary") or ""),
            dv_topic_rules,
            up_domain_rules,
        )

        div_dates = sorted(set(d["date"] for d in clean_divs))
        voted_bills.append({
            "bill_id": bid,
            "title": title,
            "citations": {
                "aph_bill_url": meta["aph_bill_url"],
                "explanatory_memorandum_url": meta["explanatory_memorandum_url"],
                "bills_digest_url": meta["bills_digest_url"],
                "division_dates": div_dates,
                "hansard_urls": [parlinfo_day_url(dt) for dt in div_dates],
                "openaustralia_xml_urls": [openaustralia_xml_url(dt) for dt in div_dates],
            },
            "aph_metadata": meta,
            "division_counts": {
                "total": len(clean_divs),
                "substantive": sub_cnt,
                "procedural": proc_cnt,
            },
            "existing_keyword_tags": {
                "direct_votes_topics_assigned": sorted(set(d["existing_direct_votes_topic"] for d in clean_divs)),
                "heading_only_match": kw_heading,
                "title_plus_aph_summary_match": kw_with_summary,
            },
            "matched_hansard_speeches_count": total_matched_sp,
            "debate_speeches": debate_speeches,
            "divisions": clean_divs,
        })

    # Build non_bill_motions list (47 divisions without bill_id)
    non_bill_motions = []
    for d in sorted(non_bill_divs, key=lambda x: gid_sort_key(x["gid"]), reverse=True):
        pre_w = d["_pre_window"]
        debate_sp, _ = pick_debate_speeches(pre_w)
        cd = {k: v for k, v in d.items() if k != "_pre_window"}
        cd["existing_keyword_tags"] = run_keyword_classifiers(
            (cd.get("heading") or "") + " " + (cd.get("question_text") or ""),
            dv_topic_rules,
            up_domain_rules,
        )
        cd["debate_speeches"] = debate_sp
        non_bill_motions.append(cd)

    # Compact upcoming queue from upcoming_parliament.json
    upcoming_queue = {
        "next_sitting": up.get("next_sitting"),
        "total_active_bills": up.get("total_active_bills", len(up.get("all_bills", []))),
        "counts_by_domain_keyword": up.get("counts_by_domain", {}),
        "active_bills": [
            {
                "bill_id": b.get("bill_id"),
                "title": b.get("title"),
                "introduced_date": b.get("introduced_date"),
                "chamber": b.get("chamber"),
                "status": b.get("status"),
                "sponsor_portfolio": b.get("sponsor_portfolio"),
                "domain_keyword_tag": b.get("domain"),
                "summary": b.get("summary"),
                "url": b.get("url"),
            }
            for b in up.get("all_bills", [])
        ],
        "inquiries_total": up.get("inquiries_total", len(up.get("all_inquiries", []))),
        "open_senate_inquiries": [
            {
                "title": iq.get("title"),
                "pub_date": iq.get("pub_date"),
                "domain_keyword_tag": iq.get("domain"),
                "link": iq.get("link"),
                "description": iq.get("description"),
            }
            for iq in up.get("all_inquiries", [])
        ],
    }

    total_sub = sum(1 for d in enriched if not d["is_procedural"])
    total_proc = sum(1 for d in enriched if d["is_procedural"])
    bill_sub = sum(b["division_counts"]["substantive"] for b in voted_bills)
    bill_proc = sum(b["division_counts"]["procedural"] for b in voted_bills)
    nonbill_sub = sum(1 for d in non_bill_motions if not d["is_procedural"])
    nonbill_proc = sum(1 for d in non_bill_motions if d["is_procedural"])
    aph_ok = sum(1 for v in aph_meta.values() if v["fetched_ok"])
    aph_has_sum = sum(1 for v in aph_meta.values() if v["aph_summary"])
    aph_has_em = sum(1 for v in aph_meta.values() if v["explanatory_memorandum_url"])
    aph_has_bd = sum(1 for v in aph_meta.values() if v["bills_digest_url"])

    # Breakdown of procedural types
    proc_breakdown = {}
    for d in enriched:
        if d["is_procedural"]:
            proc_breakdown[d["division_type"]] = proc_breakdown.get(d["division_type"], 0) + 1

    dossier = {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "purpose": (
            "Complete 2026 Parliamentary Reading Dossier combining all 39 voted bills (APH official summaries, "
            "status, EM/Digest links), all 199 House divisions (substantive vs procedural, party-bloc tallies, "
            "verbatim question put), verbatim cross-party debate speeches from 10,965 Hansard records, existing "
            "keyword tags for semantic audit, and 121 queued upcoming bills + 29 open Senate inquiries."
        ),
        "summary_stats": {
            "total_voted_bills": len(voted_bills),
            "aph_pages_fetched": aph_ok,
            "aph_summaries_present": aph_has_sum,
            "aph_explanatory_memoranda_present": aph_has_em,
            "aph_bills_digests_present": aph_has_bd,
            "total_divisions": len(enriched),
            "substantive_divisions_total": total_sub,
            "procedural_divisions_total": total_proc,
            "bill_divisions_total": bill_sub + bill_proc,
            "bill_divisions_substantive": bill_sub,
            "bill_divisions_procedural": bill_proc,
            "non_bill_divisions_total": nonbill_sub + nonbill_proc,
            "non_bill_divisions_substantive": nonbill_sub,
            "non_bill_divisions_procedural": nonbill_proc,
            "procedural_breakdown": proc_breakdown,
            "existing_direct_votes_topic_counts": dv.get("topic_counts", {}),
            "upcoming_active_bills": upcoming_queue["total_active_bills"],
            "upcoming_open_senate_inquiries": upcoming_queue["inquiries_total"],
        },
        "voted_bills": voted_bills,
        "non_bill_motions": non_bill_motions,
        "upcoming_queue": upcoming_queue,
    }

    os.makedirs(os.path.dirname(OUT_DOSSIER), exist_ok=True)
    with open(OUT_DOSSIER, "w", encoding="utf-8") as f:
        json.dump(dossier, f, indent=2, ensure_ascii=False)
    os.chmod(OUT_DOSSIER, 0o644)

    sz_kb = os.path.getsize(OUT_DOSSIER) / 1024.0
    print("\n=== WAVE 10 STAGE 1 DOSSIER COMPLETE ===")
    print(f"Wrote {OUT_DOSSIER} ({sz_kb:.1f} KB, 0644)")
    print(json.dumps(dossier["summary_stats"], indent=2))
    print("\nSample Keyword-vs-APH-Summary Differences:")
    for b in voted_bills:
        t_head = b["existing_keyword_tags"]["direct_votes_topics_assigned"]
        t_sum = b["existing_keyword_tags"]["title_plus_aph_summary_match"]["direct_votes_heading_topic_first_match"]
        if t_sum not in t_head:
            print(f"  - [{b['bill_id']}] {b['title'][:65]} | heading_tag={t_head} vs summary_tag={t_sum}")


if __name__ == "__main__":
    main()
