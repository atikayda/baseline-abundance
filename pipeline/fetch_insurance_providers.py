#!/usr/bin/env python3
"""
Provider-Level Insurance Pricing, Payout Ratios & Claims Acceptance Pipeline (Wave 6C).

Pure Python stdlib pipeline combining three official keyless Australian datasets:
1. PrivateHealth.gov.au Open PHIS Product Feed (Dec 2026 ZIP on data.gov.au, CC BY 3.0 AU)
   Stream-parses all active Open, non-corporate Hospital policies across all 8 states/territories
   (NSW/ACT shared risk-equalisation pool, VIC, QLD, SA, WA, TAS, NT) × 4 family scales
   (Single, Couple, Family, SingleParent) × 4 clinical tiers (Basic, Bronze, Silver, Gold).
2. APRA Annual Private Health Insurance Performance Statistics Database (FY 2024–25)
   Per-insurer Health Insurance Business (HIB) payout ratio (% returned as benefits),
   Hospital vs Extras payout ratios, management expense ratio (%), market share (% of HIB
   premium revenue), and Not-for-profit vs For-profit classification across all 30 funds.
3. APRA Life Insurance Claims and Disputes Statistics (Year Ended Jun 2026)
   Per-insurer claim admittance/acceptance rate (%), average decision time (months & days),
   and dispute rate (per 100,000 lives insured) across Group Super, Individual Advised, and
   Individual Non-Advised channels for Death, TPD, and Income Protection (DII).

Output:
- data/processed/insurance_providers.json (<350 KB, 0644)
Cache:
- data/cache/insurance_providers/
"""

from __future__ import annotations

import argparse
import math
import os
import re
import statistics
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    CACHE_DIR,
    PROCESSED_DIR,
    atomic_write_json,
    fetch_cached_bytes,
    get_cache_path,
    utc_now_iso,
)

UA_HDR = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
    )
}

PHIS_ZIP_URL = (
    "https://data.gov.au/data/dataset/8ab10b1f-6eac-423c-abc5-bbffc31b216c/"
    "resource/233f74c0-d721-4612-a8c4-84b78622c345/download/privatehealth-01-dec-2026.zip"
)
APRA_PHI_ANNUAL_URL = (
    "https://www.apra.gov.au/system/files/2026-01/"
    "Annual%20private%20health%20insurance%20performance%20statistics%20database%20-%202024-2025%20%282%29.xlsx"
)
APRA_LIFE_CLAIMS_URL = (
    "https://www.apra.gov.au/system/files/2026-10/"
    "Life%20insurance%20claims%20and%20disputes%20data%20June%202026.xlsx"
)

PHOL_NS = "{http://admin.privatehealth.gov.au/ws/Schemas}"
XLSX_NS_M = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
XLSX_NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
COL_REF_RE = re.compile(r"^([A-Z]+)")

ALL_STATES = ("NSW", "VIC", "QLD", "SA", "WA", "TAS", "ACT", "NT")
ALL_SCALES = ("Single", "Couple", "Family", "SingleParent")
ALL_TIERS = ("Basic", "Bronze", "Silver", "Gold")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def safe_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    s = str(val).strip().replace(",", "")
    if not s or s.lower() in ("*", "na", "n/a", "np", "..", "-", "null", "none"):
        return None
    try:
        v = float(s)
        return None if (math.isnan(v) or math.isinf(v)) else v
    except ValueError:
        return None


def _col_index(letters: str) -> int:
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def read_xlsx_sheet(path: Path, target_name: str) -> List[List[str]]:
    with zipfile.ZipFile(path) as zf:
        ss: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall(f"{{{XLSX_NS_M}}}si"):
                ss.append("".join(t.text or "" for t in si.iter(f"{{{XLSX_NS_M}}}t")))

        wb = ET.fromstring(zf.read("xl/workbook.xml"))
        rels = {
            r.attrib["Id"]: r.attrib["Target"]
            for r in ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
            if "Id" in r.attrib and "Target" in r.attrib
        }

        tgt: Optional[str] = None
        for s in wb.findall(f".//{{{XLSX_NS_M}}}sheet"):
            if s.attrib.get("name", "").strip().lower() == target_name.strip().lower():
                rid = s.attrib.get(f"{{{XLSX_NS_R}}}id", "")
                if rid in rels:
                    t = rels[rid].lstrip("/")
                    tgt = t if t.startswith("xl/") else "xl/" + t
                    break
        if not tgt:
            raise ValueError(f"Sheet {target_name!r} not found in {path.name}")

        rows: List[List[str]] = []
        with zf.open(tgt) as fh:
            for _, elem in ET.iterparse(fh, events=("end",)):
                if elem.tag != f"{{{XLSX_NS_M}}}row":
                    continue
                vals: List[str] = []
                for c in elem.findall(f"{{{XLSX_NS_M}}}c"):
                    ref = c.attrib.get("r", "")
                    m = COL_REF_RE.match(ref)
                    ci = _col_index(m.group(1)) if m else len(vals)
                    while len(vals) <= ci:
                        vals.append("")
                    ct = c.attrib.get("t", "")
                    v = ""
                    if ct == "s":
                        ve = c.find(f"{{{XLSX_NS_M}}}v")
                        if ve is not None and ve.text is not None:
                            si_i = int(ve.text)
                            if 0 <= si_i < len(ss):
                                v = ss[si_i]
                    elif ct == "inlineStr":
                        v = "".join(t.text or "" for t in c.iter(f"{{{XLSX_NS_M}}}t"))
                    else:
                        ve = c.find(f"{{{XLSX_NS_M}}}v")
                        if ve is not None and ve.text is not None:
                            v = ve.text
                    vals[ci] = v.strip()
                if any(vals):
                    rows.append(vals)
                elem.clear()
        return rows


def classify_not_for_profit(corp_structure: str) -> bool:
    s = (corp_structure or "").strip().lower()
    # Evaluate the insurer's own operating basis before any parent-group clause ("owned by")
    own = s.split("owned by")[0]
    if "not-for-profit" in own or "not for profit" in own or "mutual" in own:
        return True
    return False


# ---------------------------------------------------------------------------
# 1. PrivateHealth.gov.au Dec 2026 Open Hospital Policies (8 states × 4 scales × 4 tiers)
# ---------------------------------------------------------------------------


def ingest_phis_hospital(force: bool = False) -> Tuple[Dict[str, Any], Dict[str, Dict[str, Any]]]:
    zip_path = get_cache_path("insurance_providers", "privatehealth_2026_12.zip")
    fetch_cached_bytes(PHIS_ZIP_URL, zip_path, force=force, timeout=180, retries=3, headers=UA_HDR)

    funds_meta: Dict[str, Dict[str, Any]] = {}
    with zipfile.ZipFile(zip_path) as zf:
        funds_name = next(n for n in zf.namelist() if n.startswith("Funds ") and n.endswith(".xml"))
        hosp_name = next(n for n in zf.namelist() if n.startswith("Hospital Open ") and n.endswith(".xml"))

        froot = ET.fromstring(zf.read(funds_name))
        for f in froot.findall(f"{PHOL_NS}Fund"):
            code = (f.findtext(f"{PHOL_NS}FundCode") or "").strip().upper()
            if not code:
                continue
            name = (f.findtext(f"{PHOL_NS}FundName") or code).strip()
            ftype = (f.findtext(f"{PHOL_NS}FundType") or "").strip()
            web = (f.findtext(f"{PHOL_NS}Website") or "").strip()
            cstruct = (f.findtext(f"{PHOL_NS}CorporateStructure") or "").strip()
            funds_meta[code] = {
                "code": code,
                "name": name,
                "fund_type": ftype,
                "is_open": ftype.lower() == "open",
                "is_not_for_profit": classify_not_for_profit(cstruct),
                "website": web,
            }

        # Stream-parse Hospital Open XML -> buckets[(state, scale, tier)] = list of policies
        buckets: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}
        total_xml_products = 0
        kept_open_non_corp = 0

        tier_map = {
            "Basic": "Basic",
            "BasicPlus": "Basic",
            "Bronze": "Bronze",
            "BronzePlus": "Bronze",
            "Silver": "Silver",
            "SilverPlus": "Silver",
            "Gold": "Gold",
        }

        with zf.open(hosp_name) as fh:
            for _, elem in ET.iterparse(fh, events=("end",)):
                if elem.tag != f"{PHOL_NS}Product":
                    continue
                total_xml_products += 1
                try:
                    status = (elem.findtext(f"{PHOL_NS}ProductStatus") or "").strip()
                    if status != "Open":
                        continue
                    fcode = (elem.findtext(f"{PHOL_NS}FundCode") or "").strip().upper()
                    finfo = funds_meta.get(fcode)
                    if not finfo or not finfo["is_open"]:
                        continue
                    # Exclude corporate-only plans (non-empty <Corporate> element)
                    corp_el = elem.find(f"{PHOL_NS}Corporate")
                    if corp_el is not None and (len(list(corp_el)) > 0 or (corp_el.text and corp_el.text.strip())):
                        continue

                    # Clinical tier
                    hc = elem.find(f"{PHOL_NS}HospitalCover")
                    raw_tier = (hc.findtext(f"{PHOL_NS}HospitalTier") if hc is not None else "") or ""
                    base_tier = tier_map.get(raw_tier.strip())
                    if not base_tier:
                        continue

                    # Scale / family type
                    wic = elem.find(f"{PHOL_NS}WhoIsCovered")
                    if wic is None:
                        continue
                    only_one = wic.attrib.get("OnlyOnePerson", "").lower() == "true"
                    if only_one:
                        scale = "Single"
                    else:
                        cov = wic.find(f"{PHOL_NS}Coverage")
                        if cov is None:
                            continue
                        n_adults = cov.attrib.get("NumberOfAdults", "")
                        has_child = any(
                            dc.attrib.get("Title") == "Child" and dc.attrib.get("Covered", "").lower() == "true"
                            for dc in cov.findall(f"{PHOL_NS}DependantCover")
                        )
                        if n_adults == "2" and not has_child:
                            scale = "Couple"
                        elif n_adults == "2" and has_child:
                            scale = "Family"
                        elif n_adults == "1" and has_child:
                            scale = "SingleParent"
                        else:
                            continue

                    monthly = safe_float(elem.findtext(f"{PHOL_NS}PremiumNoRebate"))
                    if monthly is None or monthly <= 20.0 or monthly > 2500.0:
                        continue

                    # Excess per person
                    exc_el = elem.find(f"{PHOL_NS}Excesses")
                    excess_aud = 0
                    if exc_el is not None:
                        ep = safe_float(exc_el.findtext(f"{PHOL_NS}ExcessPerPerson"))
                        if ep is None:
                            ep = safe_float(exc_el.findtext(f"{PHOL_NS}ExcessPerAdmission"))
                        if ep is not None:
                            excess_aud = int(round(ep))

                    pname = (elem.findtext(f"{PHOL_NS}Name") or "").strip()
                    if pname.lower().startswith("corporate ") or " corporate " in pname.lower():
                        continue
                    purl = (elem.findtext(f"{PHOL_NS}ProductURL") or "").strip() or finfo["website"]
                    raw_state = (elem.findtext(f"{PHOL_NS}State") or "").strip().upper()

                    if raw_state == "ALL":
                        target_states = list(ALL_STATES)
                    elif raw_state == "NSW":
                        # NSW and ACT share a single PHI risk-equalisation pricing pool
                        target_states = ["NSW", "ACT"]
                    elif raw_state in ALL_STATES:
                        target_states = [raw_state]
                    else:
                        continue

                    kept_open_non_corp += 1
                    rec = {
                        "insurer": finfo["name"],
                        "insurer_code": fcode,
                        "product_name": pname,
                        "tier": raw_tier.strip(),
                        "excess_aud": excess_aud,
                        "monthly_aud": round(monthly, 2),
                        "annual_aud": int(round(monthly * 12.0)),
                        "is_not_for_profit": finfo["is_not_for_profit"],
                        "url": purl,
                    }
                    for st in target_states:
                        buckets.setdefault((st, scale, base_tier), []).append(rec)
                finally:
                    elem.clear()

    by_state: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for st in ALL_STATES:
        by_state[st] = {}
        for scale in ALL_SCALES:
            by_state[st][scale] = {}
            for tier in ALL_TIERS:
                plist = buckets.get((st, scale, tier), [])
                if not plist:
                    by_state[st][scale][tier] = {
                        "policy_count": 0,
                        "median_monthly_aud": None,
                        "min_monthly_aud": None,
                        "max_monthly_aud": None,
                        "annual_spread_aud": None,
                        "cheapest_policies": [],
                    }
                    continue
                plist.sort(key=lambda x: (x["monthly_aud"], x["excess_aud"], x["insurer"]))
                prices = [x["monthly_aud"] for x in plist]
                med = round(statistics.median(prices), 2)
                mn = prices[0]
                mx = prices[-1]

                # Pick up to 6 cheapest policies from DISTINCT insurers (keep JSON compact <350 KB!)
                cheapest_distinct: List[Dict[str, Any]] = []
                seen_codes = set()
                for item in plist:
                    if item["insurer_code"] in seen_codes:
                        continue
                    seen_codes.add(item["insurer_code"])
                    cheapest_distinct.append(item)
                    if len(cheapest_distinct) >= 6:
                        break

                by_state[st][scale][tier] = {
                    "policy_count": len(plist),
                    "median_monthly_aud": med,
                    "min_monthly_aud": mn,
                    "max_monthly_aud": mx,
                    "annual_spread_aud": int(round((med - mn) * 12.0)),
                    "cheapest_policies": cheapest_distinct,
                }

    phis_out = {
        "snapshot_date": "2026-12-01",
        "total_xml_hospital_open_products": total_xml_products,
        "eligible_general_public_products": kept_open_non_corp,
        "open_insurers_count": sum(1 for f in funds_meta.values() if f["is_open"]),
        "restricted_insurers_excluded_count": sum(1 for f in funds_meta.values() if not f["is_open"]),
        "act_pricing_note": "Under Australian PHI risk-equalisation pools, NSW and ACT share identical hospital policy premiums.",
        "rebate_note": "All monthly/annual premiums are pre-rebate base rates; the Australian Government Private Health Insurance Rebate reduces net premiums further based on age and income tier.",
        "by_state": by_state,
    }
    return phis_out, funds_meta


# ---------------------------------------------------------------------------
# 2. APRA Annual Fund-by-Fund Private Health Insurance Payout Ratios (FY 2024–25)
# ---------------------------------------------------------------------------


def _match_fund_meta(apra_entity: str, funds_meta: Dict[str, Dict[str, Any]]) -> Tuple[Optional[str], bool, bool]:
    """Match APRA entity name to PrivateHealth.gov.au fund metadata (code, is_open, is_not_for_profit)."""
    en = apra_entity.lower()
    # Direct curated alias map for exact legal-name -> PHIS fund code
    aliases = {
        "medibank private": "MBP",
        "bupa hi": "BUP",
        "hospitals contribution fund": "HCF",
        "nib health": "NIB",
        "hbf health": "HBF",
        "australian unity": "AUF",
        "gmhba": "GMH",
        "defence health": "AHB",
        "cbhs health fund": "CBH",
        "cbhs corporate": "CBC",
        "teachers federation health": "NTF",
        "peoplecare": "LHM",
        "police health": "SPE",
        "aia health": "MYO",
        "latrobe health": "LHS",
        "health insurance fund of australia": "HIF",
        "westfund": "WFD",
        "health partners": "SPS",
        "st.lukes": "SLM",
        "st lukes": "SLM",
        "st luke's": "SLM",
        "phoenix health": "PWA",
        "queensland teachers": "QTU",
        "queensland country": "QCH",
        "mildura district hospital": "MDH",
        "navy health": "NHB",
        "doctors' health": "AMA",
        "reserve bank health": "RBH",
        "aca health": "ACA",
        "cessnock district": "CDH",
        "health care insurance": "HCI",
        "national health benefits": "OMF",
        "rt health": "RTE",
        "see-u": "CPS",
        "tuh": "QTU",
    }
    for sub, code in aliases.items():
        if sub in en and code in funds_meta:
            fm = funds_meta[code]
            return code, fm["is_open"], fm["is_not_for_profit"]

    # Fallback substring match
    for code, fm in funds_meta.items():
        fn = fm["name"].lower()
        if fn in en or en.split(" ")[0] in fn:
            return code, fm["is_open"], fm["is_not_for_profit"]
    # Known fallback: Mildura / Queensland Country / Mutuals
    is_nfp = not any(k in en for k in ("pty ltd", "medibank", "nib", "bupa", "aia", "australian unity", "onemedifund"))
    return None, True, is_nfp


def ingest_apra_phi_funds(funds_meta: Dict[str, Dict[str, Any]], force: bool = False) -> Dict[str, Any]:
    xlsx_path = get_cache_path("insurance_providers", "apra_phi_operations_annual.xlsx")
    fetch_cached_bytes(APRA_PHI_ANNUAL_URL, xlsx_path, force=force, timeout=120, retries=3, headers=UA_HDR)

    rows = read_xlsx_sheet(xlsx_path, "Database")
    # Latest reporting period (45838 = 2025-06-30 = FY 2024-25)
    latest_period = max(int(float(r[0])) for r in rows[1:] if r and r[0].replace(".", "", 1).isdigit())

    acc: Dict[str, Dict[str, float]] = {}
    for r in rows[1:]:
        if len(r) < 10 or not r[0].replace(".", "", 1).isdigit():
            continue
        if int(float(r[0])) != latest_period:
            continue
        entity, item, _cat, _subj, sof, ftype, btype, _st, raw_v = (
            r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9]
        )
        if sof != "Flow" or ftype != "Health benefits fund":
            continue
        v = safe_float(raw_v)
        if v is None:
            continue
        d = acc.setdefault(entity, {})
        if btype == "Health insurance business":
            if item == "Premium revenue":
                d["hib_rev"] = d.get("hib_rev", 0.0) + v
            elif item == "Premium revenue: of which is: hospital treatment":
                d["hosp_rev"] = d.get("hosp_rev", 0.0) + v
            elif item == "Premium revenue: of which is: general treatment":
                d["extras_rev"] = d.get("extras_rev", 0.0) + v
            elif item == "Insurance claims":
                d["hib_claims"] = d.get("hib_claims", 0.0) + v
            elif item == "Insurance claims: of which is: hospital treatment and net risk equalisation special account":
                d["hosp_claims"] = d.get("hosp_claims", 0.0) + v
            elif item == "Insurance claims: of which is: general treatment":
                d["extras_claims"] = d.get("extras_claims", 0.0) + v
            elif item == "Other business expenses (inclusive of claims handling expenses)":
                d["hib_expenses"] = d.get("hib_expenses", 0.0) + v
        elif btype == "" and item == "Profit (loss) from continuing operations after income tax":
            d["npat"] = d.get("npat", 0.0) + v

    tot_industry_rev = sum(d.get("hib_rev", 0.0) for d in acc.values())
    funds_out: List[Dict[str, Any]] = []
    for entity, d in acc.items():
        rev = d.get("hib_rev", 0.0)
        if rev <= 0:
            continue
        claims = d.get("hib_claims", 0.0)
        exps = d.get("hib_expenses", 0.0)
        h_rev, h_clm = d.get("hosp_rev", 0.0), d.get("hosp_claims", 0.0)
        e_rev, e_clm = d.get("extras_rev", 0.0), d.get("extras_claims", 0.0)
        npat = d.get("npat", 0.0)

        fcode, is_open, is_nfp = _match_fund_meta(entity, funds_meta)
        funds_out.append(
            {
                "insurer": entity,
                "insurer_code": fcode,
                "membership_access": "Open" if is_open else "Restricted",
                "fund_type": "Not-for-profit" if is_nfp else "For-profit",
                "is_not_for_profit": is_nfp,
                "hib_premium_revenue_aud_m": round(rev / 1_000_000.0, 1),
                "hib_claims_aud_m": round(claims / 1_000_000.0, 1),
                "market_share_revenue_pct": round((rev / tot_industry_rev) * 100.0, 2) if tot_industry_rev else None,
                "payout_ratio_pct": round((claims / rev) * 100.0, 1),
                "hospital_payout_ratio_pct": round((h_clm / h_rev) * 100.0, 1) if h_rev > 0 else None,
                "extras_payout_ratio_pct": round((e_clm / e_rev) * 100.0, 1) if e_rev > 0 else None,
                "management_expense_ratio_pct": round((exps / rev) * 100.0, 1),
                "net_profit_after_tax_aud_m": round(npat / 1_000_000.0, 1),
            }
        )

    funds_out.sort(key=lambda x: -(x["hib_premium_revenue_aud_m"] or 0.0))

    nfp_funds = [f for f in funds_out if f["is_not_for_profit"]]
    fp_funds = [f for f in funds_out if not f["is_not_for_profit"]]

    def wt_ratio(lst: List[Dict[str, Any]], num_k: str, den_k: str) -> Optional[float]:
        n = sum(x[num_k] for x in lst if x.get(num_k) is not None)
        d = sum(x[den_k] for x in lst if x.get(den_k) is not None)
        return round((n / d) * 100.0, 1) if d > 0 else None

    return {
        "reporting_period": "FY 2024-25 (year ended 30 Jun 2025)",
        "insurers_count": len(funds_out),
        "total_hib_premium_revenue_aud_m": round(tot_industry_rev / 1_000_000.0, 1),
        "summary_by_fund_type": {
            "not_for_profit": {
                "count": len(nfp_funds),
                "market_share_revenue_pct": round(sum(x["market_share_revenue_pct"] or 0 for x in nfp_funds), 1),
                "weighted_payout_ratio_pct": wt_ratio(nfp_funds, "hib_claims_aud_m", "hib_premium_revenue_aud_m"),
            },
            "for_profit": {
                "count": len(fp_funds),
                "market_share_revenue_pct": round(sum(x["market_share_revenue_pct"] or 0 for x in fp_funds), 1),
                "weighted_payout_ratio_pct": wt_ratio(fp_funds, "hib_claims_aud_m", "hib_premium_revenue_aud_m"),
            },
        },
        "insurers": funds_out,
    }


# ---------------------------------------------------------------------------
# 3. APRA Life Insurance Claims & Disputes — Insurer-by-Insurer (Jun 2026)
# ---------------------------------------------------------------------------


def _parse_sectioned_life_sheet(rows: List[List[str]]) -> Dict[str, Dict[str, List[str]]]:
    """Parse APRA Life Claims sheet sectioned by cover type (Death, TPD, Trauma, DII)."""
    sections: Dict[str, Dict[str, List[str]]] = {}
    cur_cover: Optional[str] = None
    for r in rows:
        if not r:
            continue
        c0 = r[0].strip()
        if c0 in ("Death", "TPD", "Trauma", "DII", "CCI", "Funeral", "Accident"):
            cur_cover = c0
            sections.setdefault(cur_cover, {})
            continue
        if cur_cover is None or not c0:
            continue
        if c0.startswith("Claims") or c0.startswith("Disputes") or c0.startswith("Policy") or c0.startswith("^") or c0.startswith("Note"):
            continue
        sections[cur_cover][c0] = r
    return sections


def ingest_apra_life_insurers(force: bool = False) -> Dict[str, Any]:
    shared = CACHE_DIR / "insurance" / "apra_life_claims_jun2026.xlsx"
    own = get_cache_path("insurance_providers", "apra_life_claims_jun2026.xlsx")
    if not force and shared.exists() and shared.stat().st_size > 100_000:
        xlsx_path = shared
    else:
        fetch_cached_bytes(APRA_LIFE_CLAIMS_URL, own, force=force, timeout=120, retries=3, headers=UA_HDR)
        xlsx_path = own

    # Full entity name map from 'Life insurers' sheet
    name_map: Dict[str, str] = {}
    for r in read_xlsx_sheet(xlsx_path, "Life insurers"):
        if len(r) >= 2 and r[0] and r[1] and r[1] != "Short name":
            name_map[r[1].strip()] = r[0].strip()

    channels = [
        ("group_super", "Group Super", "Claims_GrpSup", "Claims Duration_GrpSup", "Disputes_GrpSup", "Policy_GrpSup"),
        ("individual_advised", "Individual Advised", "Claims_Ind Advised", "Claims Duration_Ind Advised", "Disputes_Ind Advised", "Policy_Ind Advised"),
        ("individual_non_advised", "Individual Non-Advised", "Claims_Ind Non-Advised", "Claims Duration_Ind Non-Advised", "Disputes_Ind Non-Advised", "Policy_Ind Non-Advised"),
    ]

    by_channel: Dict[str, Dict[str, Any]] = {}
    for ch_key, ch_label, sh_clm, sh_dur, sh_dsp, sh_pol in channels:
        clm_sec = _parse_sectioned_life_sheet(read_xlsx_sheet(xlsx_path, sh_clm))
        dur_sec = _parse_sectioned_life_sheet(read_xlsx_sheet(xlsx_path, sh_dur))
        dsp_sec = _parse_sectioned_life_sheet(read_xlsx_sheet(xlsx_path, sh_dsp))
        pol_sec = _parse_sectioned_life_sheet(read_xlsx_sheet(xlsx_path, sh_pol))

        covers_out: Dict[str, Dict[str, Any]] = {}
        for cover in ("Death", "TPD", "DII"):
            c_rows = clm_sec.get(cover, {})
            d_rows = dur_sec.get(cover, {})
            sp_rows = dsp_sec.get(cover, {})
            p_rows = pol_sec.get(cover, {})

            insurers_list: List[Dict[str, Any]] = []
            industry_total: Optional[Dict[str, Any]] = None

            for short_name, cr in c_rows.items():
                finalised = safe_float(cr[3] if len(cr) > 3 else None)
                admitted_pct_raw = safe_float(cr[7] if len(cr) > 7 else None)
                if finalised is None or finalised <= 0 or admitted_pct_raw is None:
                    continue

                dr = d_rows.get(short_name, [])
                dur_months = safe_float(dr[7] if len(dr) > 7 else None)
                dur_days = int(round(dur_months * 30.4)) if dur_months is not None else None

                spr = sp_rows.get(short_name, [])
                disputes_lodged = safe_float(spr[1] if len(spr) > 1 else None)

                pr = p_rows.get(short_name, [])
                lives_k = safe_float(pr[1] if len(pr) > 1 else None)
                dispute_rate_per_100k = (
                    round((disputes_lodged / lives_k) * 100.0, 1)
                    if (disputes_lodged is not None and lives_k and lives_k > 0)
                    else None
                )

                rec = {
                    "insurer": short_name,
                    "legal_name": name_map.get(short_name, short_name),
                    "finalised_claims": int(round(finalised)),
                    "admitted_pct": round(admitted_pct_raw * 100.0, 1),
                    "avg_decision_months": round(dur_months, 2) if dur_months is not None else None,
                    "avg_decision_days": dur_days,
                    "disputes_lodged": int(round(disputes_lodged)) if disputes_lodged is not None else None,
                    "lives_insured_k": round(lives_k, 1) if lives_k is not None else None,
                    "dispute_rate_per_100k": dispute_rate_per_100k,
                }
                if short_name == "Total":
                    industry_total = rec
                else:
                    insurers_list.append(rec)

            insurers_list.sort(key=lambda x: -(x["finalised_claims"] or 0))
            covers_out[cover] = {
                "industry_total": industry_total,
                "insurers": insurers_list,
            }

        by_channel[ch_key] = {
            "channel": ch_label,
            "by_cover": covers_out,
        }

    return {
        "reporting_period": "12 months ended 30 Jun 2026",
        "by_channel": by_channel,
    }


# ---------------------------------------------------------------------------
# Assemble final output
# ---------------------------------------------------------------------------


def run(force: bool = False) -> Dict[str, Any]:
    phis_data, funds_meta = ingest_phis_hospital(force=force)
    apra_phi_funds = ingest_apra_phi_funds(funds_meta, force=force)
    apra_life = ingest_apra_life_insurers(force=force)

    # Headline examples for quick consumption
    nsw_s_gold = phis_data["by_state"]["NSW"]["Single"]["Gold"]
    qld_f_silver = phis_data["by_state"]["QLD"]["Family"]["Silver"]
    vic_f_bronze = phis_data["by_state"]["VIC"]["Family"]["Bronze"]

    nfp_sum = apra_phi_funds["summary_by_fund_type"]["not_for_profit"]
    fp_sum = apra_phi_funds["summary_by_fund_type"]["for_profit"]

    gs_tpd = apra_life["by_channel"]["group_super"]["by_cover"]["TPD"]["industry_total"]
    na_tpd = apra_life["by_channel"]["individual_non_advised"]["by_cover"]["TPD"]["industry_total"]
    gs_death = apra_life["by_channel"]["group_super"]["by_cover"]["Death"]["industry_total"]
    na_death = apra_life["by_channel"]["individual_non_advised"]["by_cover"]["Death"]["industry_total"]

    payload: Dict[str, Any] = {
        "generated_at": utc_now_iso(),
        "sources": [
            {
                "id": "privatehealth_gov_au_dec2026",
                "name": "PrivateHealth.gov.au — Open PHIS Product Data (01 Dec 2026, Commonwealth Ombudsman)",
                "url": "https://www.privatehealth.gov.au/",
                "download_url": PHIS_ZIP_URL,
                "license": "CC BY 3.0 AU — Office of the Commonwealth Ombudsman",
            },
            {
                "id": "apra_phi_annual_fy2425",
                "name": "APRA Annual Private Health Insurance Performance Statistics Database (FY 2024–25)",
                "url": "https://www.apra.gov.au/operations-of-private-health-insurers-annual-report",
                "download_url": APRA_PHI_ANNUAL_URL,
                "license": "CC BY 3.0 AU — Australian Prudential Regulation Authority (APRA)",
            },
            {
                "id": "apra_life_claims_jun2026",
                "name": "APRA Life Insurance Claims and Disputes Statistics (Year Ended Jun 2026)",
                "url": "https://www.apra.gov.au/life-insurance-claims-and-disputes-statistics",
                "download_url": APRA_LIFE_CLAIMS_URL,
                "license": "CC BY 3.0 AU — Australian Prudential Regulation Authority (APRA)",
            },
        ],
        "methodology_note": (
            f"- **Open hospital policy pricing (`PrivateHealth.gov.au`, 1 Dec 2026):** Parsed all {phis_data['total_xml_hospital_open_products']:,} open hospital policies from `Hospital Open 01-Dec-2026.xml`, keeping {phis_data['eligible_general_public_products']:,} non-corporate policies from Australia's {phis_data['open_insurers_count']} open-membership funds (excluding restricted-membership funds and corporate-only plans). Policies are grouped across all 8 states/territories (NSW and ACT share one statutory PHI pricing pool), 4 family scales (`Single`, `Couple`, `Family`, `SingleParent`), and 4 clinical tiers (`Basic`/`BasicPlus`, `Bronze`/`BronzePlus`, `Silver`/`SilverPlus`, `Gold`). All premiums are pre-rebate base rates; the Australian Government PHI Rebate lowers net premiums based on income and age.\n"
            f"- **Health fund payout ratios (`APRA FY 2024–25`):** Extracted Health Insurance Business (`HIB`) premium revenue, insurance claims incurred, and management/other business expenses for all {apra_phi_funds['insurers_count']} registered insurers from APRA's AASB 17 annual database (`FY 2024–25`). Fund type (`Not-for-profit` vs. `For-profit`) and `Open` vs. `Restricted` access come directly from `Funds 01-Dec-2026.xml`.\n"
            "- **Life insurer claims & disputes (`APRA Jun 2026`):** Extracted insurer-by-insurer finalised claim admittance rates (`%`), estimated average decision times (`months` and `days` = `months × 30.4`), and disputes per `100,000` lives insured across `Group Super`, `Individual Advised`, and `Individual Non-Advised` for `Death`, `TPD`, and `DII` (Income Protection). Small-volume cells suppressed by APRA (`*`) are omitted."
        ),
        "headline_summary": {
            "phis_eligible_open_hospital_policies": phis_data["eligible_general_public_products"],
            "nsw_single_gold_median_vs_min_monthly_aud": [
                nsw_s_gold["median_monthly_aud"],
                nsw_s_gold["min_monthly_aud"],
            ],
            "nsw_single_gold_annual_spread_aud": nsw_s_gold["annual_spread_aud"],
            "qld_family_silver_annual_spread_aud": qld_f_silver["annual_spread_aud"],
            "vic_family_bronze_annual_spread_aud": vic_f_bronze["annual_spread_aud"],
            "phi_nfp_weighted_payout_pct": nfp_sum["weighted_payout_ratio_pct"],
            "phi_for_profit_weighted_payout_pct": fp_sum["weighted_payout_ratio_pct"],
            "life_group_super_death_admitted_pct": gs_death["admitted_pct"] if gs_death else None,
            "life_non_advised_death_admitted_pct": na_death["admitted_pct"] if na_death else None,
            "life_group_super_tpd_admitted_pct": gs_tpd["admitted_pct"] if gs_tpd else None,
            "life_non_advised_tpd_admitted_pct": na_tpd["admitted_pct"] if na_tpd else None,
        },
        "private_health_pricing": phis_data,
        "private_health_funds_apra": apra_phi_funds,
        "life_insurers_apra": apra_life,
    }

    out_path = PROCESSED_DIR / "insurance_providers.json"
    atomic_write_json(out_path, payload, indent=None)
    os.chmod(out_path, 0o644)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build data/processed/insurance_providers.json from PrivateHealth.gov.au & APRA."
    )
    parser.add_argument("--force", action="store_true", help="Re-download cached upstream files.")
    args = parser.parse_args()

    res = run(force=args.force)
    out_path = PROCESSED_DIR / "insurance_providers.json"
    hs = res["headline_summary"]
    print(
        f"[Insurance Providers] Wrote {out_path.name} ({out_path.stat().st_size:,} bytes, 0644)"
    )
    print(
        f"  PHIS Open Hospital: {hs['phis_eligible_open_hospital_policies']:,} policies | "
        f"NSW Single Gold med=${hs['nsw_single_gold_median_vs_min_monthly_aud'][0]}/mo vs "
        f"min=${hs['nsw_single_gold_median_vs_min_monthly_aud'][1]}/mo (save ${hs['nsw_single_gold_annual_spread_aud']:,}/yr) | "
        f"QLD Family Silver spread=${hs['qld_family_silver_annual_spread_aud']:,}/yr | "
        f"VIC Family Bronze spread=${hs['vic_family_bronze_annual_spread_aud']:,}/yr"
    )
    print(
        f"  APRA PHI Funds (FY24-25, {res['private_health_funds_apra']['insurers_count']} funds): "
        f"Not-for-profit payout={hs['phi_nfp_weighted_payout_pct']}% vs "
        f"For-profit payout={hs['phi_for_profit_weighted_payout_pct']}%"
    )
    print(
        f"  APRA Life Admitted % (Jun 2026): "
        f"Death GrpSup={hs['life_group_super_death_admitted_pct']}% vs Non-Advised={hs['life_non_advised_death_admitted_pct']}% | "
        f"TPD GrpSup={hs['life_group_super_tpd_admitted_pct']}% vs Non-Advised={hs['life_non_advised_tpd_admitted_pct']}%"
    )


if __name__ == "__main__":
    main()
