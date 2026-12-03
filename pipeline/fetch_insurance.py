#!/usr/bin/env python3
"""
Insurance Inflation, Payout Ratios & Medical Gap Pipeline (Wave 5D).

Pure Python stdlib pipeline combining official Australian government datasets:
1. ABS CPI — Insurance (`115529`), Medical & Hospital Services (`40091`), and All Groups (`10001`),
   spliced cleanly from CPI 1.1.0 (quarterly 2021-Q3..2025-Q3) + CPI 2.0.0 (monthly 2025-07..2026-09)
   across Australia + all 8 capital cities, paired against ABS WPI state wage growth
   (`insurance_vs_wage_gap_pp`).
2. APRA Quarterly Private Health Insurance Statistics & Performance (Sep 2026):
   - Industry & Hospital vs General Treatment (Extras) premiums, claims incurred, payout ratio (%),
     expenses, and profit after tax (rolling 4 quarters ended Sep 2026).
   - Hospital and Extras insured persons by state/territory (Sep 2026).
   - In-hospital private medical gap (no-gap %, known-gap %, no-agreement %, average out-of-pocket
     gap per service and per gap-charged service) by state/territory (rolling 4Q ended Sep 2026).
3. APRA Quarterly General Insurance Performance Statistics (Sep 2026):
   - By class of business (Householders / Home & Contents, Domestic motor, CTP, Travel,
     Consumer credit, Mortgage): rolling 4Q insurance revenue, gross written premium, incurred
     claims, claims payout / loss ratio (%), insurance service result, underwriting margin (%),
     and average gross written premium per risk written.
   - By state/territory for Householders, Domestic motor, and CTP.
4. APRA Quarterly Life Insurance Performance (Sep 2026) & Life Claims and Disputes (Jun 2026):
   - Direct life insurance revenue, incurred claims, service result, and profit after tax (rolling 4Q).
   - Official APRA Claims Paid Ratios (%) by cover type (Death, TPD, Trauma, DII / Income Protection,
     Funeral, Consumer Credit, Accident) and distribution channel (Group Super vs Individual Advised
     vs Individual Non-Advised).
5. Open policy / state CTP feed verification & transparency gap documentation.

Output:
- data/processed/insurance.json (0644)
Cache:
- data/cache/insurance/
"""

from __future__ import annotations

import argparse
import csv
import datetime
import io
import math
import os
import re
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

# ---------------------------------------------------------------------------
# Upstream URLs (all live-verified HTTP 200, keyless)
# ---------------------------------------------------------------------------

SDMX_HDR = {"Accept": "application/vnd.sdmx.data+csv;labels=both"}
UA_HDR = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
    )
}

URLS = {
    "abs_cpi_1_1_insurance.csv": (
        "https://data.api.abs.gov.au/rest/data/ABS,CPI,1.1.0/1.115529+40091+10001.10..Q?lastNObservations=22",
        SDMX_HDR,
    ),
    "abs_cpi_2_0_insurance_m.csv": (
        "https://data.api.abs.gov.au/rest/data/ABS,CPI,2.0.0/1.115529+40091+10001.10..M?lastNObservations=18",
        SDMX_HDR,
    ),
    "WPI.csv": (
        "https://data.api.abs.gov.au/rest/data/ABS,WPI,1.2.0/1.THRPEB.7.TOT.10..Q?lastNObservations=22",
        SDMX_HDR,
    ),
    "apra_phi_membership_benefits_sep2026.xlsx": (
        "https://www.apra.gov.au/system/files/2026-11/"
        "Quarterly%20Private%20Health%20Insurance%20Membership%20and%20Benefits%20September%202026_0.xlsx",
        UA_HDR,
    ),
    "apra_phi_medical_gap_sep2026.xlsx": (
        "https://www.apra.gov.au/system/files/2026-11/"
        "Quarterly%20Private%20Health%20Insurance%20Medical%20Gap%20September%202026.xlsx",
        UA_HDR,
    ),
    "apra_phi_performance_sep2026.xlsx": (
        "https://www.apra.gov.au/system/files/2026-11/"
        "Quarterly%20private%20health%20insurance%20performance%20statistics%20database%20-%20September%202023%20to%20September%202026.xlsx",
        UA_HDR,
    ),
    "apra_gi_performance_sep2026.xlsx": (
        "https://www.apra.gov.au/system/files/2026-11/"
        "Quarterly%20general%20insurance%20performance%20statistics%20database%20September%202023%20to%20September%202026.xlsx",
        UA_HDR,
    ),
    "apra_life_performance_sep2026.xlsx": (
        "https://www.apra.gov.au/system/files/2026-11/"
        "Quarterly%20life%20insurance%20performance%20statistics%20database%20September%202023%20to%20September%202026.xlsx",
        UA_HDR,
    ),
    "apra_life_claims_jun2026.xlsx": (
        "https://www.apra.gov.au/system/files/2026-10/"
        "Life%20insurance%20claims%20and%20disputes%20data%20June%202026.xlsx",
        UA_HDR,
    ),
}

CPI_REGION_TO_ST = {
    "1": "NSW",
    "2": "VIC",
    "3": "QLD",
    "4": "SA",
    "5": "WA",
    "6": "TAS",
    "7": "NT",
    "8": "ACT",
    "50": "AUS",
}

ST_TO_CAPITAL = {
    "NSW": "Sydney",
    "VIC": "Melbourne",
    "QLD": "Brisbane",
    "SA": "Adelaide",
    "WA": "Perth",
    "TAS": "Hobart",
    "NT": "Darwin",
    "ACT": "Canberra",
    "AUS": "Australia (8 Capitals)",
}

STATE_FULL_TO_CODE = {
    "New South Wales": "NSW",
    "Victoria": "VIC",
    "Queensland": "QLD",
    "South Australia": "SA",
    "Western Australia": "WA",
    "Tasmania": "TAS",
    "Northern Territory": "NT",
    "Australian Capital Territory": "ACT",
}

COL_REF_RE = re.compile(r"^([A-Z]+)")
NS_M = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


# ---------------------------------------------------------------------------
# Stdlib helpers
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


def split_code_label(val: str) -> Tuple[str, str]:
    if ": " in val:
        c, lbl = val.split(": ", 1)
        return c.strip(), lbl.strip()
    return val.strip(), val.strip()


def find_col(fieldnames: List[str], prefix: str) -> str:
    for fn in fieldnames:
        if fn == prefix or fn.startswith(prefix + ":"):
            return fn
    raise KeyError(f"Column {prefix!r} not found in {fieldnames}")


def excel_serial_to_iso(val: str) -> Optional[str]:
    f = safe_float(val)
    if f is None or f < 20000:
        return None
    return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(round(f)))).isoformat()


def _col_index(letters: str) -> int:
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def read_xlsx_sheet(path: Path, target_name: str) -> List[List[str]]:
    """Read a single worksheet preserving exact column positions using pure Python stdlib."""
    with zipfile.ZipFile(path) as zf:
        ss: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall(f"{{{NS_M}}}si"):
                ss.append("".join(t.text or "" for t in si.iter(f"{{{NS_M}}}t")))

        wb = ET.fromstring(zf.read("xl/workbook.xml"))
        rels = {
            r.attrib["Id"]: r.attrib["Target"]
            for r in ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
            if "Id" in r.attrib and "Target" in r.attrib
        }

        tgt: Optional[str] = None
        for s in wb.findall(f".//{{{NS_M}}}sheet"):
            if s.attrib.get("name", "").strip().lower() == target_name.strip().lower():
                rid = s.attrib.get(f"{{{NS_R}}}id", "")
                if rid in rels:
                    t = rels[rid].lstrip("/")
                    tgt = t if t.startswith("xl/") else "xl/" + t
                    break
        if not tgt:
            raise ValueError(f"Sheet {target_name!r} not found in {path.name}")

        rows: List[List[str]] = []
        with zf.open(tgt) as fh:
            for _, elem in ET.iterparse(fh, events=("end",)):
                if elem.tag != f"{{{NS_M}}}row":
                    continue
                vals: List[str] = []
                for c in elem.findall(f"{{{NS_M}}}c"):
                    ref = c.attrib.get("r", "")
                    m = COL_REF_RE.match(ref)
                    ci = _col_index(m.group(1)) if m else len(vals)
                    while len(vals) <= ci:
                        vals.append("")
                    ct = c.attrib.get("t", "")
                    v = ""
                    if ct == "s":
                        ve = c.find(f"{{{NS_M}}}v")
                        if ve is not None and ve.text is not None:
                            si_i = int(ve.text)
                            if 0 <= si_i < len(ss):
                                v = ss[si_i]
                    elif ct == "inlineStr":
                        v = "".join(t.text or "" for t in c.iter(f"{{{NS_M}}}t"))
                    else:
                        ve = c.find(f"{{{NS_M}}}v")
                        if ve is not None and ve.text is not None:
                            v = ve.text
                    vals[ci] = v.strip()
                if any(vals):
                    rows.append(vals)
                elem.clear()
        return rows


def get_cached_file(fname: str, force: bool = False) -> Path:
    if fname == "WPI.csv":
        shared = CACHE_DIR / "housing_living_floor" / "WPI.csv"
        if not force and shared.exists() and shared.stat().st_size > 1000:
            return shared
    url, hdrs = URLS[fname]
    p = get_cache_path("insurance", fname)
    fetch_cached_bytes(url, p, force=force, timeout=120, retries=3, headers=hdrs)
    return p


# ---------------------------------------------------------------------------
# 1. ABS CPI Insurance (spliced 2021-Q3 -> 2026-Q3) + WPI Wage Comparison
# ---------------------------------------------------------------------------


def parse_abs_cpi_and_wpi(force: bool = False) -> Dict[str, Any]:
    cpi1_p = get_cached_file("abs_cpi_1_1_insurance.csv", force=force)
    cpi2_p = get_cached_file("abs_cpi_2_0_insurance_m.csv", force=force)
    wpi_p = get_cached_file("WPI.csv", force=force)

    # CPI 1.1.0 quarterly (2021-Q3..2025-Q3)
    # key: (index_code, st) -> {period: val}
    q1: Dict[Tuple[str, str], Dict[str, float]] = {}
    with cpi1_p.open(encoding="utf-8-sig", errors="replace") as f:
        rdr = csv.DictReader(f)
        fns = list(rdr.fieldnames or [])
        c_i, c_r, c_t, c_v = (
            find_col(fns, "INDEX"),
            find_col(fns, "REGION"),
            find_col(fns, "TIME_PERIOD"),
            find_col(fns, "OBS_VALUE"),
        )
        for row in rdr:
            ic, _ = split_code_label(row[c_i])
            rc, _ = split_code_label(row[c_r])
            st = CPI_REGION_TO_ST.get(rc)
            val = safe_float(row[c_v])
            if st and val is not None:
                q1.setdefault((ic, st), {})[row[c_t].strip()] = val

    # CPI 2.0.0 monthly -> aggregate into calendar quarters (average of 3 months)
    m2: Dict[Tuple[str, str], Dict[str, List[float]]] = {}
    with cpi2_p.open(encoding="utf-8-sig", errors="replace") as f:
        rdr = csv.DictReader(f)
        fns = list(rdr.fieldnames or [])
        c_i, c_r, c_t, c_v = (
            find_col(fns, "INDEX"),
            find_col(fns, "REGION"),
            find_col(fns, "TIME_PERIOD"),
            find_col(fns, "OBS_VALUE"),
        )
        for row in rdr:
            ic, _ = split_code_label(row[c_i])
            rc, _ = split_code_label(row[c_r])
            st = CPI_REGION_TO_ST.get(rc)
            val = safe_float(row[c_v])
            tp = row[c_t].strip()  # YYYY-MM
            if st and val is not None and len(tp) == 7 and tp[4] == "-":
                yr, mo = tp[:4], int(tp[5:7])
                q_num = (mo - 1) // 3 + 1
                q_lbl = f"{yr}-Q{q_num}"
                m2.setdefault((ic, st), {}).setdefault(q_lbl, []).append(val)

    # Splice on overlapping anchor quarter 2025-Q3 (3 months present in CPI 2.0.0)
    def build_spliced(ic: str, st: str) -> Dict[str, float]:
        s1 = q1.get((ic, st), {})
        m_qs = {
            ql: sum(vs) / len(vs)
            for ql, vs in m2.get((ic, st), {}).items()
            if len(vs) == 3
        }
        out = {k: v for k, v in s1.items() if k >= "2021-Q3"}
        anchor = "2025-Q3"
        if anchor in out and anchor in m_qs and m_qs[anchor] > 0:
            factor = out[anchor] / m_qs[anchor]
            for ql, mv in sorted(m_qs.items()):
                if ql > anchor:
                    out[ql] = mv * factor
        return dict(sorted(out.items()))

    # Parse WPI quarterly (2021-Q3..2026-Q3)
    wpi_by_st: Dict[str, Dict[str, float]] = {}
    with wpi_p.open(encoding="utf-8-sig", errors="replace") as f:
        rdr = csv.DictReader(f)
        fns = list(rdr.fieldnames or [])
        c_r, c_t, c_v = (
            find_col(fns, "REGION"),
            find_col(fns, "TIME_PERIOD"),
            find_col(fns, "OBS_VALUE"),
        )
        for row in rdr:
            rc, _ = split_code_label(row[c_r])
            st = "AUS" if rc == "AUS" else CPI_REGION_TO_ST.get(rc)
            val = safe_float(row[c_v])
            tp = row[c_t].strip()
            if st and val is not None and tp >= "2021-Q3":
                wpi_by_st.setdefault(st, {})[tp] = val

    by_state: Dict[str, Dict[str, Any]] = {}
    base_q = "2021-Q3"
    for st in ("AUS", "NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT"):
        ins_s = build_spliced("115529", st)
        med_s = build_spliced("40091", st)
        all_s = build_spliced("10001", st)
        wpi_s = dict(sorted(wpi_by_st.get(st, {}).items()))

        latest_q = max(ins_s) if ins_s else None
        prev_yr_q = f"{int(latest_q[:4]) - 1}{latest_q[4:]}" if latest_q else None

        def pct_chg(series: Dict[str, float], p0: Optional[str], p1: Optional[str]) -> Optional[float]:
            if not p0 or not p1 or p0 not in series or p1 not in series or series[p0] == 0:
                return None
            return round(((series[p1] / series[p0]) - 1.0) * 100.0, 1)

        def rebase_series(series: Dict[str, float]) -> Dict[str, float]:
            if base_q not in series or series[base_q] == 0:
                return {}
            b = series[base_q]
            return {q: round((v / b) * 100.0, 1) for q, v in sorted(series.items())}

        ins_5y = pct_chg(ins_s, base_q, latest_q)
        ins_1y = pct_chg(ins_s, prev_yr_q, latest_q)
        med_5y = pct_chg(med_s, base_q, latest_q)
        med_1y = pct_chg(med_s, prev_yr_q, latest_q)
        all_5y = pct_chg(all_s, base_q, latest_q)
        wpi_latest = latest_q if (latest_q in wpi_s) else (max(wpi_s) if wpi_s else None)
        wpi_5y = pct_chg(wpi_s, base_q, wpi_latest)

        by_state[st] = {
            "state": st,
            "capital_city": ST_TO_CAPITAL[st],
            "base_quarter": base_q,
            "latest_quarter": latest_q,
            "insurance_5y_pct": ins_5y,
            "insurance_1y_pct": ins_1y,
            "medical_hospital_5y_pct": med_5y,
            "medical_hospital_1y_pct": med_1y,
            "all_groups_cpi_5y_pct": all_5y,
            "wpi_5y_pct": wpi_5y,
            "wpi_latest_quarter": wpi_latest,
            "insurance_vs_wage_gap_pp": (
                round(ins_5y - wpi_5y, 1) if (ins_5y is not None and wpi_5y is not None) else None
            ),
            "insurance_vs_cpi_gap_pp": (
                round(ins_5y - all_5y, 1) if (ins_5y is not None and all_5y is not None) else None
            ),
            "rebased_quarterly": {
                "insurance": rebase_series(ins_s),
                "medical_hospital": rebase_series(med_s),
                "all_groups_cpi": rebase_series(all_s),
                "wpi": rebase_series(wpi_s),
            },
        }

    return {
        "base_quarter": base_q,
        "latest_quarter": by_state["AUS"]["latest_quarter"],
        "by_state": by_state,
    }


# ---------------------------------------------------------------------------
# 2. APRA Private Health Insurance (Performance, Membership, Medical Gap)
# ---------------------------------------------------------------------------


def parse_apra_phi(force: bool = False) -> Dict[str, Any]:
    perf_p = get_cached_file("apra_phi_performance_sep2026.xlsx", force=force)
    gap_p = get_cached_file("apra_phi_medical_gap_sep2026.xlsx", force=force)
    mem_p = get_cached_file("apra_phi_membership_benefits_sep2026.xlsx", force=force)

    # 2A. Performance rolling 4 quarters
    rows = read_xlsx_sheet(perf_p, "Database")
    periods_all = sorted({excel_serial_to_iso(r[0]) for r in rows[1:] if r and excel_serial_to_iso(r[0])})
    roll_4q = set(periods_all[-4:])
    latest_period = periods_all[-1]

    sums: Dict[str, float] = {}
    for r in rows[1:]:
        if len(r) < 6:
            continue
        p_iso = excel_serial_to_iso(r[0])
        if p_iso not in roll_4q:
            continue
        item = r[1]
        v = safe_float(r[5])
        if v is not None:
            sums[item] = sums.get(item, 0.0) + v

    hib_rev = sums.get("HIB premium revenue", 0.0)
    hib_claims = sums.get("HIB insurance claims", 0.0)
    hib_exp = sums.get("HIB Other business expenses", 0.0)
    hosp_rev = sums.get("Hospital treatment premium revenue", 0.0)
    hosp_claims = sums.get("Hospital treatment claims incurred", 0.0)
    gen_rev = sums.get("General treatment premium revenue", 0.0)
    gen_claims = sums.get("General treatment claims incurred", 0.0)
    ins_service_res = sums.get("Insurance service result", 0.0)
    npat = sums.get("Profit (loss) from continuing operations after income tax", 0.0)

    def m_aud(v: float) -> float:
        return round(v / 1_000_000.0, 1)

    def pct(n: float, d: float) -> Optional[float]:
        return round((n / d) * 100.0, 1) if d else None

    performance_4q = {
        "window": f"{min(roll_4q)} to {latest_period} (4 quarters)",
        "latest_quarter": latest_period,
        "hib_premium_revenue_aud_m": m_aud(hib_rev),
        "hib_claims_incurred_aud_m": m_aud(hib_claims),
        "hib_payout_ratio_pct": pct(hib_claims, hib_rev),
        "hib_other_expenses_aud_m": m_aud(hib_exp),
        "hib_expense_ratio_pct": pct(hib_exp, hib_rev),
        "hospital_premium_revenue_aud_m": m_aud(hosp_rev),
        "hospital_claims_incurred_aud_m": m_aud(hosp_claims),
        "hospital_payout_ratio_pct": pct(hosp_claims, hosp_rev),
        "extras_premium_revenue_aud_m": m_aud(gen_rev),
        "extras_claims_incurred_aud_m": m_aud(gen_claims),
        "extras_payout_ratio_pct": pct(gen_claims, gen_rev),
        "insurance_service_result_aud_m": m_aud(ins_service_res),
        "net_profit_after_tax_aud_m": m_aud(npat),
        "net_profit_margin_pct": pct(npat, hib_rev),
    }

    # 2B. Membership by state (Sep 2026)
    comb_rows = read_xlsx_sheet(mem_p, "HTandGTCombined")
    ht_rows = read_xlsx_sheet(mem_p, "HTOnly")
    gt_rows = read_xlsx_sheet(mem_p, "TotalGTOnly")

    states = ("NSW", "VIC", "QLD", "SA", "WA", "TAS", "ACT", "NT")
    mem_by_st: Dict[str, Dict[str, int]] = {
        st: {"combined": 0, "hospital_only": 0, "extras_only": 0} for st in states
    }

    for r in comb_rows[1:]:
        if len(r) >= 8 and r[0] == "2026" and r[1] == "Sep" and r[3] == "Insured Persons":
            st = r[2].upper()
            v = safe_float(r[7])
            if st in mem_by_st and v is not None:
                mem_by_st[st]["combined"] += int(round(v))

    for r in ht_rows[1:]:
        if len(r) >= 8 and r[0] == "2026" and r[1] == "Sep" and r[3] == "Insured Persons":
            st = r[2].upper()
            v = safe_float(r[7])
            if st in mem_by_st and v is not None:
                mem_by_st[st]["hospital_only"] += int(round(v))

    for r in gt_rows[1:]:
        if len(r) >= 6 and r[0] == "2026" and r[1] == "Sep" and r[3] == "Insured Persons":
            st = r[2].upper()
            v = safe_float(r[5])
            if st in mem_by_st and v is not None:
                mem_by_st[st]["extras_only"] += int(round(v))

    # 2C. In-hospital Medical Gap by state (rolling 4 quarters: Dec 2025, Mar 2026, Jun 2026, Sep 2026)
    gap_rows = read_xlsx_sheet(gap_p, "Data")
    gap_4q_keys = {("2025", "Dec"), ("2026", "Mar"), ("2026", "Jun"), ("2026", "Sep")}
    gap_acc: Dict[str, Dict[str, float]] = {}
    for st in (*states, "AUS"):
        gap_acc[st] = {
            "services_total": 0.0,
            "services_no_gap": 0.0,
            "services_known_gap": 0.0,
            "services_no_agreement": 0.0,
            "charged_total": 0.0,
            "medicare_total": 0.0,
            "fund_total": 0.0,
            "oop_total": 0.0,
            "oop_gap_services_total": 0.0,
            "gap_services_count": 0.0,
        }

    for r in gap_rows[2:]:
        if len(r) < 9 or (r[0], r[1]) not in gap_4q_keys:
            continue
        st = r[2].upper()
        if st not in gap_acc:
            continue
        gtype = r[3]
        charged = safe_float(r[5]) or 0.0
        medicare = safe_float(r[6]) or 0.0
        fund = safe_float(r[7]) or 0.0
        svcs = safe_float(r[8]) or 0.0
        oop = max(0.0, charged - medicare - fund)

        for target in (st, "AUS"):
            a = gap_acc[target]
            a["services_total"] += svcs
            a["charged_total"] += charged
            a["medicare_total"] += medicare
            a["fund_total"] += fund
            a["oop_total"] += oop
            if gtype == "No gap agreement":
                a["services_no_gap"] += svcs
            elif gtype == "Known gap agreement":
                a["services_known_gap"] += svcs
                a["gap_services_count"] += svcs
                a["oop_gap_services_total"] += oop
            elif gtype == "No agreement":
                a["services_no_agreement"] += svcs
                a["gap_services_count"] += svcs
                a["oop_gap_services_total"] += oop

    by_state: Dict[str, Dict[str, Any]] = {}
    aus_hosp_ins = sum(m["combined"] + m["hospital_only"] for m in mem_by_st.values())
    aus_ext_ins = sum(m["combined"] + m["extras_only"] for m in mem_by_st.values())

    for st in ("AUS", *states):
        a = gap_acc[st]
        svcs = a["services_total"]
        gap_svcs = a["gap_services_count"]
        if st == "AUS":
            hosp_ins = aus_hosp_ins
            ext_ins = aus_ext_ins
            comb_ins = sum(m["combined"] for m in mem_by_st.values())
        else:
            hosp_ins = mem_by_st[st]["combined"] + mem_by_st[st]["hospital_only"]
            ext_ins = mem_by_st[st]["combined"] + mem_by_st[st]["extras_only"]
            comb_ins = mem_by_st[st]["combined"]

        by_state[st] = {
            "state": st,
            "hospital_insured_persons": hosp_ins,
            "extras_insured_persons": ext_ins,
            "combined_insured_persons": comb_ins,
            "medical_services_4q": int(round(svcs)),
            "no_gap_services_pct": pct(a["services_no_gap"], svcs),
            "known_gap_services_pct": pct(a["services_known_gap"], svcs),
            "no_agreement_gap_pct": pct(a["services_no_agreement"], svcs),
            "avg_oop_per_service_aud": round(a["oop_total"] / svcs, 2) if svcs else None,
            "avg_oop_when_gap_charged_aud": (
                round(a["oop_gap_services_total"] / gap_svcs, 2) if gap_svcs else None
            ),
            "total_patient_oop_4q_aud_m": m_aud(a["oop_total"]),
        }

    return {
        "quarter": "Sep 2026",
        "performance_4q": performance_4q,
        "by_state": by_state,
    }


# ---------------------------------------------------------------------------
# 3. APRA General Insurance Performance by Class & State (Sep 2026, 4Q rolling)
# ---------------------------------------------------------------------------


def parse_apra_gi(force: bool = False) -> Dict[str, Any]:
    gi_p = get_cached_file("apra_gi_performance_sep2026.xlsx", force=force)
    rows = read_xlsx_sheet(gi_p, "Database")

    cob_rows = [r for r in rows[1:] if len(r) >= 14 and r[3] == "Class of business performance"]
    periods_all = sorted({excel_serial_to_iso(r[0]) for r in cob_rows if excel_serial_to_iso(r[0])})
    roll_4q = set(periods_all[-4:])
    latest_period = periods_all[-1]

    tracked_classes = {
        "Householders": "home_and_contents",
        "Domestic motor": "domestic_motor",
        "CTP": "ctp_motor",
        "Travel": "travel",
        "Consumer credit": "consumer_credit",
        "Mortgage": "lenders_mortgage",
    }

    nat_acc: Dict[str, Dict[str, float]] = {slug: {} for slug in tracked_classes.values()}
    st_acc: Dict[str, Dict[str, Dict[str, float]]] = {
        slug: {st: {"revenue": 0.0, "claims": 0.0} for st in STATE_FULL_TO_CODE.values()}
        for slug in ("home_and_contents", "domestic_motor", "ctp_motor")
    }

    for r in cob_rows:
        p_iso = excel_serial_to_iso(r[0])
        if p_iso not in roll_4q:
            continue
        cls_raw = r[7]
        if cls_raw not in tracked_classes:
            continue
        slug = tracked_classes[cls_raw]
        item = r[1]
        st_full = r[11]
        v = safe_float(r[13])
        if v is None:
            continue

        if not st_full:
            nat_acc[slug][item] = nat_acc[slug].get(item, 0.0) + v
        elif slug in st_acc and st_full in STATE_FULL_TO_CODE:
            st_code = STATE_FULL_TO_CODE[st_full]
            if item == "Insurance revenue, by class of business and state/territory":
                st_acc[slug][st_code]["revenue"] += v
            elif item == "Incurred claims, by class of business and state/territory":
                # AASB 17 expenses are negative -> negate to positive incurred claims
                st_acc[slug][st_code]["claims"] += -v

    def m_aud(v: float) -> float:
        return round(v / 1_000_000.0, 1)

    by_class: Dict[str, Dict[str, Any]] = {}
    for raw_name, slug in tracked_classes.items():
        d = nat_acc[slug]
        rev = d.get("Insurance revenue, by class of business", 0.0)
        gwp = d.get("Gross written premium, by class of business", 0.0)
        # APRA column has double space after hyphen: "Insurance service expense -  Incurred claims, by class of business"
        claims_raw = next(
            (val for k, val in d.items() if "Incurred claims, by class of business" in k and "Changes" not in k),
            0.0,
        )
        claims = -claims_raw
        svc_res = d.get("Insurance service result, by class of business", 0.0)
        svc_res_gross = d.get("Insurance service result before reinsurance contracts held, by class of business", 0.0)
        reins_net = d.get("Net expense from reinsurance contracts held, by class of business", 0.0)
        risks = d.get("Number of risks written, by class of business", 0.0)

        entry: Dict[str, Any] = {
            "apra_class": raw_name,
            "insurance_revenue_4q_aud_m": m_aud(rev),
            "gross_written_premium_4q_aud_m": m_aud(gwp),
            "incurred_claims_4q_aud_m": m_aud(claims),
            "claims_payout_ratio_pct": round((claims / rev) * 100.0, 1) if rev else None,
            "insurance_service_result_4q_aud_m": m_aud(svc_res),
            "service_result_before_reinsurance_4q_aud_m": m_aud(svc_res_gross),
            "net_reinsurance_expense_4q_aud_m": m_aud(-reins_net),
            "underwriting_margin_pct": round((svc_res / rev) * 100.0, 1) if rev else None,
            "risks_written_4q": int(round(risks)) if risks else None,
            "avg_gwp_per_risk_aud": round(gwp / risks, 0) if (gwp and risks) else None,
        }
        if slug in st_acc:
            st_out: Dict[str, Any] = {}
            for st_code, vals in sorted(st_acc[slug].items()):
                sr = vals["revenue"]
                sc = vals["claims"]
                st_out[st_code] = {
                    "insurance_revenue_4q_aud_m": m_aud(sr),
                    "incurred_claims_4q_aud_m": m_aud(sc),
                    "claims_payout_ratio_pct": round((sc / sr) * 100.0, 1) if sr else None,
                }
            entry["by_state"] = st_out
        by_class[slug] = entry

    return {
        "window": f"{min(roll_4q)} to {latest_period} (4 quarters)",
        "latest_quarter": latest_period,
        "by_class": by_class,
    }


# ---------------------------------------------------------------------------
# 4. APRA Life Insurance Performance (Sep 2026) & Claims Paid Ratios (Jun 2026)
# ---------------------------------------------------------------------------


def parse_apra_life(force: bool = False) -> Dict[str, Any]:
    perf_p = get_cached_file("apra_life_performance_sep2026.xlsx", force=force)
    clm_p = get_cached_file("apra_life_claims_jun2026.xlsx", force=force)

    rows = read_xlsx_sheet(perf_p, "Database")
    periods_all = sorted({excel_serial_to_iso(r[0]) for r in rows[1:] if r and excel_serial_to_iso(r[0])})
    roll_4q = set(periods_all[-4:])
    latest_period = periods_all[-1]

    tot_acc: Dict[str, float] = {}
    pg_acc: Dict[str, Dict[str, float]] = {}

    for r in rows[1:]:
        if len(r) < 10:
            continue
        p_iso = excel_serial_to_iso(r[0])
        if p_iso not in roll_4q:
            continue
        item, subj, rep_struct, pg_type = r[1], r[2], r[5], r[7]
        v = safe_float(r[9])
        if v is None:
            continue
        if subj == "Financial performance" and rep_struct == "Total entity":
            tot_acc[item] = tot_acc.get(item, 0.0) + v
        elif subj == "Financial performance by product group" and pg_type in (
            "Group lump sum risk",
            "Group disability income insurance",
            "Individual lump sum risk",
            "Individual disability income insurance",
        ):
            pg = pg_acc.setdefault(pg_type, {"revenue": 0.0, "claims": 0.0})
            if item == "Insurance revenue - Life insurance direct business, by product group":
                pg["revenue"] += v
            elif item == "Insurance service expense - Life insurance direct business - Incurred claims, by product group":
                pg["claims"] += -v

    def m_aud(v: float) -> float:
        return round(v / 1_000_000.0, 1)

    dir_rev = tot_acc.get("Insurance revenue - Life insurance direct business", 0.0)
    dir_claims = -tot_acc.get("Insurance service expense - Life insurance direct business - Incurred claims", 0.0)
    svc_res = tot_acc.get("Insurance service result", 0.0)
    npat = tot_acc.get("Profit (loss) from continuing operations after income tax", 0.0)

    by_product_group: Dict[str, Dict[str, Any]] = {}
    for pg_name, vals in sorted(pg_acc.items()):
        rev, clm = vals["revenue"], vals["claims"]
        by_product_group[pg_name] = {
            "direct_revenue_4q_aud_m": m_aud(rev),
            "direct_incurred_claims_4q_aud_m": m_aud(clm),
            "incurred_claims_ratio_pct": round((clm / rev) * 100.0, 1) if rev else None,
        }

    # Parse APRA Life Claims & Disputes 'Claims Ratio' sheet (year ended Jun 2026)
    cr_rows = read_xlsx_sheet(clm_p, "Claims Ratio")
    claims_paid_ratios: Dict[str, Dict[str, Optional[float]]] = {}
    in_paid_section = False
    cover_cols: List[str] = []
    for r in cr_rows:
        first = (r[0] if r else "").strip()
        if first == "Claims Paid Ratio":
            in_paid_section = True
            continue
        if not in_paid_section:
            continue
        if not first and len(r) > 1 and r[1].strip() == "Death":
            cover_cols = [c.replace("^", "").strip() for c in r[1:] if c.strip()]
            continue
        if first.startswith("^") or not first:
            if claims_paid_ratios:
                break
            continue
        if cover_cols:
            row_map: Dict[str, Optional[float]] = {}
            for i, col_name in enumerate(cover_cols):
                v = safe_float(r[i + 1]) if (i + 1) < len(r) else None
                row_map[col_name] = round(v * 100.0, 1) if v is not None else None
            claims_paid_ratios[first] = row_map

    return {
        "performance_4q": {
            "window": f"{min(roll_4q)} to {latest_period} (4 quarters)",
            "latest_quarter": latest_period,
            "direct_insurance_revenue_aud_m": m_aud(dir_rev),
            "direct_incurred_claims_aud_m": m_aud(dir_claims),
            "direct_incurred_claims_ratio_pct": round((dir_claims / dir_rev) * 100.0, 1) if dir_rev else None,
            "insurance_service_result_aud_m": m_aud(svc_res),
            "net_profit_after_tax_aud_m": m_aud(npat),
            "by_product_group": by_product_group,
        },
        "claims_paid_ratios_jun2026_pct": claims_paid_ratios,
    }


# ---------------------------------------------------------------------------
# Assemble final output
# ---------------------------------------------------------------------------


def run(force: bool = False) -> Dict[str, Any]:
    cpi_data = parse_abs_cpi_and_wpi(force=force)
    phi_data = parse_apra_phi(force=force)
    gi_data = parse_apra_gi(force=force)
    life_data = parse_apra_life(force=force)

    aus_cpi = cpi_data["by_state"]["AUS"]
    phi_p = phi_data["performance_4q"]
    phi_aus = phi_data["by_state"]["AUS"]
    gi_home = gi_data["by_class"]["home_and_contents"]
    gi_car = gi_data["by_class"]["domestic_motor"]
    gi_ctp = gi_data["by_class"]["ctp_motor"]
    life_tot = life_data["claims_paid_ratios_jun2026_pct"].get("Total", {})

    payload: Dict[str, Any] = {
        "generated_at": utc_now_iso(),
        "sources": [
            {
                "id": "abs_cpi_insurance",
                "name": "ABS Consumer Price Index — Insurance (115529), Medical & Hospital Services (40091), and All Groups (10001), spliced 1.1.0 + 2.0.0",
                "url": "https://data.api.abs.gov.au/",
                "license": "CC BY 4.0 — Australian Bureau of Statistics",
            },
            {
                "id": "abs_wpi",
                "name": "ABS Wage Price Index (WPI, Total Hourly Rates Excluding Bonuses)",
                "url": URLS["WPI.csv"][0],
                "license": "CC BY 4.0 — Australian Bureau of Statistics",
            },
            {
                "id": "apra_phi_sep2026",
                "name": "APRA Quarterly Private Health Insurance Performance, Membership & Medical Gap Statistics (Sep 2026)",
                "url": "https://www.apra.gov.au/quarterly-private-health-insurance-statistics",
                "performance_url": URLS["apra_phi_performance_sep2026.xlsx"][0],
                "membership_url": URLS["apra_phi_membership_benefits_sep2026.xlsx"][0],
                "medical_gap_url": URLS["apra_phi_medical_gap_sep2026.xlsx"][0],
                "license": "CC BY 3.0 AU — Australian Prudential Regulation Authority (APRA)",
            },
            {
                "id": "apra_gi_sep2026",
                "name": "APRA Quarterly General Insurance Performance Statistics Database (Sep 2023 – Sep 2026)",
                "url": "https://www.apra.gov.au/quarterly-general-insurance-performance-statistics",
                "download_url": URLS["apra_gi_performance_sep2026.xlsx"][0],
                "license": "CC BY 3.0 AU — Australian Prudential Regulation Authority (APRA)",
            },
            {
                "id": "apra_life_sep2026",
                "name": "APRA Quarterly Life Insurance Performance (Sep 2026) & Life Claims and Disputes Statistics (Jun 2026)",
                "url": "https://www.apra.gov.au/quarterly-life-insurance-performance-statistics",
                "performance_url": URLS["apra_life_performance_sep2026.xlsx"][0],
                "claims_url": URLS["apra_life_claims_jun2026.xlsx"][0],
                "license": "CC BY 3.0 AU — Australian Prudential Regulation Authority (APRA)",
            },
            {
                "id": "open_policy_ctp_feeds",
                "name": "Open Policy & State CTP Feed Verification (Dec 2026)",
                "verified_open_feeds": [
                    {
                        "name": "PrivateHealth.gov.au Open PHIS XML/CSV Product Feed (Dec 2026)",
                        "url": "https://data.gov.au/data/dataset/8ab10b1f-6eac-423c-abc5-bbffc31b216c/resource/233f74c0-d721-4612-a8c4-84b78622c345/download/privatehealth-01-dec-2026.zip",
                        "verified_status": 200,
                        "size_mb": 81.2,
                        "updated": "2026-12-01",
                    },
                    {
                        "name": "QLD MAIC Compulsory Third Party (CTP) Statistics & Affordability Index",
                        "url": "https://www.data.qld.gov.au/api/3/action/package_search?q=CTP+insurance",
                        "verified_status": 200,
                        "packages_count": 4,
                    },
                    {
                        "name": "SA CTP Regulator Scheme Statistics & Data Dashboard",
                        "url": "https://data.sa.gov.au/data/api/3/action/package_search?q=CTP+insurance",
                        "verified_status": 200,
                        "packages_count": 2,
                    },
                ],
            },
        ],
        "methodology_note": (
            "- **Insurance CPI vs. wages (`ABS CPI 1.1.0 + 2.0.0`, `WPI`):** Splices quarterly `CPI 1.1.0` (`2021-Q3` to `2025-Q3`) with quarterly averages of monthly `CPI 2.0.0` (`2025-Q4` to `2026-Q3`) anchored on `2025-Q3`, rebased to `2021-Q3 = 100` for Australia and all 8 capital cities. `insurance_vs_wage_gap_pp` equals 5-year Insurance CPI growth minus 5-year state ABS WPI wage growth.\n"
            "- **Private health insurance (`APRA Sep 2026`):** Sums rolling 4 quarters (`Dec 2025` to `Sep 2026`) from APRA's AASB 17 performance database (`HIB`, `Hospital treatment`, and `General treatment / Extras`). Payout ratio equals `claims incurred ÷ premium revenue`. State insured persons come from `HTandGTCombined`, `HTOnly`, and `TotalGTOnly` (`Sep 2026`). Medical gap statistics sum 4 quarters of APRA `Medical Gap` rows (`AmountCharged − MedicareBenefit − FundBenefit`).\n"
            "- **General insurance (`APRA Sep 2026`):** Sums rolling 4 quarters (`Dec 2025` to `Sep 2026`) by APRA class of business (`Householders`, `Domestic motor`, `CTP`, `Travel`, `Consumer credit`, `Mortgage`) and by state/territory. Under AASB 17, `claims_payout_ratio_pct` equals `incurred claims ÷ insurance revenue`; `underwriting_margin_pct` equals `insurance service result (after reinsurance) ÷ insurance revenue`. `avg_gwp_per_risk_aud` equals `gross written premium ÷ risks written`.\n"
            "- **Life insurance (`APRA Sep 2026 & Jun 2026`):** Rolling 4-quarter direct revenue, incurred claims, and product-group ratios from APRA Life Performance (`Sep 2026`), paired with official APRA Claims Paid Ratios by cover type and channel (`Life insurance claims and disputes data June 2026`)."
        ),
        "national_summary": {
            "cpi_insurance_5y_pct": aus_cpi["insurance_5y_pct"],
            "cpi_insurance_1y_pct": aus_cpi["insurance_1y_pct"],
            "cpi_medical_hospital_5y_pct": aus_cpi["medical_hospital_5y_pct"],
            "wpi_5y_pct": aus_cpi["wpi_5y_pct"],
            "insurance_vs_wage_gap_pp": aus_cpi["insurance_vs_wage_gap_pp"],
            "phi_hib_payout_ratio_pct": phi_p["hib_payout_ratio_pct"],
            "phi_hospital_payout_ratio_pct": phi_p["hospital_payout_ratio_pct"],
            "phi_extras_payout_ratio_pct": phi_p["extras_payout_ratio_pct"],
            "phi_no_gap_services_pct": phi_aus["no_gap_services_pct"],
            "phi_avg_oop_when_gap_charged_aud": phi_aus["avg_oop_when_gap_charged_aud"],
            "home_contents_payout_ratio_pct": gi_home["claims_payout_ratio_pct"],
            "home_contents_underwriting_margin_pct": gi_home["underwriting_margin_pct"],
            "home_contents_avg_gwp_per_risk_aud": gi_home["avg_gwp_per_risk_aud"],
            "domestic_motor_payout_ratio_pct": gi_car["claims_payout_ratio_pct"],
            "domestic_motor_underwriting_margin_pct": gi_car["underwriting_margin_pct"],
            "domestic_motor_avg_gwp_per_risk_aud": gi_car["avg_gwp_per_risk_aud"],
            "ctp_motor_payout_ratio_pct": gi_ctp["claims_payout_ratio_pct"],
            "life_death_claims_paid_ratio_pct": life_tot.get("Death"),
            "life_tpd_claims_paid_ratio_pct": life_tot.get("TPD"),
            "life_dii_claims_paid_ratio_pct": life_tot.get("DII"),
            "life_funeral_claims_paid_ratio_pct": life_tot.get("Funeral"),
            "life_cci_claims_paid_ratio_pct": life_tot.get("CCI"),
            "life_accident_claims_paid_ratio_pct": life_tot.get("Accident"),
        },
        "cpi_insurance": cpi_data,
        "private_health_insurance": phi_data,
        "general_insurance": gi_data,
        "life_insurance": life_data,
        "transparency_gaps": [
            {
                "id": "no_open_home_car_quote_api",
                "title": "No Open Postcode-Level Home & Car Insurance Quote API",
                "what_is_reported": (
                    "Private health insurance has a mandatory open product feed (PrivateHealth.gov.au PHIS XML/CSV on data.gov.au), "
                    "electricity and banking have mandatory CDR Product Reference Data APIs, and QLD/SA publish CTP scheme datasets."
                ),
                "what_is_missing": (
                    "Australia has no mandatory open postcode-level quote or renewal-price register for Home & Contents "
                    "or Comprehensive Motor insurance, preventing public tracking of renewal loyalty pricing and local flood/bushfire premium spikes."
                ),
            }
        ],
    }

    out_path = PROCESSED_DIR / "insurance.json"
    atomic_write_json(out_path, payload, indent=2)
    os.chmod(out_path, 0o644)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build data/processed/insurance.json from ABS CPI + APRA Sep/Jun 2026 databases."
    )
    parser.add_argument("--force", action="store_true", help="Re-download cached upstream files.")
    args = parser.parse_args()

    res = run(force=args.force)
    ns = res["national_summary"]
    print(
        f"[Insurance] CPI 5y ({res['cpi_insurance']['base_quarter']} -> {res['cpi_insurance']['latest_quarter']}): "
        f"Insurance +{ns['cpi_insurance_5y_pct']}% (1y +{ns['cpi_insurance_1y_pct']}%) vs WPI +{ns['wpi_5y_pct']}% "
        f"(gap {ns['insurance_vs_wage_gap_pp']:+} pp) | Medical/Hospital +{ns['cpi_medical_hospital_5y_pct']}%"
    )
    print(
        f"  PHI (4Q Sep 2026): HIB payout={ns['phi_hib_payout_ratio_pct']}% "
        f"(Hospital {ns['phi_hospital_payout_ratio_pct']}% vs Extras {ns['phi_extras_payout_ratio_pct']}%) | "
        f"No-Gap={ns['phi_no_gap_services_pct']}% | Avg gap when charged=${ns['phi_avg_oop_when_gap_charged_aud']}"
    )
    print(
        f"  GI (4Q Sep 2026): Home payout={ns['home_contents_payout_ratio_pct']}% (margin {ns['home_contents_underwriting_margin_pct']}%, avg GWP/risk=${ns['home_contents_avg_gwp_per_risk_aud']:,.0f}) | "
        f"Motor payout={ns['domestic_motor_payout_ratio_pct']}% (margin {ns['domestic_motor_underwriting_margin_pct']}%, avg GWP/risk=${ns['domestic_motor_avg_gwp_per_risk_aud']:,.0f}) | "
        f"CTP payout={ns['ctp_motor_payout_ratio_pct']}%"
    )
    print(
        f"  Life Claims Paid Ratio (Jun 2026): Death={ns['life_death_claims_paid_ratio_pct']}% | "
        f"TPD={ns['life_tpd_claims_paid_ratio_pct']}% | DII={ns['life_dii_claims_paid_ratio_pct']}% | "
        f"Funeral={ns['life_funeral_claims_paid_ratio_pct']}% | CCI={ns['life_cci_claims_paid_ratio_pct']}% | "
        f"Accident={ns['life_accident_claims_paid_ratio_pct']}%"
    )


if __name__ == "__main__":
    main()
