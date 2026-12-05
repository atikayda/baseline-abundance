#!/usr/bin/env python3
"""Build 2026 Parliamentary Votes Dataset (All 39 Voted Bills + 9 Substantive Motions).

Reads (100% local, zero external requests):
  - data/processed/parliament_semantic_review.json (all 48 semantically reviewed items)
  - data/processed/hansard_fts.sqlite (`divisions`, `division_votes`, `meta`)
  - data/processed/direct_votes.json (150 electorates, Speaker/Minister flags)
  - data/processed/parliament_direct.json (official party affiliations and MP metadata)
  - data/processed/parliament_attention.json (optional: exact 2026 housing speech share)

Outputs:
  - data/processed/bills_spotlight.json (mode 0644, compact JSON < 600 KB)

Every item is a substantive 2026 House of Representatives bill or policy motion
read and verified against official APH Bill Homepages, Explanatory Memoranda,
and cached Hansard XML. Procedural gag, closure, and adjournment divisions are
excluded. Per-MP alignment scores count pro-abundance votes without polarity
inversion (Aye on PRO_ABUNDANCE votes, No on ANTI_ABUNDANCE votes).
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.common import PROCESSED_DIR, atomic_write_json, utc_now_iso

SEMANTIC_REVIEW_PATH = PROCESSED_DIR / "parliament_semantic_review.json"
HANSARD_DB_PATH = PROCESSED_DIR / "hansard_fts.sqlite"
DIRECT_VOTES_PATH = PROCESSED_DIR / "direct_votes.json"
PARLIAMENT_DIRECT_PATH = PROCESSED_DIR / "parliament_direct.json"
ATTENTION_PATH = PROCESSED_DIR / "parliament_attention.json"
OUTPUT_PATH = PROCESSED_DIR / "bills_spotlight.json"

METHODOLOGY_NOTE = (
    "Covers all 39 voted 2026 House of Representatives bills and 9 substantive non-bill policy "
    "motions (48 items total, 148 unique substantive divisions) verified against official APH "
    "summaries, Explanatory Memoranda, and cached Hansard XML. All 51 procedural closure, gag, "
    "suspension, and adjournment divisions are excluded. For each item with a clear pro-abundance "
    "or anti-abundance direction, MP alignment counts an Aye vote on a pro-abundance measure and a "
    "No vote on an anti-abundance measure, avoiding polarity inversions on disallowance or "
    "loophole votes. Under Section 40 of the Constitution, the Speaker presides in the Chair and "
    "only votes to break a tie, so the Speaker is always kept separate."
)

# Preserve exact legacy IDs & exact primary division GIDs for the original 10 spotlighted items
# so all existing live-stats `data-src` links and `/map?bill=...` deep links remain 100% compatible.
LEGACY_10_SPECS: Dict[str, Dict[str, Any]] = {
    "s1498": {
        "id": "trade_agreements_public_consultation",
        "gid": "uk.org.publicwhip/debate/2026-11-26.40.1",
        "short_title": "Trade Deals Public Consultation",
        "stage": "Second Reading (Main Bill)",
        "question_plain": "Legislate mandatory public consultation, impact analysis, and labour-rights safeguards before ministers sign covered free trade agreements.",
        "pro_abundance_vote_override": "aye",
    },
    "s1529": {
        "id": "truth_in_political_advertising",
        "gid": "uk.org.publicwhip/debate/2026-11-25.151.1",
        "short_title": "Truth in Political Advertising & Spending Loopholes",
        "stage": "Consideration in Detail (Crossbench Amendments)",
        "question_plain": "Add statutory truth-in-political-advertising and deepfake rules and strip expanded third-party how-to-vote spending exemptions.",
        "pro_abundance_vote_override": "aye",
    },
    "r7549": {
        "id": "child_support_debt_collection_amendment",
        "gid": "uk.org.publicwhip/debate/2026-11-25.8.1",
        "short_title": "Ending Child Support Financial Abuse (Debt Enforcement)",
        "stage": "Second Reading Amendment (Opposition)",
        "question_plain": "Note that over 230,000 parents owe $2 billion in unpaid child support and urge stronger collection enforcement alongside the main bill.",
        "pro_abundance_vote_override": "aye",
    },
    "r7569": {
        "id": "pbs_allowable_dollar_discount",
        "gid": "uk.org.publicwhip/debate/2026-11-24.94.1",
        "short_title": "Cheaper Medicines ($1 PBS Pharmacy Discount)",
        "stage": "Consideration in Detail (Crossbench Amendments)",
        "question_plain": "Reinstate the optional $1 pharmacy discount on PBS scripts so chemists can discount medicines below the co-payment at zero budget cost.",
        "pro_abundance_vote_override": "aye",
    },
    "r7559": {
        "id": "domestic_gas_licence_10yr_cap",
        "gid": "uk.org.publicwhip/debate/2026-10-29.70.1",
        "short_title": "Domestic Gas Reservation (10-Year Export Licence Cap)",
        "stage": "Consideration in Detail (Crossbench Amendment)",
        "question_plain": "Cap new LNG export licences under the domestic gas reservation scheme at 10 years instead of 20 to 50 years so domestic supply rules stay flexible.",
        "pro_abundance_vote_override": "aye",
    },
    "r7555": {
        "id": "minimum_tax_discretionary_trusts",
        "gid": "uk.org.publicwhip/debate/2026-10-29.30.1",
        "short_title": "30% Minimum Tax on Discretionary Family Trusts",
        "stage": "Third Reading (Main Bill)",
        "question_plain": "Apply a 30 per cent minimum income tax rate to the net income of discretionary trusts starting 1 July 2028.",
        "pro_abundance_vote_override": "aye",
    },
    "r7487": {
        "id": "ndis_plan_sufficiency_safeguard",
        "gid": "uk.org.publicwhip/debate/2026-07-01.147.1",
        "short_title": "NDIS Participant Plan Sufficiency Safeguard",
        "stage": "Consideration in Detail (Crossbench Amendments)",
        "question_plain": "Add a legal safeguard triggering review protection if an NDIS plan change leaves a participant without enough funding for necessary supports.",
        "pro_abundance_vote_override": "aye",
    },
    "r7434": {
        "id": "medical_costs_finder_gap_transparency",
        "gid": "uk.org.publicwhip/debate/2026-06-25.27.1",
        "short_title": "Specialist Gap Fee Transparency (Medical Costs Finder)",
        "stage": "Consideration in Detail (Crossbench Amendments)",
        "question_plain": "Require the federal Medical Costs Finder website to publish typical specialist gap fees, high-fee flags, and upfront fee notices.",
        "pro_abundance_vote_override": "aye",
    },
    "r7503": {
        "id": "fuel_tax_credit_50m_corporate_cap",
        "gid": "uk.org.publicwhip/debate/2026-06-23.94.1",
        "short_title": "Fuel Tax Credit $50M Corporate Cap",
        "stage": "Second Reading Amendment (Crossbench)",
        "question_plain": "Call on the Government to cap corporate Fuel Tax Credits at $50 million per corporate group while exempting every farm and small business.",
        "pro_abundance_vote_override": "aye",
    },
    "r7493": {
        "id": "tax_reform_no1_negative_gearing_workers",
        "gid": "uk.org.publicwhip/debate/2026-06-04.52.1",
        "short_title": "Tax Reform No. 1 (Negative Gearing, CGT & Worker Offset)",
        "stage": "Third Reading (Main Bill)",
        "question_plain": "Introduce the permanent Working Australians Tax Offset (up to $250/yr), limit future negative gearing to new builds, and reform capital gains tax.",
        "pro_abundance_vote_override": "aye",
    },
}

# Additional featured landmark 2026 items (total 15 featured highlights)
EXTRA_FEATURED_KEYS = {
    "r7554",  # Tax Reform No. 3 (Trust tax + affordable housing negative gearing)
    "r7564",  # Private Health Insurance Rebate No. 2 (with pensioner/veteran carve-out)
    "r7553",  # Online Safety Digital Duty of Care
    "r7520",  # Interactive Gambling Ad Reform
    "m9",  # NACC Commissioner appointment transparency rejection
}

# Clean human-readable short titles for the 9 substantive non-bill motions (keyed by (date, divnumber))
MOTION_META: Dict[Tuple[str, int], Dict[str, str]] = {
    ("2026-11-26", 6): {
        "id": "m1",
        "short_title": "Censure Attempt Over Discretionary Trust Tax",
    },
    ("2026-11-25", 11): {
        "id": "m2",
        "short_title": "Censure Attempt Over Digital Duty of Care Debate",
    },
    ("2026-10-15", 1): {
        "id": "m3",
        "short_title": "Private Health Insurance Rebate Motion",
    },
    ("2026-09-14", 2): {
        "id": "m4",
        "short_title": "Censure Over Veterans Allied Health $5,000 Cap",
    },
    ("2026-09-10", 1): {
        "id": "m5",
        "short_title": "Native Forest Carbon Credits Disallowance",
    },
    ("2026-08-20", 3): {
        "id": "m6",
        "short_title": "Opposition Motion on $1 Trillion Debt",
    },
    ("2026-07-02", 3): {
        "id": "m7",
        "short_title": "Gambling Reform Bill Committee Inquiry",
    },
    ("2026-07-02", 1): {
        "id": "m8",
        "short_title": "Foreign Affairs Joint Committee Deputy Chair",
    },
    ("2026-07-01", 1): {
        "id": "m9",
        "short_title": "NACC Commissioner Appointment Scrutiny Block",
    },
}

# Crisp short titles for bills beyond the legacy 10
BILL_SHORT_TITLES: Dict[str, str] = {
    "r7554": "Tax Reform No. 3 (Trust Tax & Affordable Housing)",
    "r7553": "Online Safety Digital Duty of Care",
    "r7564": "Private Health Insurance Rebate No. 2 (Pensioner Carve-Out)",
    "r7523": "Passenger Movement Charge Increase ($70 to $80)",
    "r7566": "Tax Reform No. 4 (Start-Up CGT, R&D & EV FBT)",
    "r7544": "National Joint Replacement Register Device Levy",
    "r7540": "Illicit Tobacco Enforcement (80% Tax Cut Amendment)",
    "s1518": "Veterans Healthcare Without Caps (Senate Bill)",
    "r7497": "Private Health Insurance Rebate No. 1 (Pensioner Amendment)",
    "r7481": "Regulatory Reform Omnibus (Faster Consumer Redress)",
    "r7500": "Statute Update Bill (Technical Cleanup)",
    "r7512": "Social Media Minimum Age Enforcement Powers",
    "r7414": "Universal Outdoor Mobile Coverage Obligation",
    "r7522": "Cash Distribution Framework Bill",
    "r7501": "Universities Accord (Australian Tertiary Education Commission)",
    "r7527": "Counter-Terrorism Legislation Amendment",
    "r7507": "Foreign Relations (State & Territory Arrangements)",
    "r7458": "Combatting Illicit Tobacco Organised Crime Powers",
    "r7525": "News Media Bargaining Administration",
    "r7528": "News Journalism Payments (Small Publisher Share)",
    "r7520": "Gambling Advertising Reform (3-Year Ban Amendment)",
    "s1496": "Aged Care Human Override for Assessment Decisions",
    "r7491": "Health Insurance Incentive Payments & Medicare Measures",
    "r7406": "PBS Prescribing Expansion (Nurse & Podiatrist Rules)",
    "r7436": "Financial Reporting System Reform (External Reporting Australia)",
    "r7494": "Workplace Relations (Intractable Bargaining Safeguards)",
    "r7469": "Aviation Consumer Protection Bill",
    "r7492": "Tax Reform No. 1 Rates (30% Capital Gains Tax Floor)",
    "r7483": "Annual Budget Appropriation Bill (No. 1) 2026-27",
}


def _clean_text(text: str) -> str:
    """Normalize whitespace and guard against em-dashes or en-dashes in prose."""
    cleaned = re.sub(r"\s*[—–]\s*", ": ", str(text or ""))
    return re.sub(r"\s+", " ", cleaned).strip()


def _clean_short_quote(text: str, max_len: int = 135) -> str:
    """Preserve verbatim quote text cleanly, trimming only overly long excerpts."""
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(s) > max_len:
        s = s[: max_len - 3].rstrip() + "..."
    return s


def _make_stance_label(verdict: str, domain: str) -> str:
    """Clean, plain-English stance badge tailored to verdict and topic (zero em-dashes)."""
    if verdict == "PRO_ABUNDANCE":
        return {
            "housing": "Pro-housing",
            "medical": "Pro-health",
            "pay_gaps_income": "Pro-fairness",
            "employment": "Pro-workers",
            "education": "Pro-education",
            "food": "Pro-food",
            "insurance": "Pro-insurance",
            "energy": "Pro-energy",
            "fuel_transport": "Pro-transport",
            "water_environment": "Pro-environment",
            "integrity_democracy": "Pro-integrity",
        }.get(domain, "Pro-abundance")
    if verdict == "ANTI_ABUNDANCE":
        return {
            "housing": "Anti-housing",
            "medical": "Anti-health",
            "pay_gaps_income": "Anti-fairness",
            "fuel_transport": "Anti-transport",
            "water_environment": "Anti-climate",
            "integrity_democracy": "Anti-integrity",
        }.get(domain, "Anti-abundance")
    if verdict == "MIXED_TRADEOFF":
        return {
            "housing": "Mixed: Housing",
            "medical": "Mixed: Health",
            "pay_gaps_income": "Mixed: Tax",
            "employment": "Mixed: Workplace",
            "education": "Mixed: Education",
            "food": "Mixed: Food",
            "insurance": "Mixed: Insurance",
            "energy": "Mixed: Energy",
            "fuel_transport": "Mixed: Transport",
            "water_environment": "Mixed: Environment",
            "integrity_democracy": "Mixed: Integrity",
        }.get(domain, "Mixed: Safety")
    return "Neutral / Outside scope"


def _normalize_pro_vote(raw: Optional[str], verdict: str) -> str:
    v = str(raw or "").strip().lower()
    if v == "aye":
        return "aye"
    if v == "no":
        return "no"
    if verdict == "MIXED_TRADEOFF" or "depend" in v:
        return "mixed"
    return "none"


def _pick_primary_division(
    item: Dict[str, Any],
    is_bill: bool,
    divs_by_key: Dict[Tuple[str, int], Dict[str, Any]],
    divs_by_gid: Dict[str, Dict[str, Any]],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    sdivs = item.get("substantive_divisions") or []
    if not sdivs:
        raise ValueError(f"Item has no substantive_divisions: {item.get('bill_id') or item.get('title')}")

    if is_bill and item.get("bill_id") in LEGACY_10_SPECS:
        legacy_gid = LEGACY_10_SPECS[item["bill_id"]]["gid"]
        db = divs_by_gid[legacy_gid]
        target_key = (db["date"], int(db["divnumber"]))
        for dv in sdivs:
            if (dv["date"], int(dv["divnumber"])) == target_key:
                return dv, db
        raise RuntimeError(f"Legacy division {target_key} not found in PSR for {item['bill_id']}")

    if len(sdivs) == 1:
        dv = sdivs[0]
        return dv, divs_by_key[(dv["date"], int(dv["divnumber"]))]

    def score_dv(dv: Dict[str, Any]) -> Tuple[int, ...]:
        q = (dv.get("question") or "").lower()
        verdict_txt = str(dv.get("division_verdict") or "").lower()
        pv = str(dv.get("pro_abundance_vote") or "").strip().lower()
        has_clear = 1 if pv in ("aye", "no") else 0
        is_proc = 1 if ("procedural" in verdict_txt and "mislabelled" not in verdict_txt) or dv.get("division_verdict") == "PROCEDURAL_OR_NEUTRAL" else 0
        is_senate_agreed = 1 if ("senate" in q and "amendments be agreed" in q) or ("senate's amendments be agreed" in q) or ("agreement to senate amendments" in verdict_txt) else 0
        is_third = 1 if ("third time" in q or "third reading" in q) else 0
        is_bill_agreed = 1 if ("bill, as amended, be agreed" in q or "bill be agreed to" in q) else 0
        is_second_main = 1 if ("read a second time" in q and "amendment" not in q) else 0
        is_decisive_bill = 1 if (is_senate_agreed or is_third or is_bill_agreed or is_second_main) else 0
        is_clear_decisive = 1 if (has_clear and is_decisive_bill) else 0
        # For r7520 (Gambling Reform), prefer the headline 3-year phased ad ban amendment (div 6) over minor lottery exemption (div 5)
        is_headline_ban = 1 if ("3-year phased ban" in verdict_txt or "full murphy-report" in verdict_txt) else 0
        db = divs_by_key[(dv["date"], int(dv["divnumber"]))]
        total_votes = int(db["aye_count"]) + int(db["no_count"])
        return (
            1 - is_proc,
            is_clear_decisive,
            has_clear,
            is_headline_ban,
            is_third,
            is_senate_agreed,
            is_bill_agreed,
            is_second_main,
            total_votes,
            dv["date"],
            int(dv["divnumber"]),
        )

    best = max(sdivs, key=score_dv)
    return best, divs_by_key[(best["date"], int(best["divnumber"]))]


def _trim_arguments(args_list: List[Dict[str, Any]], limit: int = 1) -> List[Dict[str, Any]]:
    out = []
    for a in (args_list or [])[:limit]:
        out.append({
            "speaker": str(a.get("speaker") or "").strip(),
            "party": str(a.get("party") or "").strip(),
            "electorate": str(a.get("electorate") or "").strip(),
            "date": str(a.get("date") or "").strip(),
            "speech_id": str(a.get("speech_id") or "").strip(),
            "hansard_url": str(a.get("hansard_url") or "").strip(),
            "point": _clean_text(a.get("point") or ""),
            "quote": _clean_short_quote(a.get("quote") or ""),
        })
    return out


LAW_STATUSES = {"Act", "Assent", "Passed Both Houses"}

PRO_VOICES_SIDE_AMENDMENT_IDS = {"r7414", "r7522", "r7491", "r7406", "r7469", "r7544"}

FAILED_CROSSBENCH_AMENDMENT_IDS = {
    "child_support_debt_collection_amendment",
    "pbs_allowable_dollar_discount",
    "domestic_gas_licence_10yr_cap",
    "ndis_plan_sufficiency_safeguard",
    "medical_costs_finder_gap_transparency",
    "fuel_tax_credit_50m_corporate_cap",
    "truth_in_political_advertising",
    "r7497",
    "r7520",
    "r7528",
}


def _classify_bill_outcome(
    item_id: str,
    item_type: str,
    bill_status: str,
    verdict: str,
    pro_vote: str,
    raw_outcome: str,
) -> Tuple[str, str, str, str]:
    """Return (outcome_display, result_outcome, vote_context_note, adjusted_pro_vote).

    result_outcome is strictly one of: "good" | "bad" | "mixed" | "neutral".
    """
    is_law = bill_status in LAW_STATUSES
    div_passed = raw_outcome in ("passed", "amended")

    # 1. s1518: 85 Aye / 40 No House motion to defer debate on Veterans Healthcare Without Caps Bill
    if item_id == "s1518":
        return (
            "Passed (debate stalled)",
            "bad",
            "85 MPs voted Aye to defer debate and stall this bill; 40 voted No to keep it moving.",
            "no",
        )

    # 1b. r7540: 40 Aye / 97 No Opposition amendment to slash federal tobacco excise by 80%
    if item_id == "r7540":
        return (
            "Amendment voted down",
            "good",
            "The main illicit tobacco enforcement bill became law on the voices; this recorded vote blocked an amendment to cut tobacco tax by 80%.",
            "no",
        )

    # 2. r7500: Statute Update Bill procedural scheduling deferral (Before Reps)
    if item_id == "r7500":
        return (
            "Debate deferred",
            "neutral",
            "84 MPs voted Aye to defer Senate amendments to the next sitting day.",
            pro_vote,
        )

    # 3. 7 PRO_ABUNDANCE bills that passed on the voices (or passed House) while a side amendment was voted on
    if item_id in PRO_VOICES_SIDE_AMENDMENT_IDS:
        if item_id == "r7469":
            return (
                "Passed House",
                "good",
                "Bill passed the House on the voices; the recorded roll call below was on a side amendment.",
                pro_vote,
            )
        if item_id == "r7544":
            return (
                "Became law",
                "good",
                "Bill became law on the voices; the recorded roll call below was on a side amendment.",
                "none",
            )
        if item_id == "r7406":
            return (
                "Became law",
                "good",
                "Bill became law on the voices; the recorded roll call below was on House reasons for a Senate amendment.",
                pro_vote,
            )
        return (
            "Became law",
            "good",
            "Bill became law on the voices; the recorded roll call below was on a side amendment.",
            pro_vote,
        )

    # 4. Explicit failed crossbench amendment cards
    if item_id in FAILED_CROSSBENCH_AMENDMENT_IDS:
        if is_law:
            note = "The main bill passed, but this amendment was voted down."
        elif bill_status == "Not Proceeding":
            note = "This bill did not proceed; a later rebate bill passed with a pensioner carve-out."
        else:
            note = ""
        return ("Amendment voted down", "bad", note, pro_vote)

    # 5. Remaining PRO_ABUNDANCE bills and motions
    if verdict == "PRO_ABUNDANCE":
        if is_law:
            return ("Became law", "good", "", pro_vote)
        if div_passed:
            return ("Passed", "good", "", pro_vote)
        return ("Voted down", "bad", "", pro_vote)

    # 6. Remaining ANTI_ABUNDANCE bills and motions
    if verdict == "ANTI_ABUNDANCE":
        if div_passed:
            if bill_status == "Before Senate":
                return ("Passed House", "bad", "", pro_vote)
            if is_law:
                return ("Became law", "bad", "", pro_vote)
            return ("Passed", "bad", "", pro_vote)
        return ("Voted down", "good", "", pro_vote)

    # 7. Remaining MIXED_TRADEOFF and PROCEDURAL_OR_NEUTRAL bills/motions
    if item_id == "r7566":
        return (
            "Passed House",
            "mixed",
            "Bill passed the House; the recorded roll call below was on a side amendment.",
            pro_vote,
        )

    if is_law:
        if div_passed:
            res = "good" if (verdict == "MIXED_TRADEOFF" and pro_vote == "aye") else (
                "mixed" if verdict == "MIXED_TRADEOFF" else "neutral"
            )
            return ("Became law", res, "", pro_vote)
        res = "mixed" if verdict == "MIXED_TRADEOFF" else "neutral"
        return (
            "Became law",
            res,
            "Bill became law; the recorded roll call below was on a side amendment.",
            pro_vote,
        )

    res = "mixed" if verdict == "MIXED_TRADEOFF" else "neutral"
    disp = "Passed" if div_passed else "Voted down"
    return (disp, res, "", pro_vote)


def build_bills_spotlight() -> Dict[str, Any]:
    for required in (SEMANTIC_REVIEW_PATH, HANSARD_DB_PATH, DIRECT_VOTES_PATH, PARLIAMENT_DIRECT_PATH):
        if not required.exists():
            raise FileNotFoundError(f"Missing required input file: {required}")

    sem_review = json.loads(SEMANTIC_REVIEW_PATH.read_text(encoding="utf-8"))
    direct_votes = json.loads(DIRECT_VOTES_PATH.read_text(encoding="utf-8"))
    parl_direct = json.loads(PARLIAMENT_DIRECT_PATH.read_text(encoding="utf-8"))

    dv_by_div = direct_votes.get("by_division_key") or {}
    pd_by_div = parl_direct.get("by_division_key") or {}
    if len(dv_by_div) != 150:
        raise RuntimeError(f"Expected 150 divisions in direct_votes.json, found {len(dv_by_div)}")

    conn = sqlite3.connect(str(HANSARD_DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
        div_cols = {r[1] for r in conn.execute("PRAGMA table_info(divisions)").fetchall()}
        extra_cols = [c for c in ("divnumber", "bill_id", "aph_bill_url", "hansard_url") if c in div_cols]
        select_cols = ["gid", "date", "heading", "aye_count", "no_count", "openaustralia_url"] + extra_cols
        all_divisions = conn.execute(f"SELECT {', '.join(select_cols)} FROM divisions").fetchall()
        all_votes = conn.execute("SELECT division_gid, person_id, vote FROM division_votes").fetchall()
    finally:
        conn.close()

    div_by_gid = {r["gid"]: dict(r) for r in all_divisions}
    div_by_key = {(r["date"], int(r["divnumber"])): dict(r) for r in all_divisions}

    votes_by_gid: Dict[str, Dict[str, str]] = {}
    voted_dates_by_person: Dict[str, Set[str]] = {}
    for v in all_votes:
        gid = str(v["division_gid"] or "").strip()
        pid = str(v["person_id"] or "").strip()
        vote_norm = str(v["vote"] or "").strip().lower()
        if not gid or not pid or vote_norm not in ("aye", "no") or gid not in div_by_gid:
            continue
        votes_by_gid.setdefault(gid, {})[pid] = vote_norm
        d_date = div_by_gid[gid].get("date")
        if d_date:
            voted_dates_by_person.setdefault(pid, set()).add(d_date)

    # Accurate absent_from_floor_gaps (verified by semantic reading of all 48 items)
    housing_div_count = 0  # 0 divisions on direct rent caps or public-housing targets (tax bills covered separately)
    supermarket_div_count = 0
    insurance_afford_div_count = 0  # 0 divisions on general home/car/life insurance (PHI rebates covered separately)

    housing_speech_pct = 14.5
    total_speeches_indexed = int(meta.get("speech_count") or 0)
    if ATTENTION_PATH.exists():
        att = json.loads(ATTENTION_PATH.read_text(encoding="utf-8"))
        for item in att.get("domain_summary") or []:
            if item.get("id") == "housing_shelter":
                housing_speech_pct = float(item.get("speech_pct") or 14.5)
                break

    absent_from_floor_gaps = {
        "housing_divisions": housing_div_count,
        "housing_speech_pct": housing_speech_pct,
        "total_speeches_indexed": total_speeches_indexed,
        "supermarket_pricing_divisions": supermarket_div_count,
        "insurance_affordability_divisions": insurance_afford_div_count,
        "note": (
            f"Verified by reading all 39 voted 2026 bills, 9 substantive motions, and {len(all_divisions)} House divisions "
            f"in this 40-sitting-day window: Parliament held floor votes on housing tax settings (Tax Reform No. 1 and No. 3) "
            f"and Private Health Insurance rebates, but 0 divisions on supermarket pricing, direct rent caps or public-housing "
            f"targets, or general home, car, strata, or life insurance "
            f"(despite housing appearing in {housing_speech_pct}% of all {total_speeches_indexed:,} House speeches)."
        ),
    }

    div_keys_sorted = sorted(dv_by_div.keys())
    mp_lookup: Dict[str, Dict[str, Any]] = {}
    for dk in div_keys_sorted:
        dv_rec = dv_by_div[dk]
        pd_rec = pd_by_div.get(dk) or {}
        mp_lookup[dk] = {
            "division": dv_rec["division"],
            "person_id": str(dv_rec["person_id"]),
            "speaker_name": dv_rec["speaker_name"],
            "party": str(pd_rec.get("party") or "Unknown").strip(),
            "is_speaker": bool(dv_rec.get("is_speaker")),
            "is_minister": bool(dv_rec.get("is_minister")),
        }

    # Combine all 39 voted bills + 9 substantive non-bill motions (48 items)
    raw_items: List[Tuple[str, Dict[str, Any]]] = [
        ("bill", b) for b in sem_review["bills"]
    ] + [
        ("motion", m) for m in sem_review["substantive_non_bill_motions"]
    ]
    assert len(raw_items) == 48, f"Expected 48 items, got {len(raw_items)}"

    spotlight_bills: List[Dict[str, Any]] = []
    votes_lookup_by_id: Dict[str, Dict[str, str]] = {}
    seen_ids: Set[str] = set()

    for item_type, item in raw_items:
        is_bill = item_type == "bill"
        bill_id = str(item.get("bill_id") or "").strip()
        sel_dv, db_div = _pick_primary_division(item, is_bill, div_by_key, div_by_gid)

        gid = db_div["gid"]
        div_date = db_div["date"]
        divnumber = int(db_div["divnumber"])

        if is_bill and bill_id in LEGACY_10_SPECS:
            leg = LEGACY_10_SPECS[bill_id]
            item_id = leg["id"]
            short_title = leg["short_title"]
            question_plain = leg["question_plain"]
            stage = leg["stage"]
            pro_vote = leg["pro_abundance_vote_override"]
            is_featured = True
        elif is_bill:
            item_id = bill_id
            short_title = BILL_SHORT_TITLES.get(bill_id) or _clean_text(item["title"])
            dv_note = _clean_text(sel_dv.get("division_verdict") or "")
            q_raw = _clean_text(sel_dv.get("question") or "")
            # Prefer human-readable division_verdict sentence if it's descriptive, else plain_summary
            if dv_note and dv_note not in ("PRO_ABUNDANCE", "ANTI_ABUNDANCE", "MIXED_TRADEOFF", "PROCEDURAL_OR_NEUTRAL"):
                question_plain = dv_note
            elif q_raw and not q_raw.lower().startswith("the question is that the amendment"):
                question_plain = q_raw
            else:
                question_plain = _clean_text(item.get("plain_summary") or "")
            stage = "House Division"
            pro_vote = _normalize_pro_vote(sel_dv.get("pro_abundance_vote"), item["verdict"])
            is_featured = item_id in EXTRA_FEATURED_KEYS
        else:
            mmeta = MOTION_META[(div_date, divnumber)]
            item_id = mmeta["id"]
            short_title = mmeta["short_title"]
            question_plain = _clean_text(item.get("plain_summary") or "")
            stage = "Substantive Motion"
            pro_vote = _normalize_pro_vote(sel_dv.get("pro_abundance_vote") or item.get("pro_abundance_vote"), item["verdict"])
            is_featured = item_id in EXTRA_FEATURED_KEYS

        assert item_id not in seen_ids, f"Duplicate spotlight item id: {item_id}"
        seen_ids.add(item_id)

        # Exact 150-MP 5-bucket vote tally from hansard_fts.sqlite
        div_votes_map = votes_by_gid.get(gid, {})
        totals = {"aye": 0, "no": 0, "sat_out": 0, "absent": 0, "speaker": 0}
        party_breakdown: Dict[str, Dict[str, int]] = {}
        votes_by_division_key: Dict[str, str] = {}

        for dk in div_keys_sorted:
            mp = mp_lookup[dk]
            pid = mp["person_id"]
            party = mp["party"]
            pb = party_breakdown.setdefault(party, {"aye": 0, "no": 0, "sat_out": 0, "absent": 0, "speaker": 0})
            recorded = div_votes_map.get(pid)
            if recorded == "aye":
                status = "aye"
            elif recorded == "no":
                status = "no"
            elif mp["is_speaker"]:
                status = "speaker"
            elif div_date in voted_dates_by_person.get(pid, set()):
                status = "sat_out"
            else:
                status = "absent"
            totals[status] += 1
            pb[status] += 1
            votes_by_division_key[dk] = status

        totals["did_not_vote_aye"] = totals["no"] + totals["sat_out"] + totals["absent"]
        if totals["aye"] + totals["no"] + totals["sat_out"] + totals["absent"] + totals["speaker"] != 150:
            raise AssertionError(f"150-MP identity failed on {item_id}: {totals}")

        passed = int(db_div["aye_count"]) > int(db_div["no_count"])
        q_low = (sel_dv.get("question") or "").lower()
        if passed and "as amended" in q_low:
            outcome = "amended"
        elif passed:
            outcome = "passed"
        else:
            outcome = "defeated"

        bill_status = str(item.get("status") or "").strip() if is_bill else "Motion"
        if not bill_status:
            bill_status = "Motion" if not is_bill else "Unknown"

        verdict_val = str(item.get("verdict") or "PROCEDURAL_OR_NEUTRAL")
        domain_val = str(item.get("domain") or "other_outside_scope")
        plain_summary_val = _clean_text(item.get("plain_summary") or "")

        # Align card verdict/title/summary strictly to the specific vote shown so
        # Pro-abundance cards always pair with Aye and Anti-abundance cards always pair with No.
        if item_id == "truth_in_political_advertising":
            verdict_val = "PRO_ABUNDANCE"
            short_title = "Truth in Political Advertising Amendment"
            plain_summary_val = (
                "Crossbench amendment to add truth-in-political-advertising laws and block third-party "
                "spending-cap loopholes in the Commonwealth Electoral Amendment Bill 2026. The main bill "
                "widened exemptions and passed, while this amendment was voted down."
            )
        elif item_id == "r7540":
            verdict_val = "ANTI_ABUNDANCE"
            short_title = "80% Tobacco Excise Cut Amendment (Illicit Tobacco Bill)"
            plain_summary_val = (
                "Opposition amendment to slash federal tobacco excise by 80 per cent during debate on the "
                "Illicit Tobacco Enforcement Bill. MPs voted this tax-cut amendment down 97 to 40, while "
                "the main illicit tobacco enforcement bill became law on the voices."
            )
        elif item_id == "s1518":
            verdict_val = "ANTI_ABUNDANCE"
            short_title = "Motion to Defer Veterans Healthcare Without Caps Bill"
            plain_summary_val = (
                "House motion to defer debate on the private Senate bill removing cost and visit caps on "
                "veterans' medical treatment. Voting Aye stalled the bill; voting No kept it moving."
            )

        outcome_display, result_outcome, vote_context_note, pro_vote = _classify_bill_outcome(
            item_id=item_id,
            item_type=item_type,
            bill_status=bill_status,
            verdict=verdict_val,
            pro_vote=pro_vote,
            raw_outcome=outcome,
        )
        outcome_label = outcome_display

        cit = item.get("citations") or {}
        aph_bill_url = str(cit.get("aph_bill_url") or db_div.get("aph_bill_url") or "").strip()
        em_url = str(cit.get("explanatory_memorandum_url") or "").strip()
        digest_url = str(cit.get("bills_digest_url") or "").strip()
        hansard_url = str(sel_dv.get("hansard_url") or db_div.get("hansard_url") or "").strip()
        if not hansard_url and cit.get("hansard_urls"):
            hansard_url = str(cit["hansard_urls"][0]).strip()
        primary_url = aph_bill_url or hansard_url

        sorted_parties = {
            p: {k: v for k, v in counts.items() if v > 0}
            for p, counts in sorted(party_breakdown.items(), key=lambda kv: (-sum(kv[1].values()), kv[0]))
        }

        bill_obj: Dict[str, Any] = {
            "id": item_id,
            "item_type": item_type,
            "bill_id": bill_id,
            "bill_status": bill_status,
            "title": _clean_text(item["title"]),
            "short_title": _clean_text(short_title),
            "stage": stage,
            "date": div_date,
            "division_gid": gid,
            "divnumber": divnumber,
            "domain": domain_val,
            "verdict": verdict_val,
            "stance_label": _make_stance_label(verdict_val, domain_val),
            "pro_abundance_vote": pro_vote,
            "outcome": outcome,
            "outcome_label": outcome_label,
            "outcome_display": outcome_display,
            "result_outcome": result_outcome,
            "vote_context_note": _clean_text(vote_context_note),
            "plain_summary": plain_summary_val,
            "question_plain": _clean_text(question_plain),
            "reasoning": _clean_text(item.get("reasoning") or ""),
            "arguments_for": _trim_arguments(item.get("arguments_for") or [], limit=1),
            "arguments_against": _trim_arguments(item.get("arguments_against") or [], limit=1),
            "totals": totals,
            "party_breakdown": sorted_parties,
            "citations": {
                "aph_bill_url": aph_bill_url,
                "explanatory_memorandum_url": em_url,
                "bills_digest_url": digest_url,
                "hansard_url": hansard_url,
                "url": primary_url,
            },
            "is_featured": is_featured,
        }
        votes_lookup_by_id[item_id] = votes_by_division_key
        spotlight_bills.append(bill_obj)

    # Sort newest first (date desc, divnumber desc)
    spotlight_bills.sort(key=lambda b: (b["date"], b["divnumber"], b["id"]), reverse=True)

    # Build compact per-MP summaries across all 48 items
    scored_items = [b for b in spotlight_bills if b["pro_abundance_vote"] in ("aye", "no")]
    scored_total = len(scored_items)
    spotlight_total = len(spotlight_bills)

    by_division_key: Dict[str, Dict[str, Any]] = {}
    for dk in div_keys_sorted:
        mp = mp_lookup[dk]
        compact_bills: List[Dict[str, Any]] = []
        aye_c = no_c = sat_c = abs_c = spk_c = 0
        pro_aligned_c = 0

        for b in spotlight_bills:
            v = votes_lookup_by_id[b["id"]][dk]
            if v == "aye":
                aye_c += 1
            elif v == "no":
                no_c += 1
            elif v == "sat_out":
                sat_c += 1
            elif v == "absent":
                abs_c += 1
            elif v == "speaker":
                spk_c += 1

            pv = b["pro_abundance_vote"]
            if mp["is_speaker"] or pv not in ("aye", "no"):
                aligned: Optional[bool] = None
            else:
                aligned = (v == pv)
                if aligned:
                    pro_aligned_c += 1

            compact_bills.append({"id": b["id"], "vote": v, "aligned": aligned})

        if aye_c + no_c + sat_c + abs_c + spk_c != spotlight_total:
            raise AssertionError(f"Per-MP spotlight identity failed for {dk}")

        pro_pct = None if mp["is_speaker"] or scored_total == 0 else round((pro_aligned_c / scored_total) * 100.0, 1)
        by_division_key[dk] = {
            "division": mp["division"],
            "speaker_name": mp["speaker_name"],
            "party": mp["party"],
            "is_speaker": mp["is_speaker"],
            "is_minister": mp["is_minister"],
            "spotlight_total": spotlight_total,
            "pro_abundance_count": pro_aligned_c,
            "pro_abundance_scored_total": scored_total,
            "pro_abundance_pct": pro_pct,
            "aye_pct": pro_pct,
            "aye_count": aye_c,
            "no_count": no_c,
            "sat_out_count": sat_c,
            "absent_count": abs_c,
            "speaker_count": spk_c,
            "did_not_vote_aye_count": no_c + sat_c + abs_c,
            "bills": compact_bills,
        }

    # Exact verdict and result_outcome counts across all 48 items
    vc = {"PRO_ABUNDANCE": 0, "ANTI_ABUNDANCE": 0, "MIXED_TRADEOFF": 0, "PROCEDURAL_OR_NEUTRAL": 0}
    roc = {"good": 0, "bad": 0, "mixed": 0, "neutral": 0}
    for b in spotlight_bills:
        vc[b["verdict"]] = vc.get(b["verdict"], 0) + 1
        roc[b["result_outcome"]] = roc.get(b["result_outcome"], 0) + 1

    # Hard invariants (#559 Rule 8)
    for b in spotlight_bills:
        if b["verdict"] in ("PRO_ABUNDANCE", "ANTI_ABUNDANCE"):
            assert b["result_outcome"] in ("good", "bad"), f"Missing good/bad border on {b['id']}: {b['result_outcome']}"
        if b["bill_status"] in LAW_STATUSES:
            assert b["outcome_display"] != "Voted down", f"Law bill displays plain Voted down: {b['id']}"
        if b["id"] in ("s1518", "r7500"):
            assert b["outcome_display"] != "Passed", f"Stalled/deferred bill displays Passed: {b['id']}"
        if b["verdict"] == "ANTI_ABUNDANCE":
            assert b["pro_abundance_vote"] != "aye", f"ANTI_ABUNDANCE card cannot have pro_abundance_vote='aye': {b['id']}"
        if b["verdict"] == "PRO_ABUNDANCE":
            assert b["pro_abundance_vote"] != "no", f"PRO_ABUNDANCE card cannot have pro_abundance_vote='no': {b['id']}"

    payload: Dict[str, Any] = {
        "generated_at": utc_now_iso(),
        "source": "Parliament of Australia APH Bills Register & Hansard (via OpenAustralia XML, verified verbatim against local hansard_fts.sqlite and parliament_semantic_review.json)",
        "license": "CC BY-NC-ND 3.0 AU (OpenAustralia / Commonwealth of Australia Hansard)",
        "window": {
            "earliest_date": meta.get("earliest_date", ""),
            "latest_date": meta.get("latest_date", ""),
            "sitting_days_indexed": int(meta.get("sitting_days_indexed") or 0),
            "total_divisions_indexed": len(all_divisions),
            "spotlight_bills_count": spotlight_total,
            "reviewed_bills_count": sum(1 for b in spotlight_bills if b["item_type"] == "bill"),
            "reviewed_motions_count": sum(1 for b in spotlight_bills if b["item_type"] == "motion"),
            "scored_pro_abundance_items": scored_total,
            "pro_abundance_count": vc["PRO_ABUNDANCE"],
            "anti_abundance_count": vc["ANTI_ABUNDANCE"],
            "mixed_tradeoff_count": vc["MIXED_TRADEOFF"],
            "neutral_count": vc["PROCEDURAL_OR_NEUTRAL"],
            "result_outcome_counts": roc,
        },
        "methodology_note": _clean_text(METHODOLOGY_NOTE),
        "absent_from_floor_gaps": absent_from_floor_gaps,
        "spotlight_bills": spotlight_bills,
        "by_division_key": by_division_key,
    }

    # Verify zero em-dashes in our prose fields
    for b in spotlight_bills:
        for fld in ("title", "short_title", "plain_summary", "question_plain", "reasoning", "outcome_display", "vote_context_note"):
            if "—" in b[fld] or "–" in b[fld]:
                raise AssertionError(f"Dash found in {b['id']}.{fld}: {b[fld]}")

    # Write compact JSON (separators=(",", ":")) to keep size well under 600 KB
    tmp = OUTPUT_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    os.chmod(tmp, 0o644)
    tmp.replace(OUTPUT_PATH)

    size_bytes = OUTPUT_PATH.stat().st_size
    print(f"[bills_spotlight] Wrote {OUTPUT_PATH} ({size_bytes:,} bytes, {size_bytes/1024:.1f} KB, mode 0644)")
    print(
        f"[bills_spotlight] Items: {spotlight_total} (bills={payload['window']['reviewed_bills_count']}, "
        f"motions={payload['window']['reviewed_motions_count']}), scored={scored_total}, "
        f"verdicts={vc}, result_outcomes={roc}, divisions={len(by_division_key)}"
    )
    return payload


def main() -> None:
    build_bills_spotlight()


if __name__ == "__main__":
    main()
