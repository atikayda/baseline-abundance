#!/usr/bin/env python3
"""Ingest Wave 3 Equity, Social Floor & Corporate Carbon datasets for openabundance.au.

Combines three verified keyless HTTP 200 Australian Government datasets:
  1. DSS Payment Demographics by Commonwealth Electoral Division (`2026-09` quarter,
     CC BY 2.5 AU) — native 150-division income support & rent assistance CSV.
  2. WGEA 2024–25 Employer Gender Pay Gaps (`wgea.gov.au`, CC BY 3.0 AU) — exact
     11-digit ABN join against AusTender federal contractors.
  3. CER 2024–25 NGER Corporate Greenhouse & Energy Emissions (`cer.gov.au`,
     CC BY 4.0) — top 30 corporate emitters + strictly factual ABN / normalized-name
     overlaps with AusTender, ATO Corporate Tax Transparency, and AEC disclosures.

Outputs:
  - Cache:  data/cache/wave3_equity/*
  - Output: data/processed/equity_survival.json
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import statistics
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    CACHE_DIR,
    PROCESSED_DIR,
    atomic_write_json,
    fetch_cached_bytes,
    get_cache_path,
    norm_name,
    utc_now_iso,
)
from ingest_aec_donations import canonical_entity_key  # noqa: E402

WAVE3_CACHE_DIR = get_cache_path("wave3_equity")
OUTPUT_PATH = PROCESSED_DIR / "equity_survival.json"
DIVISIONS_PATH = PROCESSED_DIR / "divisions_dataset.json"
MONEY_AND_DA_PATH = PROCESSED_DIR / "money_and_da.json"
HEALTH_ENV_PATH = PROCESSED_DIR / "health_env_integrity.json"
AUSTENDER_PAGES_DIR = CACHE_DIR / "money" / "austender"
AEC_PARSED_PATH = CACHE_DIR / "money" / "aec_parsed.json"

DSS_CSV_URL = (
    "https://data.gov.au/data/dataset/1c3745c2-ccd7-4a9f-be73-c08328c9cbe6/"
    "resource/a0a40699-d0d6-45da-8528-09037b49d297/download/"
    "dss-benefit-and-payment-recipient-demographics-2024-ced-september-2026.csv"
)
DSS_PORTAL_URL = "https://data.gov.au/data/dataset/dss-payments-by-commonwealth-electoral-division"

WGEA_XLSX_URL = "https://www.wgea.gov.au/sites/default/files/documents/Employer-Gender-Pay-Gaps-Spreadsheet.xlsx"
WGEA_REPORT_URL = "https://www.wgea.gov.au/publications/employer-gender-pay-gaps-report"
WGEA_EXPLORER_URL = "https://www.wgea.gov.au/data-explorer"

CER_NGER_CSV_URL = "https://cer.gov.au/document/greenhouse-and-energy-information-registered-corporation-2024-25-0"
CER_NGER_PORTAL_URL = (
    "https://cer.gov.au/markets/reports-and-data/nger-reporting-data-and-registers/"
    "corporate-emissions-and-energy-data-2024-25"
)

XLSX_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
COL_REF_RE = re.compile(r"^([A-Z]+)")


def _clean_abn(raw: Any) -> str:
    digits = re.sub(r"\D+", "", str(raw or ""))
    return digits if len(digits) == 11 else ""


def _parse_num(raw: Any) -> Optional[float]:
    if raw is None:
        return None
    s = str(raw).strip().replace(",", "").replace("$", "").replace("%", "")
    if not s or s in ("-", "<5", "n/a", "N/A", "na", "NA", "np", "NP", "suppressed", "Suppressed"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _parse_int_zero(raw: Any) -> int:
    v = _parse_num(raw)
    return int(round(v)) if v is not None else 0


def _col_to_idx(col_letters: str) -> int:
    idx = 0
    for ch in col_letters:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def _read_xlsx_sheet_rows(xlsx_path: Path, sheet_name_substr: str) -> List[List[str]]:
    """Minimal pure-stdlib XLSX sheet reader returning list of dense string rows."""
    with zipfile.ZipFile(xlsx_path) as zf:
        wb = ET.fromstring(zf.read("xl/workbook.xml"))
        rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rmap = {r.attrib["Id"]: r.attrib["Target"] for r in rels}

        shared_strings: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            sst = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sst.findall("m:si", XLSX_NS):
                shared_strings.append(
                    "".join(
                        t.text or ""
                        for t in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")
                    )
                )

        target_xml = None
        for sh in wb.findall(".//m:sheet", XLSX_NS):
            if sheet_name_substr.lower() in sh.attrib.get("name", "").lower():
                rid = sh.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
                target_xml = "xl/" + rmap[rid].lstrip("/")
                break
        if not target_xml:
            raise RuntimeError(f"Sheet matching {sheet_name_substr!r} not found in {xlsx_path}")

        root = ET.fromstring(zf.read(target_xml))
        rows_out: List[List[str]] = []
        for row_el in root.findall(".//m:sheetData/m:row", XLSX_NS):
            cells: Dict[int, str] = {}
            max_idx = -1
            for c in row_el.findall("m:c", XLSX_NS):
                ref = c.attrib.get("r", "")
                m = COL_REF_RE.match(ref)
                cidx = _col_to_idx(m.group(1)) if m else (max_idx + 1)
                max_idx = max(max_idx, cidx)
                ctype = c.attrib.get("t")
                v_el = c.find("m:v", XLSX_NS)
                if v_el is not None and v_el.text is not None:
                    if ctype == "s":
                        cells[cidx] = shared_strings[int(v_el.text)]
                    else:
                        cells[cidx] = v_el.text
                else:
                    is_el = c.find("m:is", XLSX_NS)
                    if is_el is not None:
                        cells[cidx] = "".join(
                            t.text or ""
                            for t in is_el.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")
                        )
                    else:
                        cells[cidx] = ""
            if max_idx >= 0:
                rows_out.append([cells.get(i, "") for i in range(max_idx + 1)])
        return rows_out


# ---------------------------------------------------------------------------
# Cross-dataset indexes (AusTender ABNs, ATO Tax Transparency, AEC Donors)
# ---------------------------------------------------------------------------


def _load_austender_supplier_index() -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """Aggregate all cached AusTender contracts by 11-digit ABN and by canonical name."""
    by_abn: Dict[str, Dict[str, Any]] = {}
    by_name: Dict[str, Dict[str, Any]] = {}
    seen_cns = set()

    def _add_contract(cn_id: str, supplier: str, abn: str, agency: str, value_aud: float) -> None:
        if cn_id in seen_cns:
            return
        seen_cns.add(cn_id)
        if abn:
            rec = by_abn.get(abn)
            if rec is None:
                rec = {
                    "abn": abn,
                    "supplier_name": supplier,
                    "contract_count": 0,
                    "total_value_aud": 0.0,
                    "agencies": set(),
                }
                by_abn[abn] = rec
            rec["contract_count"] += 1
            rec["total_value_aud"] += value_aud
            if agency:
                rec["agencies"].add(agency)
        ckey = canonical_entity_key(supplier)
        if len(ckey) >= 5:
            nrec = by_name.get(ckey)
            if nrec is None:
                nrec = {
                    "supplier_name": supplier,
                    "abn": abn,
                    "contract_count": 0,
                    "total_value_aud": 0.0,
                    "agencies": set(),
                }
                by_name[ckey] = nrec
            nrec["contract_count"] += 1
            nrec["total_value_aud"] += value_aud
            if not nrec["abn"] and abn:
                nrec["abn"] = abn
            if agency:
                nrec["agencies"].add(agency)

    # Read full 2,510-contract AusTender cache pages if present
    if AUSTENDER_PAGES_DIR.exists():
        for p in sorted(AUSTENDER_PAGES_DIR.glob("window_*.json")):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            for rel in data.get("releases") or []:
                parties = rel.get("parties") or []
                party_by_id = {str(pt.get("id") or ""): pt for pt in parties if isinstance(pt, dict)}
                agency = ""
                default_sup = None
                for pt in parties:
                    if not isinstance(pt, dict):
                        continue
                    roles = [str(r).lower() for r in (pt.get("roles") or [])]
                    if not agency and ("procuringentity" in roles or "buyer" in roles):
                        agency = str(pt.get("name") or "").strip()
                    if default_sup is None and "supplier" in roles:
                        default_sup = pt
                awards_by_id = {
                    str(aw.get("id") or ""): aw
                    for aw in (rel.get("awards") or [])
                    if isinstance(aw, dict) and aw.get("id")
                }
                for c in rel.get("contracts") or []:
                    if not isinstance(c, dict):
                        continue
                    cn_id = str(c.get("id") or rel.get("ocid") or "").strip()
                    if not cn_id:
                        continue
                    sup_name = ""
                    sup_abn = ""
                    aw = awards_by_id.get(str(c.get("awardID") or ""))
                    if aw and aw.get("suppliers"):
                        s0 = aw["suppliers"][0]
                        if isinstance(s0, dict):
                            sup_name = str(s0.get("name") or "").strip()
                            sp = party_by_id.get(str(s0.get("id") or ""))
                            if sp:
                                for ident in sp.get("additionalIdentifiers") or []:
                                    if "ABN" in str(ident.get("scheme") or "").upper():
                                        sup_abn = _clean_abn(ident.get("id"))
                    if not sup_name and default_sup:
                        sup_name = str(default_sup.get("name") or "").strip()
                        for ident in default_sup.get("additionalIdentifiers") or []:
                            if "ABN" in str(ident.get("scheme") or "").upper():
                                sup_abn = _clean_abn(ident.get("id"))
                    val = _parse_num((c.get("value") or {}).get("amount")) or 0.0
                    _add_contract(cn_id, sup_name, sup_abn, agency, val)

    # Also merge top_contracts & donor_supplier_overlaps from money_and_da.json as fallback
    if MONEY_AND_DA_PATH.exists():
        md = json.loads(MONEY_AND_DA_PATH.read_text(encoding="utf-8"))
        for c in (md.get("austender") or {}).get("top_contracts") or []:
            _add_contract(
                str(c.get("cn_id") or ""),
                str(c.get("supplier_name") or ""),
                _clean_abn(c.get("supplier_abn")),
                str(c.get("agency") or ""),
                _parse_num(c.get("value_aud")) or 0.0,
            )

    for rec in by_abn.values():
        rec["total_value_aud"] = round(rec["total_value_aud"], 2)
        rec["agencies"] = sorted(rec["agencies"])[:6]
    for rec in by_name.values():
        rec["total_value_aud"] = round(rec["total_value_aud"], 2)
        rec["agencies"] = sorted(rec["agencies"])[:6]
    return by_abn, by_name


def _load_ato_and_aec_indexes() -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """Load ATO Corporate Tax Transparency (by ABN & name) and AEC donor index (by name)."""
    ato_by_abn: Dict[str, Dict[str, Any]] = {}
    ato_by_name: Dict[str, Dict[str, Any]] = {}

    if HEALTH_ENV_PATH.exists():
        hei = json.loads(HEALTH_ENV_PATH.read_text(encoding="utf-8"))
        ato = hei.get("ato_tax_transparency") or {}
        for row in (ato.get("austender_abn_matches") or []) + (ato.get("top_zero_tax_by_income") or []):
            abn = _clean_abn(row.get("abn"))
            name = str(row.get("ato_entity_name") or row.get("entity_name") or "").strip()
            entry = {
                "entity_name": name,
                "abn": abn,
                "income_year": row.get("income_year") or ato.get("income_year") or "2024-25",
                "total_income_aud": row.get("total_income_aud"),
                "taxable_income_aud": row.get("taxable_income_aud"),
                "tax_payable_aud": row.get("tax_payable_aud"),
                "source_url": "https://data.gov.au/data/dataset/corporate-transparency",
            }
            if abn:
                ato_by_abn[abn] = entry
            ckey = canonical_entity_key(name)
            if len(ckey) >= 5:
                ato_by_name[ckey] = entry

    # Also read full ATO 2024-25 cached workbook if scout cached it so NGER↔ATO overlap covers all 4,267 entities!
    ato_xlsx_candidates = list((CACHE_DIR / "health_env").glob("*corporate*tax*.xlsx")) if (CACHE_DIR / "health_env").exists() else []
    if ato_xlsx_candidates:
        try:
            rows = _read_xlsx_sheet_rows(ato_xlsx_candidates[0], "Income tax")
            hdr_idx = next((i for i, r in enumerate(rows[:15]) if any("abn" in str(c).lower() for c in r)), None)
            if hdr_idx is not None:
                hdr = [str(c).strip().lower() for c in rows[hdr_idx]]
                i_name = next((i for i, h in enumerate(hdr) if "name" in h), 0)
                i_abn = next((i for i, h in enumerate(hdr) if "abn" in h), 1)
                i_tot = next((i for i, h in enumerate(hdr) if "total income" in h), 2)
                i_taxable = next((i for i, h in enumerate(hdr) if "taxable income" in h), 3)
                i_payable = next((i for i, h in enumerate(hdr) if "tax payable" in h), 4)
                for r in rows[hdr_idx + 1 :]:
                    if len(r) <= max(i_name, i_abn):
                        continue
                    abn = _clean_abn(r[i_abn])
                    name = " ".join(str(r[i_name]).split())
                    if not name:
                        continue
                    entry = {
                        "entity_name": name,
                        "abn": abn,
                        "income_year": "2024-25",
                        "total_income_aud": _parse_num(r[i_tot]) if i_tot < len(r) else None,
                        "taxable_income_aud": _parse_num(r[i_taxable]) if i_taxable < len(r) else None,
                        "tax_payable_aud": _parse_num(r[i_payable]) if i_payable < len(r) else None,
                        "source_url": "https://data.gov.au/data/dataset/corporate-transparency",
                    }
                    if abn and abn not in ato_by_abn:
                        ato_by_abn[abn] = entry
                    ckey = canonical_entity_key(name)
                    if len(ckey) >= 5 and ckey not in ato_by_name:
                        ato_by_name[ckey] = entry
        except Exception as exc:
            print(f"[Wave3] Note: optional full ATO cache parse skipped: {exc}", file=sys.stderr)

    aec_by_name: Dict[str, Dict[str, Any]] = {}
    if AEC_PARSED_PATH.exists():
        try:
            aec_data = json.loads(AEC_PARSED_PATH.read_text(encoding="utf-8"))
            aec_by_name = aec_data.get("donor_entity_index") or {}
        except Exception:
            pass

    return ato_by_abn, ato_by_name, aec_by_name


# ---------------------------------------------------------------------------
# 1. DSS Payment Demographics by CED (2026-09)
# ---------------------------------------------------------------------------


def ingest_dss_by_ced(force: bool = False) -> Dict[str, Any]:
    """Ingest DSS September 2026 quarterly payment recipients natively keyed by all 150 CEDs."""
    cache_path = WAVE3_CACHE_DIR / "dss_ced_2026_09.csv"
    raw = fetch_cached_bytes(DSS_CSV_URL, cache_path, force=force, max_age_seconds=86400 * 7, timeout=30)

    divs_meta = json.loads(DIVISIONS_PATH.read_text(encoding="utf-8")).get("divisions", {})
    valid_div_keys = set(divs_meta.keys())

    reader = csv.DictReader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", errors="replace"))
    all_rows = list(reader)
    quarters = sorted({(r.get("DATE") or "").strip() for r in all_rows if r.get("DATE")})
    target_quarter = "2026-09" if "2026-09" in quarters else (quarters[-1] if quarters else "")

    by_division_key: Dict[str, Dict[str, Any]] = {}
    metric_keys = (
        "jobseeker",
        "rent_assistance",
        "disability_support_pension",
        "age_pension",
        "parenting_payment_single",
        "carer_payment",
        "youth_allowance",
        "total_key_payments",
    )

    for r in all_rows:
        if (r.get("DATE") or "").strip() != target_quarter:
            continue
        ced_name = " ".join((r.get("CED_2024") or "").strip().split())
        ced_code = str(r.get("CED_CODE_2024") or "").strip()
        state = " ".join((r.get("Commonwealth electoral division state") or "").strip().split())
        dkey = norm_name(ced_name)
        if not dkey or dkey not in valid_div_keys:
            continue

        jobseeker = _parse_int_zero(r.get("JobSeeker Payment"))
        rent_assistance = _parse_int_zero(r.get("Commonwealth Rent Assistance"))
        dsp = _parse_int_zero(r.get("Disability Support Pension"))
        age_pension = _parse_int_zero(r.get("Age Pension"))
        pps = _parse_int_zero(r.get("Parenting Payment Single"))
        carer_payment = _parse_int_zero(r.get("Carer Payment"))
        youth_other = _parse_int_zero(r.get("Youth Allowance (other)"))
        youth_student = _parse_int_zero(r.get("Youth Allowance (student and apprentice)"))
        youth_allowance = youth_other + youth_student

        total_key = jobseeker + rent_assistance + dsp + age_pension + pps + carer_payment + youth_allowance

        by_division_key[dkey] = {
            "division": divs_meta[dkey]["division"],
            "ced_code": ced_code or divs_meta[dkey].get("ced_code", ""),
            "state": state or divs_meta[dkey].get("state", ""),
            "quarter": target_quarter,
            "jobseeker": jobseeker,
            "rent_assistance": rent_assistance,
            "disability_support_pension": dsp,
            "age_pension": age_pension,
            "parenting_payment_single": pps,
            "carer_payment": carer_payment,
            "youth_allowance": youth_allowance,
            "youth_allowance_other": youth_other,
            "youth_allowance_student": youth_student,
            "total_key_payments": total_key,
            "health_care_card": _parse_int_zero(r.get("Health Care Card")),
            "low_income_card": _parse_int_zero(r.get("Low Income Card")),
            "pension_concession_card": _parse_int_zero(r.get("Pension Concession Card")),
            "family_tax_benefit_a": _parse_int_zero(r.get("Family Tax Benefit A")),
        }

    national_totals: Dict[str, Any] = {
        "divisions_covered": len(by_division_key),
        "total_divisions": len(valid_div_keys),
    }
    medians: Dict[str, Any] = {}
    for mk in metric_keys:
        vals = [v[mk] for v in by_division_key.values()]
        national_totals[mk] = sum(vals)
        medians[mk] = int(round(statistics.median(vals))) if vals else 0

    for extra_k in ("health_care_card", "low_income_card", "pension_concession_card"):
        national_totals[extra_k] = sum(v[extra_k] for v in by_division_key.values())

    return {
        "quarter": target_quarter,
        "available_quarters": quarters,
        "source": "Department of Social Services (DSS) — Payments by Commonwealth Electoral Division",
        "source_url": DSS_PORTAL_URL,
        "download_url": DSS_CSV_URL,
        "license": "CC BY 2.5 AU (Department of Social Services)",
        "methodology_note": (
            "- **Geography:** Native quarterly recipient counts keyed directly by ABS 2024/2025 Commonwealth Electoral Division (no spatial interpolation).\n"
            "- **Overlap caveat:** Individuals can receive both an income-support payment and Commonwealth Rent Assistance; `total_key_payments` sums the 7 tracked payment streams."
        ),
        "national_totals": national_totals,
        "medians": medians,
        "by_division_key": dict(sorted(by_division_key.items())),
    }


# ---------------------------------------------------------------------------
# 2. WGEA 2024–25 Employer Gender Pay Gaps (ABN join to AusTender)
# ---------------------------------------------------------------------------


def ingest_wgea_gender_pay_gap(
    austender_by_abn: Dict[str, Dict[str, Any]],
    force: bool = False,
) -> Dict[str, Any]:
    """Parse WGEA 2024–25 Employer Gender Pay Gaps XLSX and match on ABN to AusTender."""
    cache_path = WAVE3_CACHE_DIR / "wgea_gender_pay_gaps.xlsx"
    fetch_cached_bytes(
        WGEA_XLSX_URL,
        cache_path,
        force=force,
        max_age_seconds=86400 * 14,
        timeout=45,
        headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"},
    )

    rows = _read_xlsx_sheet_rows(cache_path, "2. Employers")
    hdr_idx = next(
        (i for i, r in enumerate(rows[:10]) if any("employer abn" in str(c).lower() for c in r)),
        3,
    )

    employers: List[Dict[str, Any]] = []
    by_abn: Dict[str, Dict[str, Any]] = {}

    for r in rows[hdr_idx + 1 :]:
        if len(r) < 10:
            continue
        name = " ".join(str(r[0]).split())
        abn = _clean_abn(r[1])
        if not name or not abn:
            continue

        sector = " ".join(str(r[2]).split())
        industry_div = " ".join(str(r[3]).split())
        industry_cls = " ".join(str(r[4]).split())
        size_range = " ".join(str(r[5]).split())

        def _pct(idx: int) -> Optional[float]:
            if idx >= len(r):
                return None
            v = _parse_num(r[idx])
            if v is None:
                return None
            # WGEA stores percentage decimals (e.g. 0.244 = 24.4%)
            return round(v * 100.0, 1)

        avg_total_rem = _pct(6)
        avg_base = _pct(7)
        med_total_rem = _pct(8)
        med_base = _pct(9)
        women_pct = _pct(14)

        rec = {
            "abn": abn,
            "employer_name": name,
            "sector": sector,
            "industry": industry_div,
            "industry_class": industry_cls,
            "employer_size": size_range,
            "average_total_rem_gpg_pct": avg_total_rem,
            "average_base_salary_gpg_pct": avg_base,
            "median_total_rem_gpg_pct": med_total_rem,
            "median_base_salary_gpg_pct": med_base,
            "workforce_women_pct": women_pct,
            "wgea_source_url": WGEA_EXPLORER_URL,
        }
        employers.append(rec)
        by_abn[abn] = rec

    med_vals = [e["median_total_rem_gpg_pct"] for e in employers if e["median_total_rem_gpg_pct"] is not None]
    avg_vals = [e["average_total_rem_gpg_pct"] for e in employers if e["average_total_rem_gpg_pct"] is not None]
    within_target = sum(1 for v in med_vals if -5.0 <= v <= 5.0)
    favoring_men = sum(1 for v in med_vals if v > 5.0)
    favoring_women = sum(1 for v in med_vals if v < -5.0)
    denom = len(med_vals) or 1

    # Exact verified 11-digit ABN match against AusTender federal contractors
    abn_matches: List[Dict[str, Any]] = []
    for abn, at_info in austender_by_abn.items():
        w = by_abn.get(abn)
        if not w:
            continue
        abn_matches.append(
            {
                "abn": abn,
                "employer_name": w["employer_name"],
                "austender_supplier_name": at_info["supplier_name"],
                "sector": w["sector"],
                "industry": w["industry"],
                "employer_size": w["employer_size"],
                "median_total_rem_gpg_pct": w["median_total_rem_gpg_pct"],
                "average_total_rem_gpg_pct": w["average_total_rem_gpg_pct"],
                "median_base_salary_gpg_pct": w["median_base_salary_gpg_pct"],
                "average_base_salary_gpg_pct": w["average_base_salary_gpg_pct"],
                "workforce_women_pct": w["workforce_women_pct"],
                "austender_contract_count": at_info["contract_count"],
                "austender_total_value_aud": at_info["total_value_aud"],
                "austender_agencies": at_info["agencies"],
                "wgea_source_url": WGEA_EXPLORER_URL,
            }
        )

    abn_matches.sort(key=lambda x: (x["austender_total_value_aud"], abs(x["median_total_rem_gpg_pct"] or 0.0)), reverse=True)

    return {
        "year": "2024-25",
        "source": "Workplace Gender Equality Agency (WGEA) — 2024–25 Employer Gender Pay Gaps",
        "source_url": WGEA_REPORT_URL,
        "download_url": WGEA_XLSX_URL,
        "data_explorer_url": WGEA_EXPLORER_URL,
        "license": "CC BY 3.0 AU (Workplace Gender Equality Agency)",
        "methodology_note": (
            "Official WGEA 2024–25 employer gender pay gaps (total remuneration and base salary). "
            "Positive values indicate men's median/average pay exceeds women's; WGEA defines the neutral "
            "target range as -5% to +5%. Federal contractor matches are strictly factual exact 11-digit "
            "ABN joins against recent AusTender OCDS notices."
        ),
        "summary": {
            "employers_reported": len(employers),
            "employers_with_median_gpg": len(med_vals),
            "private_sector_count": sum(1 for e in employers if e["sector"].lower() == "private"),
            "public_sector_count": sum(1 for e in employers if "public" in e["sector"].lower()),
            "median_of_employer_median_total_rem_gpg_pct": round(statistics.median(med_vals), 1) if med_vals else None,
            "median_of_employer_avg_total_rem_gpg_pct": round(statistics.median(avg_vals), 1) if avg_vals else None,
            "pct_within_target_band_plus_minus_5": round((within_target / denom) * 100.0, 1),
            "pct_favoring_men_over_5": round((favoring_men / denom) * 100.0, 1),
            "pct_favoring_women_under_minus_5": round((favoring_women / denom) * 100.0, 1),
            "austender_abn_matched_count": len(abn_matches),
        },
        "austender_abn_matches": abn_matches[:40],
    }


# ---------------------------------------------------------------------------
# 3. CER 2024–25 NGER Corporate Emissions
# ---------------------------------------------------------------------------


def ingest_cer_nger_emissions(
    austender_by_abn: Dict[str, Dict[str, Any]],
    austender_by_name: Dict[str, Dict[str, Any]],
    ato_by_abn: Dict[str, Dict[str, Any]],
    ato_by_name: Dict[str, Dict[str, Any]],
    aec_by_name: Dict[str, Dict[str, Any]],
    force: bool = False,
) -> Dict[str, Any]:
    """Parse CER 2024–25 NGER Corporate Emissions CSV and compute factual corporate overlaps."""
    cache_path = WAVE3_CACHE_DIR / "cer_nger_2024_25.csv"
    raw = fetch_cached_bytes(CER_NGER_CSV_URL, cache_path, force=force, max_age_seconds=86400 * 14, timeout=30)

    reader = csv.DictReader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", errors="replace"))
    corporations: List[Dict[str, Any]] = []

    for row in reader:
        name = " ".join((row.get("Organisation name") or "").strip().split())
        if not name or name.lower() == "total":
            continue
        abn = _clean_abn(row.get("Identifying details"))
        scope1 = _parse_num(row.get("Total scope 1 emissions (t CO2-e)")) or 0.0
        scope2 = _parse_num(row.get("Total scope 2 emissions (t CO2-e)")) or 0.0
        net_gj = _parse_num(row.get("Net energy consumed (GJ)")) or 0.0
        total_em = scope1 + scope2
        corporations.append(
            {
                "corporation_name": name,
                "abn": abn,
                "scope1_t_co2e": int(round(scope1)),
                "scope2_t_co2e": int(round(scope2)),
                "total_emissions_t_co2e": int(round(total_em)),
                "net_energy_gj": int(round(net_gj)),
                "source_url": CER_NGER_PORTAL_URL,
            }
        )

    corporations.sort(key=lambda x: x["total_emissions_t_co2e"], reverse=True)
    tot_s1 = sum(c["scope1_t_co2e"] for c in corporations)
    tot_s2 = sum(c["scope2_t_co2e"] for c in corporations)
    tot_all = tot_s1 + tot_s2
    tot_gj = sum(c["net_energy_gj"] for c in corporations)
    top10_sum = sum(c["total_emissions_t_co2e"] for c in corporations[:10])

    top_emitters: List[Dict[str, Any]] = []
    for idx, c in enumerate(corporations[:30], start=1):
        top_emitters.append(
            {
                "rank": idx,
                **c,
                "share_of_reported_pct": round((c["total_emissions_t_co2e"] / (tot_all or 1)) * 100.0, 2),
            }
        )

    # Strictly factual overlap with ATO Corporate Tax Transparency, AusTender, and AEC
    overlaps: List[Dict[str, Any]] = []
    for c in corporations:
        abn = c["abn"]
        ckey = canonical_entity_key(c["corporation_name"])

        ato_hit = (ato_by_abn.get(abn) if abn else None) or (ato_by_name.get(ckey) if len(ckey) >= 5 else None)
        at_hit = (austender_by_abn.get(abn) if abn else None) or (austender_by_name.get(ckey) if len(ckey) >= 5 else None)
        aec_hit = aec_by_name.get(ckey) if len(ckey) >= 5 else None

        if not (ato_hit or at_hit or aec_hit):
            continue

        matched_registers = []
        if ato_hit:
            matched_registers.append("ATO Tax Transparency")
        if at_hit:
            matched_registers.append("AusTender OCDS")
        if aec_hit:
            matched_registers.append("AEC Transparency Register")

        overlaps.append(
            {
                "corporation_name": c["corporation_name"],
                "abn": abn,
                "total_emissions_t_co2e": c["total_emissions_t_co2e"],
                "scope1_t_co2e": c["scope1_t_co2e"],
                "scope2_t_co2e": c["scope2_t_co2e"],
                "net_energy_gj": c["net_energy_gj"],
                "matched_registers": matched_registers,
                "ato_total_income_aud": ato_hit["total_income_aud"] if ato_hit else None,
                "ato_tax_payable_aud": ato_hit["tax_payable_aud"] if ato_hit else None,
                "ato_income_year": ato_hit["income_year"] if ato_hit else None,
                "austender_contract_count": at_hit["contract_count"] if at_hit else 0,
                "austender_total_value_aud": at_hit["total_value_aud"] if at_hit else 0.0,
                "aec_total_disclosed_aud": aec_hit["total_disclosed_aud"] if aec_hit else 0.0,
                "aec_parties": aec_hit["parties"] if aec_hit else [],
                "cer_source_url": CER_NGER_PORTAL_URL,
            }
        )

    overlaps.sort(key=lambda x: (len(x["matched_registers"]), x["total_emissions_t_co2e"]), reverse=True)

    return {
        "year": "2024-25",
        "source": "Clean Energy Regulator — 2024–25 NGER Corporate Emissions and Energy Data",
        "source_url": CER_NGER_PORTAL_URL,
        "download_url": CER_NGER_CSV_URL,
        "license": "CC BY 4.0 (Clean Energy Regulator)",
        "methodology_note": (
            "Reported corporate Scope 1 (direct) and Scope 2 (purchased electricity) greenhouse gas emissions "
            "(t CO2-e) and net energy consumed (GJ) under the National Greenhouse and Energy Reporting Act 2007. "
            "Corporate overlaps match strictly on verified 11-digit ABN or exact normalized legal name across "
            "ATO Corporate Tax Transparency, AusTender OCDS, and AEC returns — see primary citations."
        ),
        "summary": {
            "corporations_reported": len(corporations),
            "total_scope1_t_co2e": tot_s1,
            "total_scope2_t_co2e": tot_s2,
            "total_scope1_plus_2_t_co2e": tot_all,
            "total_net_energy_gj": tot_gj,
            "top_10_share_of_total_pct": round((top10_sum / (tot_all or 1)) * 100.0, 1),
            "corporate_overlap_count": len(overlaps),
            "ato_overlap_count": sum(1 for o in overlaps if "ATO Tax Transparency" in o["matched_registers"]),
            "austender_overlap_count": sum(1 for o in overlaps if "AusTender OCDS" in o["matched_registers"]),
            "aec_overlap_count": sum(1 for o in overlaps if "AEC Transparency Register" in o["matched_registers"]),
        },
        "top_emitters": top_emitters,
        "corporate_overlaps": overlaps[:40],
    }


def run(force: bool = False) -> Dict[str, Any]:
    """Run all three Wave 3 equity/survival/carbon pipelines and write `equity_survival.json`."""
    austender_by_abn, austender_by_name = _load_austender_supplier_index()
    ato_by_abn, ato_by_name, aec_by_name = _load_ato_and_aec_indexes()

    dss = ingest_dss_by_ced(force=force)
    wgea = ingest_wgea_gender_pay_gap(austender_by_abn, force=force)
    nger = ingest_cer_nger_emissions(
        austender_by_abn=austender_by_abn,
        austender_by_name=austender_by_name,
        ato_by_abn=ato_by_abn,
        ato_by_name=ato_by_name,
        aec_by_name=aec_by_name,
        force=force,
    )

    payload = {
        "generated_at": utc_now_iso(),
        "sources": [
            {
                "id": "dss_payments_ced",
                "name": "Department of Social Services — Payments by Commonwealth Electoral Division (2026-09)",
                "url": DSS_PORTAL_URL,
                "download_url": DSS_CSV_URL,
                "license": "CC BY 2.5 AU",
            },
            {
                "id": "wgea_gender_pay_gap_2025",
                "name": "Workplace Gender Equality Agency — 2024–25 Employer Gender Pay Gaps",
                "url": WGEA_REPORT_URL,
                "download_url": WGEA_XLSX_URL,
                "license": "CC BY 3.0 AU",
            },
            {
                "id": "cer_nger_2024_25",
                "name": "Clean Energy Regulator — 2024–25 NGER Corporate Emissions & Energy Data",
                "url": CER_NGER_PORTAL_URL,
                "download_url": CER_NGER_CSV_URL,
                "license": "CC BY 4.0",
            },
        ],
        "dss_by_division": dss,
        "wgea_gender_pay_gap": wgea,
        "nger_emissions": nger,
    }
    atomic_write_json(OUTPUT_PATH, payload, indent=2)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest Wave 3 DSS, WGEA Gender Pay Gap, and CER NGER datasets.")
    parser.add_argument("--force", action="store_true", help="Re-download upstream files even if cached.")
    args = parser.parse_args()

    res = run(force=args.force)
    dss_nt = res["dss_by_division"]["national_totals"]
    wgea_s = res["wgea_gender_pay_gap"]["summary"]
    nger_s = res["nger_emissions"]["summary"]

    print(
        f"[DSS {res['dss_by_division']['quarter']}] {dss_nt['divisions_covered']}/{dss_nt['total_divisions']} divs | "
        f"JobSeeker={dss_nt['jobseeker']:,}, RentAssist={dss_nt['rent_assistance']:,}, "
        f"DSP={dss_nt['disability_support_pension']:,}, AgePension={dss_nt['age_pension']:,}"
    )
    print(
        f"[WGEA {res['wgea_gender_pay_gap']['year']}] {wgea_s['employers_reported']:,} employers | "
        f"median employer median GPG={wgea_s['median_of_employer_median_total_rem_gpg_pct']}% | "
        f"within ±5%={wgea_s['pct_within_target_band_plus_minus_5']}% | "
        f"AusTender ABN matches={wgea_s['austender_abn_matched_count']}"
    )
    print(
        f"[NGER {res['nger_emissions']['year']}] {nger_s['corporations_reported']:,} corps | "
        f"Scope 1+2={nger_s['total_scope1_plus_2_t_co2e']:,} t CO2-e (top 10 = {nger_s['top_10_share_of_total_pct']}%) | "
        f"overlaps={nger_s['corporate_overlap_count']} (ATO={nger_s['ato_overlap_count']}, "
        f"AusTender={nger_s['austender_overlap_count']}, AEC={nger_s['aec_overlap_count']})"
    )


if __name__ == "__main__":
    main()
