#!/usr/bin/env python3
"""
Wave 8A: Pay Gaps & Structural Inequality Pipeline (3 Pillars)

Produces:
  - data/processed/pay_gaps.json (< 400 KB summary + 150/150 division metrics)
  - data/processed/pay_gaps_directory.json (full 8,617 WGEA employers + ~1,100 ATO occupations)

Official keyless HTTP 200 sources only (pure Python stdlib — no pip deps):
  Pillar 1 (Gender):
    - WGEA 2024-25 Employer Gender Pay Gaps (8,617 private & Commonwealth employers)
    - ABS Census 2021 C21_G17_CED + Bullwinkel SA2s (150/150 electorate Male vs Female medians)
    - ABS Average Weekly Earnings (AWE 2024-2026, Sex x Sector)
    - ATO Taxation Statistics 2023-24 Table 15A (within-occupation Male vs Female) & Table 16A/B (percentiles)
    - AusTender OCDS contract ABN cross-reference with WGEA 2024-25 (exact 11-digit ABN match)
  Pillar 2 (Ethnicity / First Nations / Migrant / Language):
    - ABS Census 2021 Indigenous Profile DataPacks (AUS, STE, IREG: I04, I08, I13A/B, I19A, I01C)
    - ABS Personal Income in Australia 2023-24 Tables 11 & 12 (migrants by visa, applicant, arrival cohort, sex)
    - ABS Census 2021 C21_G09_CED & C21_G13_CED + Bullwinkel SA2s (overseas-born & English proficiency)
  Pillar 3 (Class / Occupation / Education / Capital vs Labour / Area):
    - ABS Personal Income in Australia 2023-24 Tables 3.4 & 7.4 (SA2 -> 150 CEDs Gini, Top 1%/10%, P80/P20, capital share)
    - ATO Taxation Statistics 2023-24 Table 3A (capital vs labour income by bracket) & Table 27A (landlord concentration)
    - ABS Employee Earnings, August 2025 Tables 02 & 06 (education pay ladder, permanent vs casual, FT vs PT)
    - ABS SEIFA 2021 IRSAD mapped to 2025 electoral boundaries (150/150 divisions)
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import math
import os
import re
import statistics
import sys
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "data" / "cache" / "pay_gaps"
WGEA_XLSX = ROOT / "data" / "cache" / "wave3_equity" / "wgea_gender_pay_gaps.xlsx"
AUSTENDER_DIR = ROOT / "data" / "cache" / "money" / "austender"
SA2_WEIGHTS_PATH = ROOT / "data" / "cache" / "building_approvals" / "sa2_to_ced2025_weights.json"
DIVISIONS_PATH = ROOT / "data" / "processed" / "divisions_dataset.json"
MOBILITY_WAITS_PATH = ROOT / "data" / "processed" / "mobility_waits.json"
OUT_SUMMARY = ROOT / "data" / "processed" / "pay_gaps.json"
OUT_DIRECTORY = ROOT / "data" / "processed" / "pay_gaps_directory.json"

NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

STATE_CODE_MAP = {
    "1": "NSW",
    "2": "VIC",
    "3": "QLD",
    "4": "SA",
    "5": "WA",
    "6": "TAS",
    "7": "NT",
    "8": "ACT",
}

STATE_NAME_TO_ABBR = {
    "New South Wales": "NSW",
    "Victoria": "VIC",
    "Queensland": "QLD",
    "South Australia": "SA",
    "Western Australia": "WA",
    "Tasmania": "TAS",
    "Northern Territory": "NT",
    "Australian Capital Territory": "ACT",
}

INCP_BRACKETS: List[Tuple[str, float, float]] = [
    ("1", 0.0, 1.0),
    ("2", 1.0, 150.0),
    ("3", 150.0, 300.0),
    ("4", 300.0, 400.0),
    ("5", 400.0, 500.0),
    ("6", 500.0, 650.0),
    ("7", 650.0, 800.0),
    ("8", 800.0, 1000.0),
    ("9", 1000.0, 1250.0),
    ("10", 1250.0, 1500.0),
    ("11", 1500.0, 1750.0),
    ("12", 1750.0, 2000.0),
    ("13", 2000.0, 3000.0),
    ("14", 3000.0, 3500.0),
    ("15", 3500.0, 5000.0),
]

I08_BRACKETS: List[Tuple[str, float, float]] = [
    ("Negative_Nil_income", 0.0, 1.0),
    ("1_149", 1.0, 150.0),
    ("150_299", 150.0, 300.0),
    ("300_399", 300.0, 400.0),
    ("400_499", 400.0, 500.0),
    ("500_649", 500.0, 650.0),
    ("650_799", 650.0, 800.0),
    ("800_999", 800.0, 1000.0),
    ("1000_1249", 1000.0, 1250.0),
    ("1250_1499", 1250.0, 1500.0),
    ("1500_1749", 1500.0, 1750.0),
    ("1750_1999", 1750.0, 2000.0),
    ("2000_2999", 2000.0, 3000.0),
    ("3000_or_more", 3000.0, 4500.0),
]


def atomic_write_json(path: Path, payload: Any, compact: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            if compact:
                json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
            else:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
                fh.write("\n")
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def to_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    s = str(val).strip().replace(",", "").replace("$", "").replace("%", "")
    if not s or s.lower() in ("na", "n/a", "np", "none", "null", "..", "-", "—"):
        return None
    try:
        f = float(s)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except ValueError:
        return None


def to_int(val: Any) -> Optional[int]:
    f = to_float(val)
    return int(round(f)) if f is not None else None


def clean_abn(val: Any) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    if s.endswith(".0"):
        s = s[:-2]
    digits = re.sub(r"\D", "", s)
    return digits if len(digits) == 11 else ""


def r1(val: Optional[float]) -> Optional[float]:
    return round(val, 1) if val is not None else None


def r2(val: Optional[float]) -> Optional[float]:
    return round(val, 2) if val is not None else None


def r3(val: Optional[float]) -> Optional[float]:
    return round(val, 3) if val is not None else None


def pct_gap(ref_high: Optional[float], ref_low: Optional[float]) -> Optional[float]:
    """Standard ABS/WGEA gender/group pay gap: (high - low) / high * 100."""
    if ref_high is None or ref_low is None or ref_high <= 0:
        return None
    return round((ref_high - ref_low) / ref_high * 100.0, 2)


def interpolate_median(counts: Dict[str, float], brackets: List[Tuple[str, float, float]]) -> Optional[float]:
    total = sum(counts.get(code, 0.0) for code, _, _ in brackets)
    if total <= 0:
        return None
    target = total / 2.0
    cum = 0.0
    for code, lo, hi in brackets:
        c = counts.get(code, 0.0)
        if cum + c >= target and c > 0:
            frac = (target - cum) / c
            return round(lo + frac * (hi - lo), 1)
        cum += c
    return brackets[-1][1]


def iter_xlsx_rows(path: Path, sheet_name: str) -> Iterable[Tuple[int, Dict[str, str]]]:
    """Memory-efficient stdlib streaming XLSX reader."""
    with zipfile.ZipFile(path) as z:
        ss: List[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall(f"{{{NS_MAIN}}}si"):
                ss.append("".join(t.text or "" for t in si.iter(f"{{{NS_MAIN}}}t")))
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rmap = {r.attrib["Id"]: r.attrib["Target"] for r in rels}
        target = None
        for s in wb.findall(f".//{{{NS_MAIN}}}sheet"):
            if (s.attrib.get("name") or "").strip() == sheet_name.strip():
                t = rmap[s.attrib[f"{{{NS_REL}}}id"]]
                target = t if t.startswith("xl/") else "xl/" + t.lstrip("/")
                break
        if not target:
            raise KeyError(f"Sheet '{sheet_name}' not found in {path.name}")
        row_tag = f"{{{NS_MAIN}}}row"
        v_tag = f"{{{NS_MAIN}}}v"
        is_tag = f"{{{NS_MAIN}}}is"
        t_tag = f"{{{NS_MAIN}}}t"
        with z.open(target) as fh:
            for _, elem in ET.iterparse(fh, events=("end",)):
                if elem.tag == row_tag:
                    rv: Dict[str, str] = {}
                    for c in elem:
                        ref = c.attrib.get("r", "")
                        col = "".join(ch for ch in ref if ch.isalpha())
                        typ = c.attrib.get("t", "")
                        v = c.find(v_tag)
                        val: Optional[str] = None
                        if typ == "s" and v is not None and v.text is not None:
                            idx = int(v.text)
                            val = ss[idx] if 0 <= idx < len(ss) else ""
                        elif typ == "inlineStr":
                            is_el = c.find(is_tag)
                            if is_el is not None:
                                val = "".join(x.text or "" for x in is_el.iter(t_tag))
                        elif v is not None and v.text is not None:
                            val = v.text
                        if val is not None and val != "":
                            rv[col] = val
                    yield int(elem.attrib.get("r", "0") or 0), rv
                    elem.clear()


def find_cache_file(pattern: str) -> Path:
    matches = sorted(CACHE_DIR.glob(pattern))
    if not matches:
        raise FileNotFoundError(f"Missing cached file matching {pattern} in {CACHE_DIR}")
    return matches[0]


def load_divisions() -> Tuple[Dict[str, Dict[str, Any]], Dict[str, str], Dict[str, str]]:
    """Return (divisions_by_key, ced_code_to_key, norm_name_to_key)."""
    raw = json.loads(DIVISIONS_PATH.read_text(encoding="utf-8"))
    divs = raw["divisions"]
    by_key: Dict[str, Dict[str, Any]] = {}
    ced_to_key: Dict[str, str] = {}
    name_to_key: Dict[str, str] = {}
    items = divs.values() if isinstance(divs, dict) else divs
    for d in items:
        k = d.get("key") or d.get("division_key")
        name = d.get("division") or d.get("name") or k
        st_raw = d.get("state") or ""
        st = STATE_NAME_TO_ABBR.get(st_raw, st_raw)
        ced = str(d.get("ced_code") or "").strip()
        by_key[k] = {
            "division_key": k,
            "name": name,
            "state": st,
            "ced_code": ced,
        }
        if ced:
            ced_to_key[ced] = k
        name_to_key[re.sub(r"[^a-z0-9]", "", name.lower())] = k
    assert len(by_key) == 150, f"Expected 150 divisions, got {len(by_key)}"
    return by_key, ced_to_key, name_to_key


# ---------------------------------------------------------------------------
# PILLAR 1: GENDER PAY GAPS (WGEA + C21_G17 + ABS AWE + ATO T15A & T16)
# ---------------------------------------------------------------------------

def parse_austender_abns() -> Dict[str, Dict[str, Any]]:
    """Aggregate cached AusTender OCDS contract notices by 11-digit supplier ABN."""
    by_abn: Dict[str, Dict[str, Any]] = {}
    if not AUSTENDER_DIR.exists():
        return by_abn
    for fp in sorted(AUSTENDER_DIR.glob("window_*.json")):
        try:
            doc = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        releases = doc.get("releases") if isinstance(doc, dict) else None
        if not isinstance(releases, list):
            continue
        for rel in releases:
            parties = rel.get("parties") or []
            contracts = rel.get("contracts") or []
            agencies = [p.get("name", "") for p in parties if "procuringEntity" in (p.get("roles") or [])]
            agency = agencies[0] if agencies else ""
            suppliers = [p for p in parties if "supplier" in (p.get("roles") or [])]
            if not suppliers or not contracts:
                continue
            val = 0.0
            for c in contracts:
                amt = (c.get("value") or {}).get("amount")
                fv = to_float(amt)
                if fv:
                    val += fv
            for sup in suppliers:
                abn = ""
                ident = sup.get("identifier") or {}
                if str(ident.get("scheme") or "").upper() in ("AU-ABN", "ABN"):
                    abn = clean_abn(ident.get("id"))
                if not abn:
                    for add in sup.get("additionalIdentifiers") or []:
                        if str(add.get("scheme") or "").upper() in ("AU-ABN", "ABN"):
                            abn = clean_abn(add.get("id"))
                            if abn:
                                break
                if not abn:
                    abn = clean_abn(ident.get("id"))
                if not abn:
                    continue
                rec = by_abn.setdefault(
                    abn,
                    {
                        "abn": abn,
                        "supplier_name": sup.get("name", "").strip(),
                        "contract_count": 0,
                        "total_value_aud": 0.0,
                        "agencies": set(),
                    },
                )
                rec["contract_count"] += len(contracts)
                rec["total_value_aud"] += val
                if agency:
                    rec["agencies"].add(agency)
    for rec in by_abn.values():
        rec["total_value_aud"] = round(rec["total_value_aud"], 2)
        rec["agencies"] = sorted(rec["agencies"])[:5]
    return by_abn


def parse_wgea(austender_abns: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Parse WGEA 2024-25 Employer Gender Pay Gaps (8,617 employers)."""
    employers_dir: List[Dict[str, Any]] = []
    all_med_gpg: List[float] = []
    all_avg_gpg: List[float] = []
    all_prev_med: List[float] = []
    yoy_deltas: List[float] = []
    in_target = 0
    fav_men = 0
    fav_women = 0

    by_sector: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_size: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_industry: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    austender_matches: List[Dict[str, Any]] = []

    q_women = {"upper": [], "upper_middle": [], "lower_middle": [], "lower": []}
    q_rem = {"upper": [], "upper_middle": [], "lower_middle": [], "lower": []}
    overall_women: List[float] = []
    overall_rem: List[float] = []

    large_employers: List[Dict[str, Any]] = []

    for rno, rv in iter_xlsx_rows(WGEA_XLSX, "2. Employers"):
        if rno < 5:
            continue
        name = (rv.get("A") or "").strip()
        abn = clean_abn(rv.get("B"))
        if not name or not abn:
            continue
        sector = (rv.get("C") or "").strip()
        industry = (rv.get("D") or "").strip()
        size = (rv.get("F") or "").strip()

        def pct100(col: str) -> Optional[float]:
            v = to_float(rv.get(col))
            return round(v * 100.0, 1) if v is not None else None

        avg_tot = pct100("G")
        avg_base = pct100("H")
        med_tot = pct100("I")
        med_base = pct100("J")
        prev_med_tot = pct100("M")
        pct_w = pct100("O")
        uq_w = pct100("P")
        umq_w = pct100("Q")
        lmq_w = pct100("R")
        lq_w = pct100("S")
        avg_rem_aud = to_int(rv.get("T"))
        uq_rem = to_int(rv.get("U"))
        umq_rem = to_int(rv.get("V"))
        lmq_rem = to_int(rv.get("W"))
        lq_rem = to_int(rv.get("X"))

        row = {
            "n": name,
            "abn": abn,
            "sec": "Public" if "public" in sector.lower() else "Private",
            "ind": industry,
            "sz": size,
            "mg": med_tot,
            "ag": avg_tot,
            "mb": med_base,
            "pmg": prev_med_tot,
            "w": pct_w,
            "uq": uq_w,
            "lq": lq_w,
            "rem": avg_rem_aud,
        }
        employers_dir.append(row)

        if med_tot is not None:
            all_med_gpg.append(med_tot)
            if -5.0 <= med_tot <= 5.0:
                in_target += 1
            elif med_tot > 5.0:
                fav_men += 1
            else:
                fav_women += 1
        if avg_tot is not None:
            all_avg_gpg.append(avg_tot)
        if prev_med_tot is not None:
            all_prev_med.append(prev_med_tot)
        if med_tot is not None and prev_med_tot is not None:
            yoy_deltas.append(med_tot - prev_med_tot)

        if pct_w is not None:
            overall_women.append(pct_w)
        if avg_rem_aud is not None:
            overall_rem.append(avg_rem_aud)
        for qk, qv, qr in [
            ("upper", uq_w, uq_rem),
            ("upper_middle", umq_w, umq_rem),
            ("lower_middle", lmq_w, lmq_rem),
            ("lower", lq_w, lq_rem),
        ]:
            if qv is not None:
                q_women[qk].append(qv)
            if qr is not None:
                q_rem[qk].append(qr)

        by_sector[row["sec"]].append(row)
        if size:
            by_size[size].append(row)
        if industry:
            by_industry[industry].append(row)

        if size in ("1000-4999", "5000+") and med_tot is not None:
            large_employers.append(row)

        if abn and abn in austender_abns:
            at = austender_abns[abn]
            austender_matches.append({
                "employer_name": name,
                "abn": abn,
                "industry": industry,
                "size": size,
                "median_total_gpg_pct": med_tot,
                "avg_total_gpg_pct": avg_tot,
                "pct_women": pct_w,
                "upper_quartile_pct_women": uq_w,
                "austender_contract_count": at["contract_count"],
                "austender_value_aud": at["total_value_aud"],
                "sample_agencies": at["agencies"][:3],
            })

    def group_stats(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
        mgs = [r["mg"] for r in rows if r["mg"] is not None]
        ags = [r["ag"] for r in rows if r["ag"] is not None]
        pmgs = [r["pmg"] for r in rows if r["pmg"] is not None]
        ws = [r["w"] for r in rows if r["w"] is not None]
        uqs = [r["uq"] for r in rows if r["uq"] is not None]
        lqs = [r["lq"] for r in rows if r["lq"] is not None]
        rems = [r["rem"] for r in rows if r["rem"] is not None]
        med_m = round(statistics.median(mgs), 1) if mgs else None
        prev_m = round(statistics.median(pmgs), 1) if pmgs else None
        return {
            "employers": len(rows),
            "median_of_median_total_gpg_pct": med_m,
            "mean_of_median_total_gpg_pct": round(statistics.mean(mgs), 1) if mgs else None,
            "median_of_avg_total_gpg_pct": round(statistics.median(ags), 1) if ags else None,
            "prev_year_median_gpg_pct": prev_m,
            "yoy_change_pp": round(med_m - prev_m, 1) if (med_m is not None and prev_m is not None) else None,
            "avg_pct_women": round(statistics.mean(ws), 1) if ws else None,
            "upper_quartile_pct_women": round(statistics.mean(uqs), 1) if uqs else None,
            "lower_quartile_pct_women": round(statistics.mean(lqs), 1) if lqs else None,
            "median_avg_rem_aud": int(round(statistics.median(rems))) if rems else None,
        }

    size_order = ["<250", "250-499", "500-999", "1000-4999", "5000+"]
    industries_out = []
    for ind, rows in by_industry.items():
        st = group_stats(rows)
        st["industry"] = ind
        industries_out.append(st)
    industries_out.sort(key=lambda x: (x["median_of_median_total_gpg_pct"] if x["median_of_median_total_gpg_pct"] is not None else -999), reverse=True)

    austender_matches.sort(key=lambda x: x["austender_value_aud"], reverse=True)
    large_sorted_hi = sorted(large_employers, key=lambda r: (r["mg"] or -999), reverse=True)[:15]
    large_sorted_lo = sorted(large_employers, key=lambda r: abs(r["mg"] or 999))[:10]

    med_all = round(statistics.median(all_med_gpg), 1)
    prev_all = round(statistics.median(all_prev_med), 1) if all_prev_med else None
    n_valid = len(all_med_gpg)

    wgea_summary = {
        "period": "2024-25",
        "previous_period": "2023-24",
        "total_employers": len(employers_dir),
        "employers_with_median_gpg": n_valid,
        "median_employer_median_total_gpg_pct": med_all,
        "mean_employer_median_total_gpg_pct": round(statistics.mean(all_med_gpg), 1),
        "median_employer_avg_total_gpg_pct": round(statistics.median(all_avg_gpg), 1),
        "prev_year_median_employer_gpg_pct": prev_all,
        "yoy_median_change_pp": round(med_all - prev_all, 1) if prev_all is not None else None,
        "median_employer_yoy_shift_pp": round(statistics.median(yoy_deltas), 1) if yoy_deltas else None,
        "within_target_range_pct": round(in_target / n_valid * 100.0, 1),
        "favouring_men_over_5pct_pct": round(fav_men / n_valid * 100.0, 1),
        "favouring_women_over_5pct_pct": round(fav_women / n_valid * 100.0, 1),
        "avg_workforce_pct_women": round(statistics.mean(overall_women), 1),
        "median_employer_avg_rem_aud": int(round(statistics.median(overall_rem))),
        "quartile_glass_ceiling": {
            q: {
                "avg_pct_women": round(statistics.mean(q_women[q]), 1),
                "median_avg_rem_aud": int(round(statistics.median(q_rem[q]))),
            }
            for q in ("upper", "upper_middle", "lower_middle", "lower")
        },
        "by_sector": {sec: group_stats(rows) for sec, rows in sorted(by_sector.items())},
        "by_size": [
            {"size_band": sz, **group_stats(by_size[sz])}
            for sz in size_order
            if sz in by_size
        ],
        "by_industry": industries_out,
        "large_employers_highest_gpg": [
            {
                "employer_name": r["n"],
                "abn": r["abn"],
                "industry": r["ind"],
                "size": r["sz"],
                "median_total_gpg_pct": r["mg"],
                "avg_total_gpg_pct": r["ag"],
                "pct_women": r["w"],
                "upper_quartile_pct_women": r["uq"],
            }
            for r in large_sorted_hi
        ],
        "large_employers_closest_to_parity": [
            {
                "employer_name": r["n"],
                "abn": r["abn"],
                "industry": r["ind"],
                "size": r["sz"],
                "median_total_gpg_pct": r["mg"],
                "pct_women": r["w"],
                "upper_quartile_pct_women": r["uq"],
            }
            for r in large_sorted_lo
        ],
        "austender_abn_overlap": {
            "note": "Strictly factual exact 11-digit ABN match between recent AusTender published contract notices and WGEA 2024-25 employer filings.",
            "matched_employer_count": len(austender_matches),
            "matched_total_contract_value_aud": round(sum(m["austender_value_aud"] for m in austender_matches), 2),
            "matched_median_gpg_pct": round(
                statistics.median([m["median_total_gpg_pct"] for m in austender_matches if m["median_total_gpg_pct"] is not None]),
                1,
            ) if austender_matches else None,
            "top_suppliers_by_value": austender_matches[:25],
        },
    }
    return wgea_summary, employers_dir


def parse_abs_awe() -> Dict[str, Any]:
    """Parse ABS Average Weekly Earnings (2024-2026) Sex x Sector."""
    path = CACHE_DIR / "abs_awe_2024_2026.csv"
    # Key: (measure_code, sector_code, time_period, sex_code) -> float
    data: Dict[Tuple[str, str, str, str], float] = {}
    periods = set()
    with path.open(newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            if not r["REGION: Region"].startswith("AUS"):
                continue
            if not r["INDUSTRY: Industry"].startswith("TOT"):
                continue
            if not r["ESTIMATE_TYPE: Estimate Type"].startswith("1"):
                continue
            # Prefer Seasonally Adjusted (20) if present, else Original (10)
            ts = r["TSEST: Adjustment Type"].split(":")[0].strip()
            if ts not in ("10", "20"):
                continue
            m = r["MEASURE: Measure"].split(":")[0].strip()
            sec = r["SECTOR: Sector"].split(":")[0].strip()
            sex = r["SEX: Sex"].split(":")[0].strip()
            tp = r["TIME_PERIOD: Time Period"].strip()
            val = to_float(r["OBS_VALUE"])
            if val is None:
                continue
            periods.add(tp)
            key = (m, sec, tp, sex)
            # Prefer Original (10) for consistent sector splits, or overwrite if Seasonally Adjusted only for total
            if ts == "10" or key not in data:
                data[key] = val

    sorted_periods = sorted(periods)
    latest = sorted_periods[-1]

    def snap(m: str, sec: str, tp: str) -> Dict[str, Any]:
        male = data.get((m, sec, tp, "1"))
        female = data.get((m, sec, tp, "2"))
        persons = data.get((m, sec, tp, "3"))
        return {
            "period": tp,
            "male_weekly_aud": r1(male),
            "female_weekly_aud": r1(female),
            "persons_weekly_aud": r1(persons),
            "gap_weekly_aud": r1(male - female) if (male and female) else None,
            "gap_pct": pct_gap(male, female),
        }

    trend = []
    for tp in sorted_periods:
        s = snap("3", "7", tp)
        if s["male_weekly_aud"] is not None:
            trend.append(s)

    return {
        "latest_period": latest,
        "full_time_adult_ordinary_time": snap("3", "7", latest),
        "full_time_adult_total": snap("2", "7", latest),
        "all_employees_total": snap("1", "7", latest),
        "by_sector_ft_ordinary_time": {
            "Private": snap("3", "1", latest),
            "Public": snap("3", "2", latest),
        },
        "trend_ft_ordinary_time": trend,
    }


def parse_ato_table15() -> Tuple[Dict[str, Any], Dict[str, Any], List[Dict[str, Any]]]:
    """Parse ATO Table 15A (6-digit ANZSCO Occupation x Sex)."""
    path = CACHE_DIR / "ato_ts24_t15.xlsx"
    grouped: Dict[str, Dict[str, Any]] = {}
    for rno, rv in iter_xlsx_rows(path, "Table 15A"):
        if rno < 3:
            continue
        ug = (rv.get("A") or "").strip()
        occ_raw = (rv.get("B") or "").strip()
        sex = (rv.get("C") or "").strip()
        if not occ_raw or occ_raw.startswith("0 ") or "blank" in occ_raw.lower() or "not stated" in occ_raw.lower():
            continue
        parts = occ_raw.split(" ", 1)
        code = parts[0].strip()
        name = parts[1].strip() if len(parts) > 1 else occ_raw
        rec = grouped.setdefault(code, {"c": code, "n": name, "ug": ug})
        ind = to_int(rv.get("D"))
        avg_tx = to_float(rv.get("E"))
        med_tx = to_float(rv.get("F"))
        med_sal = to_float(rv.get("H"))
        if sex == "Female":
            rec["f_n"] = ind
            rec["f_avg"] = to_int(avg_tx)
            rec["f_med"] = to_int(med_tx)
            rec["f_sal"] = to_int(med_sal)
        elif sex == "Male":
            rec["m_n"] = ind
            rec["m_avg"] = to_int(avg_tx)
            rec["m_med"] = to_int(med_tx)
            rec["m_sal"] = to_int(med_sal)
        elif sex == "Total":
            rec["tot"] = ind
            rec["avg"] = to_int(avg_tx)
            rec["med"] = to_int(med_tx)
            rec["sal"] = to_int(med_sal)

    directory: List[Dict[str, Any]] = []
    for rec in grouped.values():
        fn = rec.get("f_n") or 0
        mn = rec.get("m_n") or 0
        tot = rec.get("tot") or (fn + mn)
        if tot <= 0:
            continue
        rec["tot"] = tot
        rec["w_pct"] = round(fn / tot * 100.0, 1) if tot > 0 else None
        fm = rec.get("f_med")
        mm = rec.get("m_med")
        rec["gap_pct"] = pct_gap(mm, fm) if (mm and fm and mm > 0) else None
        rec["avg_gap_pct"] = pct_gap(rec.get("m_avg"), rec.get("f_avg"))
        directory.append(rec)

    directory.sort(key=lambda x: x["tot"], reverse=True)

    # Gender splits (occupations with >= 500 of EACH sex to avoid tiny-sample distortions)
    robust_gender = [
        r for r in directory
        if (r.get("f_n") or 0) >= 500 and (r.get("m_n") or 0) >= 500 and r.get("gap_pct") is not None
    ]
    top_male_leaning = sorted(robust_gender, key=lambda r: r["gap_pct"], reverse=True)[:15]
    top_female_leaning = sorted([r for r in robust_gender if r["gap_pct"] < 0], key=lambda r: r["gap_pct"])[:10]

    everyday_codes = [
        "111111",  # Chief executive officer
        "253111",  # General practitioner
        "271311",  # Solicitor
        "221111",  # Accountant (general)
        "261313",  # Software engineer
        "233211",  # Civil engineer
        "254499",  # Registered nurses nec
        "254418",  # Registered nurse (medical)
        "241213",  # Primary school teacher
        "241411",  # Secondary school teacher
        "341111",  # Electrician (general)
        "334111",  # Plumber (general)
        "331212",  # Carpenter
        "441312",  # Police officer
        "423111",  # Aged or disabled carer
        "421111",  # Child care worker
        "351311",  # Chef
        "733111",  # Truck driver (general)
        "621111",  # Sales assistant (general)
    ]
    by_code = {r["c"]: r for r in directory}
    everyday = []
    for code in everyday_codes:
        if code in by_code:
            everyday.append(by_code[code])

    def fmt_occ(r: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "anzsco_code": r["c"],
            "occupation": r["n"],
            "individuals": r["tot"],
            "female_share_pct": r["w_pct"],
            "median_taxable_aud": r.get("med"),
            "avg_taxable_aud": r.get("avg"),
            "male_median_taxable_aud": r.get("m_med"),
            "female_median_taxable_aud": r.get("f_med"),
            "median_gender_gap_pct": r.get("gap_pct"),
            "avg_gender_gap_pct": r.get("avg_gap_pct"),
        }

    # Pillar 3 occupation extremes (highest paid >= 100 individuals; lowest paid >= 500 individuals)
    highest_paid = sorted(
        [r for r in directory if r["tot"] >= 100 and (r.get("med") or 0) > 0],
        key=lambda r: r["med"],
        reverse=True,
    )[:15]
    lowest_paid = sorted(
        [r for r in directory if r["tot"] >= 500 and (r.get("med") or 0) > 0],
        key=lambda r: r["med"],
    )[:15]

    gender_out = {
        "financial_year": "2023-24",
        "total_occupations": len(directory),
        "occupations_with_500_each_sex": len(robust_gender),
        "top_male_leaning": [fmt_occ(r) for r in top_male_leaning],
        "top_female_leaning": [fmt_occ(r) for r in top_female_leaning],
        "everyday_occupations": [fmt_occ(r) for r in everyday],
    }
    class_extremes = {
        "financial_year": "2023-24",
        "highest_paid_occupations": [fmt_occ(r) for r in highest_paid],
        "lowest_paid_occupations": [fmt_occ(r) for r in lowest_paid],
    }
    return gender_out, class_extremes, directory


def parse_ato_table16() -> Dict[str, Any]:
    """Parse ATO Table 16A (counts/sums by Percentile x Sex) & 16B (medians/averages)."""
    path = CACHE_DIR / "ato_ts24_t16.xlsx"
    by_p: Dict[int, Dict[str, Any]] = {}
    for rno, rv in iter_xlsx_rows(path, "Table 16A"):
        if rno < 3:
            continue
        p = to_int(rv.get("A"))
        if p is None or not (1 <= p <= 100):
            continue
        rng = (rv.get("B") or "").strip()
        sex = (rv.get("D") or "").strip()
        ind = to_int(rv.get("E")) or 0
        taxable = to_float(rv.get("F")) or 0.0
        net_tax = to_float(rv.get("G")) or 0.0
        rec = by_p.setdefault(p, {"percentile": p, "range_label": rng, "m_n": 0, "f_n": 0, "m_tx": 0.0, "f_tx": 0.0, "tax": 0.0})
        if sex == "Male":
            rec["m_n"] += ind
            rec["m_tx"] += taxable
            rec["tax"] += net_tax
        elif sex == "Female":
            rec["f_n"] += ind
            rec["f_tx"] += taxable
            rec["tax"] += net_tax

    # Enrich medians from Table 16B
    med_16b: Dict[Tuple[int, str], int] = {}
    for rno, rv in iter_xlsx_rows(path, "Table 16B"):
        if rno < 3:
            continue
        p = to_int(rv.get("A"))
        sex = (rv.get("C") or "").strip()
        stat = (rv.get("D") or "").strip()
        tx = to_int(rv.get("E"))
        if p is not None and stat == "Median" and sex in ("Male", "Female") and tx is not None:
            med_16b[(p, sex)] = tx

    def sum_range(lo: int, hi: int) -> Tuple[int, int]:
        mn = sum(by_p[p]["m_n"] for p in range(lo, hi + 1) if p in by_p)
        fn = sum(by_p[p]["f_n"] for p in range(lo, hi + 1) if p in by_p)
        return mn, fn

    selected = [10, 20, 25, 50, 75, 80, 90, 95, 99, 100]
    rows_out = []
    for p in selected:
        r = by_p.get(p)
        if not r:
            continue
        tot = r["m_n"] + r["f_n"]
        rows_out.append({
            "percentile": p,
            "range_label": r["range_label"],
            "individuals": tot,
            "male_count": r["m_n"],
            "female_count": r["f_n"],
            "female_share_pct": round(r["f_n"] / tot * 100.0, 1) if tot > 0 else None,
            "male_median_taxable_aud": med_16b.get((p, "Male")),
            "female_median_taxable_aud": med_16b.get((p, "Female")),
            "all_avg_taxable_aud": int(round((r["m_tx"] + r["f_tx"]) / tot)) if tot > 0 else None,
            "all_avg_net_tax_aud": int(round(r["tax"] / tot)) if tot > 0 else None,
        })

    m1, f1 = sum_range(100, 100)
    m10, f10 = sum_range(91, 100)
    m20b, f20b = sum_range(1, 20)
    return {
        "financial_year": "2023-24",
        "top1_female_share_pct": round(f1 / (m1 + f1) * 100.0, 1) if (m1 + f1) else None,
        "top10_female_share_pct": round(f10 / (m10 + f10) * 100.0, 1) if (m10 + f10) else None,
        "bottom20_female_share_pct": round(f20b / (m20b + f20b) * 100.0, 1) if (m20b + f20b) else None,
        "selected_percentiles": rows_out,
    }


# ---------------------------------------------------------------------------
# PILLAR 2: FIRST NATIONS, MIGRANTS, BIRTHPLACE & LANGUAGE
# ---------------------------------------------------------------------------

def parse_ip_zip_row(z: zipfile.ZipFile, table_code: str) -> Dict[str, Dict[str, str]]:
    """Read a Census 2021 Indigenous Profile table CSV inside a DataPack ZIP, keyed by first col (geo code)."""
    matches = [n for n in z.namelist() if f"_{table_code}_" in n and n.endswith(".csv")]
    if not matches:
        return {}
    out: Dict[str, Dict[str, str]] = {}
    with z.open(matches[0]) as fh:
        rd = csv.DictReader(line.decode("utf-8", errors="replace") for line in fh)
        geo_col = rd.fieldnames[0]
        for row in rd:
            out[row[geo_col].strip()] = row
    return out


def compute_ip_metrics(
    i04: Dict[str, str],
    i08: Optional[Dict[str, str]],
    i13a: Dict[str, str],
    i13b: Dict[str, str],
    i19a: Dict[str, str],
    i01c: Dict[str, str],
) -> Dict[str, Any]:
    ind_p = to_int(i04.get("Me_p_in_wk_In_pe"))
    non_p = to_int(i04.get("Me_ps_in_wk_No_In_pe"))
    ind_h = to_int(i04.get("Me_hh_in_wk_Hh_In_pe"))
    non_h = to_int(i04.get("Me_hh_in_wk_No_Ot_hh"))

    # Home ownership (Owned outright + Owned with mortgage) / (Total - Tenure not stated)
    def tenure_pct(ow_o: str, ow_wm: str, r_tot: str, tt_ns: str, tot: str, src_a: Dict[str, str], src_b: Dict[str, str]) -> Tuple[Optional[float], Optional[float]]:
        a_o = to_float(src_a.get(ow_o)) or 0.0
        a_m = to_float(src_a.get(ow_wm)) or 0.0
        r_v = to_float(src_b.get(r_tot) if r_tot in src_b else src_a.get(r_tot)) or 0.0
        ns_v = to_float(src_b.get(tt_ns) if tt_ns in src_b else src_a.get(tt_ns)) or 0.0
        t_v = to_float(src_b.get(tot) if tot in src_b else src_a.get(tot)) or 0.0
        denom = t_v - ns_v
        if denom <= 0:
            return None, None
        return round((a_o + a_m) / denom * 100.0, 1), round(r_v / denom * 100.0, 1)

    ind_own, ind_rent = tenure_pct("Ow_o_Tot_HATSIP", "Ow_wm_Tot_HATSIP", "R_Tot_Tot_HATSIP", "TT_ns_Tot_HATSIP", "Tot_Tot_HATSIP", i13a, i13a)
    non_own, non_rent = tenure_pct("Ow_o_Tot_Oth_h", "Ow_wm_Tot_Oth_h", "R_Tot_Tot_Oth_h", "TT_ns_Tot_Oth_h", "Tot_Tot_Oth_h", i13a, i13b)

    # Year 12 attainment (persons 15+ stated highest year of school)
    def yr12_pct(suffix: str) -> Optional[float]:
        y12 = to_float(i01c.get(f"HYSC_Y12_e_{suffix}"))
        y11 = to_float(i01c.get(f"HYSC_Y11_e_{suffix}"))
        y10 = to_float(i01c.get(f"HYSC_Y10_e_{suffix}"))
        y9 = to_float(i01c.get(f"HYSC_Y9_e_{suffix}"))
        y8 = to_float(i01c.get(f"HYSC_Y8_bel_{suffix}"))
        dng = to_float(i01c.get(f"HYSC_Dng_to_sc_{suffix}"))
        vals = [v for v in (y12, y11, y10, y9, y8, dng) if v is not None]
        if y12 is None or not vals or sum(vals) <= 0:
            return None
        return round(y12 / sum(vals) * 100.0, 1)

    ind_y12 = yr12_pct("Ind_P")
    non_y12 = yr12_pct("No_In_P")

    out: Dict[str, Any] = {
        "indigenous_personal_weekly_aud": ind_p,
        "non_indigenous_personal_weekly_aud": non_p,
        "personal_gap_weekly_aud": (non_p - ind_p) if (non_p is not None and ind_p is not None) else None,
        "personal_gap_pct": pct_gap(non_p, ind_p),
        "indigenous_household_weekly_aud": ind_h,
        "non_indigenous_household_weekly_aud": non_h,
        "household_gap_pct": pct_gap(non_h, ind_h),
        "indigenous_employment_pct": r1(to_float(i19a.get("Pcent_Emp_to_pop_Ind_P"))),
        "non_indigenous_employment_pct": r1(to_float(i19a.get("Pcent_Emp_t_pop_NonInd_P"))),
        "indigenous_unemployment_pct": r1(to_float(i19a.get("Pcent_Unemploy_Indig_P"))),
        "non_indigenous_unemployment_pct": r1(to_float(i19a.get("Pcent_Unemploy_NonInd_P"))),
        "indigenous_lf_participation_pct": r1(to_float(i19a.get("Pcent_LF_part_Indig_P"))),
        "non_indigenous_lf_participation_pct": r1(to_float(i19a.get("Pcent_LF_part_No_Indig_P"))),
        "indigenous_home_ownership_pct": ind_own,
        "non_indigenous_home_ownership_pct": non_own,
        "indigenous_renting_pct": ind_rent,
        "non_indigenous_renting_pct": non_rent,
        "indigenous_year12_pct": ind_y12,
        "non_indigenous_year12_pct": non_y12,
        "indigenous_overcrowding_pct": r1(to_float(i04.get("P_d_n_x_b_Hh_w_In_p"))),
        "non_indigenous_overcrowding_pct": r1(to_float(i04.get("P_d_n_x_b_No_Oth_hh"))),
    }

    if i08:
        m_counts = {pfx: to_float(i08.get(f"{pfx}_M")) or 0.0 for pfx, _, _ in I08_BRACKETS}
        f_counts = {pfx: to_float(i08.get(f"{pfx}_F")) or 0.0 for pfx, _, _ in I08_BRACKETS}
        m_med = interpolate_median(m_counts, I08_BRACKETS)
        f_med = interpolate_median(f_counts, I08_BRACKETS)
        out["indigenous_male_personal_weekly_aud"] = m_med
        out["indigenous_female_personal_weekly_aud"] = f_med
        out["indigenous_within_gender_gap_pct"] = pct_gap(m_med, f_med)
    return out


def parse_first_nations() -> Dict[str, Any]:
    """Parse ABS Census 2021 Indigenous Profile (AUS, STE, IREG)."""
    with zipfile.ZipFile(CACHE_DIR / "ip_aus_2021.zip") as z:
        nat = compute_ip_metrics(
            parse_ip_zip_row(z, "I04")["AUS"],
            parse_ip_zip_row(z, "I08")["AUS"],
            parse_ip_zip_row(z, "I13A")["AUS"],
            parse_ip_zip_row(z, "I13B")["AUS"],
            parse_ip_zip_row(z, "I19A")["AUS"],
            parse_ip_zip_row(z, "I01C")["AUS"],
        )

    by_state: List[Dict[str, Any]] = []
    with zipfile.ZipFile(CACHE_DIR / "ip_ste_2021.zip") as z:
        s04 = parse_ip_zip_row(z, "I04")
        s08 = parse_ip_zip_row(z, "I08")
        s13a = parse_ip_zip_row(z, "I13A")
        s13b = parse_ip_zip_row(z, "I13B")
        s19a = parse_ip_zip_row(z, "I19A")
        s01c = parse_ip_zip_row(z, "I01C")
        for scode, sabbr in STATE_CODE_MAP.items():
            if scode in s04:
                m = compute_ip_metrics(s04[scode], s08.get(scode), s13a[scode], s13b[scode], s19a[scode], s01c[scode])
                by_state.append({"state": sabbr, **m})

    # IREG names from embedded metadata XLSX
    ireg_names: Dict[str, str] = {}
    with zipfile.ZipFile(CACHE_DIR / "ip_ireg_2021.zip") as z:
        meta_bytes = z.read("Metadata/2021Census_geog_desc_1st_2nd_3rd_release.xlsx")
        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tf:
            tf.write(meta_bytes)
            tmp_meta = Path(tf.name)
        try:
            for rno, rv in iter_xlsx_rows(tmp_meta, "2021_ASGS_Indigenous_Structures"):
                if rno >= 2 and rv.get("A") == "IREG":
                    ireg_names[rv["B"].strip()] = rv["D"].strip()
        finally:
            tmp_meta.unlink(missing_ok=True)

        r04 = parse_ip_zip_row(z, "I04")
        r13a = parse_ip_zip_row(z, "I13A")
        r13b = parse_ip_zip_row(z, "I13B")
        r19a = parse_ip_zip_row(z, "I19A")
        r01c = parse_ip_zip_row(z, "I01C")

        iregs: List[Dict[str, Any]] = []
        for code, row in r04.items():
            name = ireg_names.get(code, code)
            # Exclude administrative non-geographic codes (*94 No usual address, *97 Migratory, 901 Other Territories)
            if any(x in name.lower() for x in ("no usual address", "migratory", "outside australia")):
                continue
            digits = re.sub(r"\D", "", code)
            if not digits or digits.startswith("9"):
                continue
            state_abbr = STATE_CODE_MAP.get(digits[0], "")
            m = compute_ip_metrics(row, None, r13a.get(code, {}), r13b.get(code, {}), r19a.get(code, {}), r01c.get(code, {}))
            if m["indigenous_personal_weekly_aud"] is None or m["indigenous_personal_weekly_aud"] <= 0:
                continue
            iregs.append({
                "ireg_code": code,
                "name": name,
                "state": state_abbr,
                "indigenous_personal_weekly_aud": m["indigenous_personal_weekly_aud"],
                "non_indigenous_personal_weekly_aud": m["non_indigenous_personal_weekly_aud"],
                "personal_gap_pct": m["personal_gap_pct"],
                "indigenous_household_weekly_aud": m["indigenous_household_weekly_aud"],
                "non_indigenous_household_weekly_aud": m["non_indigenous_household_weekly_aud"],
                "indigenous_employment_pct": m["indigenous_employment_pct"],
                "indigenous_unemployment_pct": m["indigenous_unemployment_pct"],
                "indigenous_home_ownership_pct": m["indigenous_home_ownership_pct"],
                "indigenous_year12_pct": m["indigenous_year12_pct"],
            })

    iregs.sort(key=lambda x: x["indigenous_personal_weekly_aud"])
    return {
        "census_year": 2021,
        "national": nat,
        "by_state": by_state,
        "ireg_count": len(iregs),
        "by_ireg": iregs,
    }


def parse_abs_migrants() -> Dict[str, Any]:
    """Parse ABS Personal Income 2023-24 Tables 11 (Total) & 12 (Employee) for migrants."""
    t11_path = find_cache_file("abs_pi_Table_2011*.xlsx")
    t12_path = find_cache_file("abs_pi_Table_2012*.xlsx")

    def read_sheet(path: Path, sheet: str) -> Dict[Tuple[str, str, str], Dict[str, Any]]:
        out: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
        for rno, rv in iter_xlsx_rows(path, sheet):
            if rno < 6:
                continue
            if (rv.get("B") or "").strip() != "Australia":
                continue
            if (rv.get("D") or "").strip() != "Total":
                continue
            visa = (rv.get("C") or "").strip()
            app = (rv.get("E") or "").strip()
            sex = (rv.get("F") or "").strip()
            out[(visa, app, sex)] = {
                "earners_2023_24": to_int(rv.get("K")),
                "median_2019_20": to_int(rv.get("Q")),
                "median_2020_21": to_int(rv.get("R")),
                "median_2021_22": to_int(rv.get("S")),
                "median_2022_23": to_int(rv.get("T")),
                "median_2023_24": to_int(rv.get("U")),
                "mean_2023_24": to_int(rv.get("Z")),
            }
        return out

    t11 = read_sheet(t11_path, "Table 11")
    t12 = read_sheet(t12_path, "Table 12")
    t11_u5 = read_sheet(t11_path, "Table 11.1")
    t11_5_10 = read_sheet(t11_path, "Table 11.2")
    t11_o10 = read_sheet(t11_path, "Table 11.3")

    visas = [
        "Australian Citizen",
        "Permanent Skilled",
        "Permanent Family",
        "Permanent Humanitarian",
        "Temporary Skilled",
        "Temporary Graduate",
        "Temporary Student",
        "Temporary Working Holiday Maker",
        "NZ Citizen (subclass 444)",
        "Bridging visas",
        "Permanent",
        "Temporary",
    ]
    by_visa = []
    for v in visas:
        p = t11.get((v, "Total", "Persons"))
        if not p:
            continue
        m = t11.get((v, "Total", "Males"), {})
        f = t11.get((v, "Total", "Females"), {})
        emp = t12.get((v, "Total", "Persons"), {})
        by_visa.append({
            "visa_group": v,
            "earners_2023_24": p["earners_2023_24"],
            "median_total_income_2023_24": p["median_2023_24"],
            "mean_total_income_2023_24": p["mean_2023_24"],
            "median_employee_income_2023_24": emp.get("median_2023_24"),
            "male_median_2023_24": m.get("median_2023_24"),
            "female_median_2023_24": f.get("median_2023_24"),
            "gender_gap_pct": pct_gap(m.get("median_2023_24"), f.get("median_2023_24")),
            "median_trend": {
                "2019-20": p["median_2019_20"],
                "2020-21": p["median_2020_21"],
                "2021-22": p["median_2021_22"],
                "2022-23": p["median_2022_23"],
                "2023-24": p["median_2023_24"],
            },
        })

    by_applicant = []
    for v in ("Permanent Skilled", "Permanent Family", "Permanent Humanitarian", "Temporary Skilled", "Permanent", "Temporary"):
        pri = t11.get((v, "Primary", "Persons"))
        sec = t11.get((v, "Secondary", "Persons"))
        if pri and sec:
            by_applicant.append({
                "visa_group": v,
                "primary_earners": pri["earners_2023_24"],
                "primary_median_aud": pri["median_2023_24"],
                "secondary_earners": sec["earners_2023_24"],
                "secondary_median_aud": sec["median_2023_24"],
                "secondary_gap_pct": pct_gap(pri["median_2023_24"], sec["median_2023_24"]),
            })

    by_arrival = []
    for v in ("Permanent Skilled", "Permanent Family", "Permanent Humanitarian", "Permanent", "Temporary"):
        u5 = t11_u5.get((v, "Total", "Persons"), {})
        m510 = t11_5_10.get((v, "Total", "Persons"), {})
        o10 = t11_o10.get((v, "Total", "Persons"), {})
        if any(x.get("median_2023_24") for x in (u5, m510, o10)):
            by_arrival.append({
                "visa_group": v,
                "under_5_years_median_aud": u5.get("median_2023_24"),
                "years_5_to_10_median_aud": m510.get("median_2023_24"),
                "over_10_years_median_aud": o10.get("median_2023_24"),
                "under_5_years_earners": u5.get("earners_2023_24"),
                "years_5_to_10_earners": m510.get("earners_2023_24"),
                "over_10_years_earners": o10.get("earners_2023_24"),
            })

    return {
        "financial_year": "2023-24",
        "by_visa_stream": by_visa,
        "by_applicant_status": by_applicant,
        "by_years_since_arrival": by_arrival,
    }


# ---------------------------------------------------------------------------
# PILLAR 3: CAPITAL VS LABOUR, LANDLORDS, EDUCATION, CASUALS, INEQUALITY
# ---------------------------------------------------------------------------

def parse_ato_table3a_capital_vs_labour() -> Dict[str, Any]:
    """Parse ATO Table 3A: Salary/Wages vs Capital Income (CGT + Dividends/Franking + Interest + Net Rent)."""
    path = CACHE_DIR / "ato_ts24_t3.xlsx"

    def bucket_for_range(detail_range: str, tax_bracket: str) -> str:
        dl = detail_range.lower()
        if "1,000,001" in dl or "more than $1,000,000" in dl:
            return "$1,000,001+"
        if "500,001" in dl:
            return "$500,001–$1,000,000"
        if "250,001" in dl:
            return "$250,001–$500,000"
        if "180,001" in dl:
            return "$180,001–$250,000"
        tb = re.sub(r"^[a-z]+\.\s*", "", tax_bracket.strip())
        return tb.replace(" to ", "–")

    order = [
        "$18,200 or less",
        "$18,201–$45,000",
        "$45,001–$120,000",
        "$120,001–$180,000",
        "$180,001–$250,000",
        "$250,001–$500,000",
        "$500,001–$1,000,000",
        "$1,000,001+",
    ]
    agg: Dict[str, Dict[str, float]] = {}

    for rno, rv in iter_xlsx_rows(path, "Table 3A"):
        if rno < 3:
            continue
        sex = (rv.get("A") or "").strip()
        if sex not in ("Female", "Male"):
            continue
        dr = (rv.get("D") or "").strip()
        tb = (rv.get("E") or "").strip()
        if not dr and not tb:
            continue
        b = bucket_for_range(dr, tb)
        rec = agg.setdefault(
            b,
            {
                "individuals": 0.0,
                "taxable_income": 0.0,
                "total_income": 0.0,
                "net_tax": 0.0,
                "salary_wages": 0.0,
                "gross_interest": 0.0,
                "dividends_all": 0.0,
                "net_capital_gains": 0.0,
                "net_rent": 0.0,
            },
        )
        rec["individuals"] += to_float(rv.get("F")) or 0.0
        rec["taxable_income"] += to_float(rv.get("H")) or 0.0
        rec["net_tax"] += to_float(rv.get("R")) or 0.0
        rec["salary_wages"] += to_float(rv.get("V")) or 0.0
        rec["gross_interest"] += to_float(rv.get("AN")) or 0.0
        rec["dividends_all"] += (
            (to_float(rv.get("AP")) or 0.0)
            + (to_float(rv.get("AR")) or 0.0)
            + (to_float(rv.get("AT")) or 0.0)
        )
        rec["total_income"] += to_float(rv.get("AV")) or 0.0
        rec["net_capital_gains"] += to_float(rv.get("CR")) or 0.0
        rec["net_rent"] += to_float(rv.get("DR")) or 0.0

    brackets_out = []
    tot_all = defaultdict(float)
    for b in order:
        if b not in agg:
            continue
        r = agg[b]
        for k, v in r.items():
            tot_all[k] += v
        cap = r["net_capital_gains"] + r["dividends_all"] + r["gross_interest"] + r["net_rent"]
        ti = r["total_income"] if r["total_income"] > 0 else 1.0
        brackets_out.append({
            "bracket": b,
            "individuals": int(round(r["individuals"])),
            "total_income_bn_aud": round(r["total_income"] / 1e9, 2),
            "salary_wages_bn_aud": round(r["salary_wages"] / 1e9, 2),
            "salary_share_pct": round(r["salary_wages"] / ti * 100.0, 1),
            "capital_income_bn_aud": round(cap / 1e9, 2),
            "capital_share_pct": round(cap / ti * 100.0, 1),
            "net_capital_gains_bn_aud": round(r["net_capital_gains"] / 1e9, 2),
            "dividends_incl_franking_bn_aud": round(r["dividends_all"] / 1e9, 2),
            "gross_interest_bn_aud": round(r["gross_interest"] / 1e9, 2),
            "net_rent_bn_aud": round(r["net_rent"] / 1e9, 2),
            "effective_tax_rate_pct": round(r["net_tax"] / r["taxable_income"] * 100.0, 1) if r["taxable_income"] > 0 else 0.0,
        })

    tot_cap = tot_all["net_capital_gains"] + tot_all["dividends_all"] + tot_all["gross_interest"] + tot_all["net_rent"]
    tot_ti = tot_all["total_income"] if tot_all["total_income"] > 0 else 1.0
    return {
        "financial_year": "2023-24",
        "definition": "Capital income = Net capital gains + Dividends (unfranked, franked & franking credits) + Gross interest + Net rent, as a % of ATO Total Income.",
        "all_individuals_total": {
            "individuals": int(round(tot_all["individuals"])),
            "total_income_bn_aud": round(tot_all["total_income"] / 1e9, 2),
            "salary_share_pct": round(tot_all["salary_wages"] / tot_ti * 100.0, 1),
            "capital_share_pct": round(tot_cap / tot_ti * 100.0, 1),
            "net_capital_gains_bn_aud": round(tot_all["net_capital_gains"] / 1e9, 2),
            "dividends_incl_franking_bn_aud": round(tot_all["dividends_all"] / 1e9, 2),
            "gross_interest_bn_aud": round(tot_all["gross_interest"] / 1e9, 2),
            "net_rent_bn_aud": round(tot_all["net_rent"] / 1e9, 2),
        },
        "by_bracket": brackets_out,
    }


def parse_ato_table27a_landlords() -> Dict[str, Any]:
    """Parse ATO Table 27A: Property interest concentration & negative gearing (1999-00 to 2023-24)."""
    path = CACHE_DIR / "ato_ts24_t27.xlsx"
    by_yr: Dict[str, Dict[str, Dict[str, Any]]] = defaultdict(lambda: defaultdict(dict))
    for rno, rv in iter_xlsx_rows(path, "Table 27A"):
        if rno < 3:
            continue
        yr = (rv.get("A") or "").strip().replace("–", "-")
        prop = (rv.get("B") or "").strip()
        outcome = (rv.get("C") or "").strip()
        ind = to_int(rv.get("D"))
        props = to_int(rv.get("E"))
        net_rent = to_float(rv.get("F"))
        if not yr or not prop or ind is None:
            continue
        key = "loss" if "loss" in outcome.lower() else "profit"
        by_yr[yr][prop][key] = {"individuals": ind, "properties": props, "net_rent_aud": net_rent}

    latest_yr = "2023-24"
    tier_order = [
        "1 interest",
        "2 interests",
        "3 interests",
        "4 interests",
        "5 interests",
        "6 interests",
        "7 interests",
        "8 interests",
        "9 interests",
        "10 or more interests",
    ]
    tiers_out = []
    tot_ind = 0
    tot_props = 0
    tot_loss_ind = 0
    tot_loss_aud = 0.0
    tot_prof_aud = 0.0

    for t in tier_order:
        d = by_yr[latest_yr].get(t, {})
        li = (d.get("loss") or {}).get("individuals") or 0
        pi = (d.get("profit") or {}).get("individuals") or 0
        lp = (d.get("loss") or {}).get("properties") or 0
        pp = (d.get("profit") or {}).get("properties") or 0
        la = (d.get("loss") or {}).get("net_rent_aud") or 0.0
        pa = (d.get("profit") or {}).get("net_rent_aud") or 0.0
        ti = li + pi
        tp = lp + pp
        tot_ind += ti
        tot_props += tp
        tot_loss_ind += li
        tot_loss_aud += la
        tot_prof_aud += pa
        tiers_out.append({
            "property_tier": t,
            "individuals": ti,
            "properties": tp,
            "negatively_geared_individuals": li,
            "negatively_geared_pct": round(li / ti * 100.0, 1) if ti else None,
            "net_rent_loss_bn_aud": round(la / 1e9, 2),
            "net_rent_profit_bn_aud": round(pa / 1e9, 2),
            "overall_net_rent_bn_aud": round((la + pa) / 1e9, 2),
        })

    for row in tiers_out:
        row["share_of_landlords_pct"] = round(row["individuals"] / tot_ind * 100.0, 2) if tot_ind else None
        row["share_of_properties_pct"] = round(row["properties"] / tot_props * 100.0, 2) if tot_props else None

    six_plus_tiers = [r for r in tiers_out if r["property_tier"] in ("6 interests", "7 interests", "8 interests", "9 interests", "10 or more interests")]
    six_plus_ind = sum(r["individuals"] for r in six_plus_tiers)
    six_plus_props = sum(r["properties"] for r in six_plus_tiers)

    trend = []
    six_plus_keys = {"6 or more interests", "6 interests", "7 interests", "8 interests", "9 interests", "10 or more interests"}
    for yr in ("2003-04", "2008-09", "2013-14", "2018-19", "2020-21", "2021-22", "2022-23", "2023-24"):
        if yr not in by_yr:
            continue
        yi = sum((v.get("loss", {}).get("individuals") or 0) + (v.get("profit", {}).get("individuals") or 0) for v in by_yr[yr].values())
        yl = sum((v.get("loss", {}).get("individuals") or 0) for v in by_yr[yr].values())
        six_i = sum(
            (v.get("loss", {}).get("individuals") or 0) + (v.get("profit", {}).get("individuals") or 0)
            for k, v in by_yr[yr].items()
            if k in six_plus_keys
        )
        trend.append({
            "financial_year": yr,
            "total_landlords": yi,
            "negatively_geared_individuals": yl,
            "negatively_geared_pct": round(yl / yi * 100.0, 1) if yi else None,
            "six_plus_landlords": six_i,
        })

    return {
        "financial_year": latest_yr,
        "total_landlords": tot_ind,
        "total_property_interests": tot_props,
        "negatively_geared_individuals": tot_loss_ind,
        "negatively_geared_pct": round(tot_loss_ind / tot_ind * 100.0, 1) if tot_ind else None,
        "total_net_rent_loss_bn_aud": round(tot_loss_aud / 1e9, 2),
        "total_net_rent_profit_bn_aud": round(tot_prof_aud / 1e9, 2),
        "six_or_more_summary": {
            "individuals": six_plus_ind,
            "properties": six_plus_props,
            "share_of_landlords_pct": round(six_plus_ind / tot_ind * 100.0, 2) if tot_ind else None,
            "share_of_properties_pct": round(six_plus_props / tot_props * 100.0, 2) if tot_props else None,
        },
        "by_property_tier": tiers_out,
        "historical_trend": trend,
    }


def parse_abs_employee_earnings_aug2025() -> Dict[str, Any]:
    """Parse ABS 6337.0 Employee Earnings, August 2025 (Table 02 & Table 06)."""
    # Table 02: Permanent vs Casual & FT vs PT
    t02_path = CACHE_DIR / "63370_Table02.xlsx"
    emp_type: Dict[str, Dict[str, Any]] = {}
    for rno, rv in iter_xlsx_rows(t02_path, "Data 2"):
        if rno < 9:
            continue
        if (rv.get("A") or "").strip() != "Aug-25":
            continue
        if (rv.get("C") or "").strip() != "Australia":
            continue
        if (rv.get("E") or "").strip() != "Whether had paid leave entitlements":
            continue
        param = (rv.get("B") or "").strip()
        sex = (rv.get("D") or "").strip()
        cat = (rv.get("F") or "").strip()
        key = f"{cat}|{sex}"
        rec = emp_type.setdefault(key, {"category": cat, "sex": sex})
        if param == "Median weekly earnings":
            rec["ft_weekly_aud"] = r1(to_float(rv.get("G")))
            rec["pt_weekly_aud"] = r1(to_float(rv.get("I")))
            rec["all_weekly_aud"] = r1(to_float(rv.get("O")))
        elif param == "Median hourly earnings":
            rec["ft_hourly_aud"] = r2(to_float(rv.get("G")))
            rec["pt_hourly_aud"] = r2(to_float(rv.get("I")))
            rec["all_hourly_aud"] = r2(to_float(rv.get("O")))
        elif param == "Employees":
            rec["ft_employees_k"] = r1(to_float(rv.get("G")))
            rec["pt_employees_k"] = r1(to_float(rv.get("I")))
            rec["all_employees_k"] = r1(to_float(rv.get("O")))

    perm_p = emp_type.get("With paid leave entitlements|Persons", {})
    cas_p = emp_type.get("Without paid leave entitlements|Persons", {})
    tot_emp_k = (perm_p.get("all_employees_k") or 0.0) + (cas_p.get("all_employees_k") or 0.0)

    # Table 06: Education pay ladder (Total employees, Persons/Males/Females)
    t06_path = CACHE_DIR / "63370_Table06.xlsx"
    qual_cols = [
        ("Postgraduate Degree", "H"),
        ("Graduate Diploma or Certificate", "J"),
        ("Bachelor Degree", "L"),
        ("Advanced Diploma or Diploma", "P"),
        ("Certificate III or IV", "R"),
        ("Without non-school qualification", "X"),
        ("All employees", "Z"),
    ]
    edu_raw: Dict[Tuple[str, str, str], Dict[str, Optional[float]]] = {}
    for rno, rv in iter_xlsx_rows(t06_path, "Data 6"):
        if rno < 10:
            continue
        if (rv.get("A") or "").strip() != "Aug-25":
            continue
        if (rv.get("C") or "").strip() != "Australia":
            continue
        if (rv.get("F") or "").strip() != "Total" or (rv.get("G") or "").strip() != "Total":
            continue
        leave = (rv.get("D") or "").strip()
        if leave != "Total employees":
            continue
        param = (rv.get("B") or "").strip()
        sex = (rv.get("E") or "").strip()
        edu_raw[(param, sex, leave)] = {label: to_float(rv.get(col)) for label, col in qual_cols}

    no_nsq_wk = edu_raw.get(("Median weekly earnings", "Persons", "Total employees"), {}).get("Without non-school qualification")
    edu_ladder = []
    for label, _ in qual_cols:
        p_wk = edu_raw.get(("Median weekly earnings", "Persons", "Total employees"), {}).get(label)
        m_wk = edu_raw.get(("Median weekly earnings", "Males", "Total employees"), {}).get(label)
        f_wk = edu_raw.get(("Median weekly earnings", "Females", "Total employees"), {}).get(label)
        p_hr = edu_raw.get(("Median hourly earnings", "Persons", "Total employees"), {}).get(label)
        m_hr = edu_raw.get(("Median hourly earnings", "Males", "Total employees"), {}).get(label)
        f_hr = edu_raw.get(("Median hourly earnings", "Females", "Total employees"), {}).get(label)
        emp_k = edu_raw.get(("Employees", "Persons", "Total employees"), {}).get(label)
        prem = round((p_wk - no_nsq_wk) / no_nsq_wk * 100.0, 1) if (p_wk and no_nsq_wk and label != "Without non-school qualification") else 0.0
        edu_ladder.append({
            "qualification": label,
            "employees_k": r1(emp_k),
            "persons_weekly_aud": r1(p_wk),
            "male_weekly_aud": r1(m_wk),
            "female_weekly_aud": r1(f_wk),
            "weekly_gender_gap_pct": pct_gap(m_wk, f_wk),
            "persons_hourly_aud": r2(p_hr),
            "male_hourly_aud": r2(m_hr),
            "female_hourly_aud": r2(f_hr),
            "hourly_gender_gap_pct": pct_gap(m_hr, f_hr),
            "weekly_premium_vs_no_nsq_pct": prem if label != "All employees" else None,
        })

    return {
        "survey_month": "August 2025",
        "casual_share_of_employees_pct": round((cas_p.get("all_employees_k") or 0.0) / tot_emp_k * 100.0, 1) if tot_emp_k else None,
        "permanent_vs_casual_weekly_gap_pct": pct_gap(perm_p.get("all_weekly_aud"), cas_p.get("all_weekly_aud")),
        "permanent_vs_casual_hourly_gap_pct": pct_gap(perm_p.get("all_hourly_aud"), cas_p.get("all_hourly_aud")),
        "employment_type": [
            emp_type[k]
            for k in (
                "With paid leave entitlements|Persons",
                "With paid leave entitlements|Males",
                "With paid leave entitlements|Females",
                "Without paid leave entitlements|Persons",
                "Without paid leave entitlements|Males",
                "Without paid leave entitlements|Females",
            )
            if k in emp_type
        ],
        "education_ladder": edu_ladder,
    }


def parse_abs_personal_income_inequality(
    sa2_weights: Dict[str, Dict[str, float]],
    div_keys: List[str],
) -> Tuple[Dict[str, Any], Dict[str, Dict[str, Any]]]:
    """Parse ABS Personal Income 2023-24 Table 3.4 (Gini, Top 1/10%, P80/P20) & Table 7.4 (Investment income)."""
    t34_path = find_cache_file("abs_pi_Table_203*.xlsx")
    t74_path = find_cache_file("abs_pi_Table_207*.xlsx")

    sa2_t34: Dict[str, Dict[str, Any]] = {}
    nat_t34: Dict[str, Any] = {}
    states_t34: Dict[str, Dict[str, Any]] = {}

    for rno, rv in iter_xlsx_rows(t34_path, "Table 3.4"):
        if rno < 6:
            continue
        code = (rv.get("A") or "").strip()
        if not code:
            continue
        rec = {
            "earners": to_int(rv.get("C")),
            "sum_aud": to_float(rv.get("E")),
            "median_aud": to_int(rv.get("F")),
            "mean_aud": to_int(rv.get("G")),
            "p80_p20": to_float(rv.get("H")),
            "gini": to_float(rv.get("L")),
            "top1_pct": to_float(rv.get("M")),
            "top5_pct": to_float(rv.get("N")),
            "top10_pct": to_float(rv.get("O")),
        }
        if code == "Australia":
            nat_t34 = rec
        elif code in STATE_NAME_TO_ABBR:
            states_t34[STATE_NAME_TO_ABBR[code]] = rec
        elif re.fullmatch(r"\d{9}", code):
            sa2_t34[code] = rec

    sa2_t74: Dict[str, Dict[str, Any]] = {}
    nat_t74: Dict[str, Any] = {}
    states_t74: Dict[str, Dict[str, Any]] = {}

    for rno, rv in iter_xlsx_rows(t74_path, "Table 7.4"):
        if rno < 6:
            continue
        code = (rv.get("A") or "").strip()
        if not code:
            continue
        rec = {
            "inv_earners": to_int(rv.get("G")),
            "inv_sum_aud": to_float(rv.get("Q")),
            "inv_median_aud": to_int(rv.get("V")),
            "inv_mean_aud": to_int(rv.get("AA")),
            "inv_main_source_pct": to_float(rv.get("AF")),
        }
        if code == "Australia":
            nat_t74 = rec
        elif code in STATE_NAME_TO_ABBR:
            states_t74[STATE_NAME_TO_ABBR[code]] = rec
        elif re.fullmatch(r"\d{9}", code):
            sa2_t74[code] = rec

    # Weight SA2s -> 150 divisions using sa2_to_ced2025_weights.json
    div_acc: Dict[str, Dict[str, float]] = {
        k: defaultdict(float) for k in div_keys
    }
    for sa2, wmap in sa2_weights.items():
        r34 = sa2_t34.get(sa2)
        r74 = sa2_t74.get(sa2)
        if not r34 or not r34.get("earners"):
            continue
        earners = float(r34["earners"])
        for dk, w in wmap.items():
            if dk not in div_acc or w <= 0:
                continue
            ew = earners * w
            a = div_acc[dk]
            a["earners"] += ew
            if r34.get("sum_aud") is not None:
                a["total_sum"] += r34["sum_aud"] * w
            if r34.get("gini") is not None:
                a["gini_num"] += r34["gini"] * ew
                a["gini_den"] += ew
            if r34.get("top10_pct") is not None:
                a["top10_num"] += r34["top10_pct"] * ew
                a["top10_den"] += ew
            if r34.get("top1_pct") is not None:
                a["top1_num"] += r34["top1_pct"] * ew
                a["top1_den"] += ew
            if r34.get("p80_p20") is not None:
                a["p80_num"] += r34["p80_p20"] * ew
                a["p80_den"] += ew
            if r34.get("median_aud") is not None:
                a["med_num"] += r34["median_aud"] * ew
                a["med_den"] += ew
            if r74 and r74.get("inv_sum_aud") is not None:
                a["inv_sum"] += r74["inv_sum_aud"] * w
                a["inv_sum_base"] += (r34.get("sum_aud") or 0.0) * w
                a["inv_earners_base"] += ew

    div_ineq: Dict[str, Dict[str, Any]] = {}
    for dk in div_keys:
        a = div_acc[dk]
        cap_share = round(a["inv_sum"] / a["inv_sum_base"] * 100.0, 2) if a["inv_sum_base"] > 0 else None
        div_ineq[dk] = {
            "income_gini_2024": r3(a["gini_num"] / a["gini_den"]) if a["gini_den"] > 0 else None,
            "top10_income_share_pct": r1(a["top10_num"] / a["top10_den"]) if a["top10_den"] > 0 else None,
            "top1_income_share_pct": r1(a["top1_num"] / a["top1_den"]) if a["top1_den"] > 0 else None,
            "p80_p20_ratio": r2(a["p80_num"] / a["p80_den"]) if a["p80_den"] > 0 else None,
            "median_total_income_2024": int(round(a["med_num"] / a["med_den"])) if a["med_den"] > 0 else None,
            "mean_total_income_2024": int(round(a["total_sum"] / a["earners"])) if a["earners"] > 0 else None,
            "capital_income_share_pct": cap_share,
            "investment_income_per_earner_2024": int(round(a["inv_sum"] / a["inv_earners_base"])) if a["inv_earners_base"] > 0 else None,
        }

    nat_cap = round(nat_t74["inv_sum_aud"] / nat_t34["sum_aud"] * 100.0, 2) if (nat_t74.get("inv_sum_aud") and nat_t34.get("sum_aud")) else None
    summary = {
        "financial_year": "2023-24",
        "national": {
            "earners": nat_t34["earners"],
            "total_income_bn_aud": round(nat_t34["sum_aud"] / 1e9, 2),
            "median_total_income_aud": nat_t34["median_aud"],
            "mean_total_income_aud": nat_t34["mean_aud"],
            "gini": r3(nat_t34["gini"]),
            "p80_p20_ratio": r2(nat_t34["p80_p20"]),
            "top1_income_share_pct": r1(nat_t34["top1_pct"]),
            "top5_income_share_pct": r1(nat_t34["top5_pct"]),
            "top10_income_share_pct": r1(nat_t34["top10_pct"]),
            "investment_income_bn_aud": round(nat_t74["inv_sum_aud"] / 1e9, 2),
            "capital_income_share_pct": nat_cap,
            "investment_main_source_pct": r1(nat_t74["inv_main_source_pct"]),
        },
        "by_state": [
            {
                "state": st,
                "earners": states_t34[st]["earners"],
                "median_total_income_aud": states_t34[st]["median_aud"],
                "mean_total_income_aud": states_t34[st]["mean_aud"],
                "gini": r3(states_t34[st]["gini"]),
                "p80_p20_ratio": r2(states_t34[st]["p80_p20"]),
                "top1_income_share_pct": r1(states_t34[st]["top1_pct"]),
                "top10_income_share_pct": r1(states_t34[st]["top10_pct"]),
                "capital_income_share_pct": round(states_t74[st]["inv_sum_aud"] / states_t34[st]["sum_aud"] * 100.0, 2),
            }
            for st in ("NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT")
            if st in states_t34 and st in states_t74
        ],
    }
    return summary, div_ineq


# ---------------------------------------------------------------------------
# ELECTORATE CENSUS 2021 (C21_G17, C21_G09, C21_G13) + BULLWINKEL SA2s
# ---------------------------------------------------------------------------

def parse_electorate_census(
    ced_to_key: Dict[str, str],
    name_to_key: Dict[str, str],
    sa2_weights: Dict[str, Dict[str, float]],
) -> Dict[str, Dict[str, Any]]:
    """Compute gender income gap, overseas-born %, non-English home %, and low-English % for 150/150 divisions."""
    out: Dict[str, Dict[str, Any]] = defaultdict(dict)

    def resolve_ced(region_str: str) -> Optional[str]:
        """Match 2021 Census CED rows strictly by normalized division name (2024-25 redistributions renumbered CED codes)."""
        parts = region_str.split(":", 1)
        if len(parts) > 1:
            norm = re.sub(r"[^a-z0-9]", "", parts[1].lower())
            if norm in name_to_key:
                return name_to_key[norm]
        return None

    # 1. C21_G17_CED (Personal weekly income x Sex)
    g17_counts: Dict[str, Dict[str, Dict[str, float]]] = defaultdict(lambda: {"1": defaultdict(float), "2": defaultdict(float)})
    with (CACHE_DIR / "c21_g17_ced.csv").open(newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            dk = resolve_ced(r["REGION: Region"])
            if not dk:
                continue
            sex = r["SEXP: Sex"].split(":")[0].strip()
            inc = r["INCP: Total personal income (weekly)"].split(":")[0].strip()
            val = to_float(r["OBS_VALUE"])
            if sex in ("1", "2") and val is not None:
                g17_counts[dk][sex][inc] += val

    # Bullwinkel WA via overlapping SA2s
    with (CACHE_DIR / "c21_g17_bullwinkel_sa2.csv").open(newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            sa2 = r["REGION: Region"].split(":")[0].strip()
            w = (sa2_weights.get(sa2) or {}).get("bullwinkel", 0.0)
            if w <= 0:
                continue
            sex = r["SEXP: Sex"].split(":")[0].strip()
            inc = r["INCP: Total personal income (weekly)"].split(":")[0].strip()
            val = to_float(r["OBS_VALUE"])
            if sex in ("1", "2") and val is not None:
                g17_counts["bullwinkel"][sex][inc] += val * w

    for dk, sexes in g17_counts.items():
        m_med = interpolate_median(sexes["1"], INCP_BRACKETS)
        f_med = interpolate_median(sexes["2"], INCP_BRACKETS)
        out[dk]["male_median_weekly_aud"] = m_med
        out[dk]["female_median_weekly_aud"] = f_med
        out[dk]["gender_income_gap_weekly_aud"] = r1(m_med - f_med) if (m_med is not None and f_med is not None) else None
        out[dk]["gender_income_gap_pct"] = pct_gap(m_med, f_med)

    # 2. C21_G09_CED (Country of birth -> overseas_born_pct)
    g09_counts: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
    with (CACHE_DIR / "c21_g09_ced.csv").open(newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            dk = resolve_ced(r["REGION: Region"])
            if not dk:
                continue
            bpl = r["BPLP: Country of birth of person"].split(":")[0].strip()
            val = to_float(r["OBS_VALUE"])
            if val is not None and bpl in ("11", "_T", "_N"):
                g09_counts[dk][bpl] += val

    with (CACHE_DIR / "c21_g09_bullwinkel_sa2.csv").open(newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            sa2 = r["REGION: Region"].split(":")[0].strip()
            w = (sa2_weights.get(sa2) or {}).get("bullwinkel", 0.0)
            if w <= 0:
                continue
            bpl = r["BPLP: Country of birth of person"].split(":")[0].strip()
            val = to_float(r["OBS_VALUE"])
            if val is not None and bpl in ("11", "_T", "_N"):
                g09_counts["bullwinkel"][bpl] += val * w

    for dk, c in g09_counts.items():
        stated = c.get("_T", 0.0) - c.get("_N", 0.0)
        aus = c.get("11", 0.0)
        if stated > 0:
            out[dk]["overseas_born_pct"] = round(max(0.0, stated - aus) / stated * 100.0, 1)

    # 3. C21_G13_CED (Language & English proficiency -> non_english_home_pct & low_english_pct)
    g13_counts: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
    with (CACHE_DIR / "c21_g13_ced.csv").open(newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            if not r["LANP: Language used at home"].startswith("_T"):
                continue
            dk = resolve_ced(r["REGION: Region"])
            if not dk:
                continue
            eng = r["ENGLP: Proficiency in spoken English"].split(":")[0].strip()
            val = to_float(r["OBS_VALUE"])
            if val is not None and eng in ("1", "2", "3", "4", "_N", "_T"):
                g13_counts[dk][eng] += val

    with (CACHE_DIR / "c21_g13_bullwinkel_sa2.csv").open(newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            if not r["LANP: Language used at home"].startswith("_T"):
                continue
            sa2 = r["REGION: Region"].split(":")[0].strip()
            w = (sa2_weights.get(sa2) or {}).get("bullwinkel", 0.0)
            if w <= 0:
                continue
            eng = r["ENGLP: Proficiency in spoken English"].split(":")[0].strip()
            val = to_float(r["OBS_VALUE"])
            if val is not None and eng in ("1", "2", "3", "4", "_N", "_T"):
                g13_counts["bullwinkel"][eng] += val * w

    for dk, c in g13_counts.items():
        stated = c.get("_T", 0.0) - c.get("_N", 0.0)
        if stated > 0:
            out[dk]["non_english_home_pct"] = round(c.get("4", 0.0) / stated * 100.0, 1)
            out[dk]["low_english_pct"] = round(c.get("3", 0.0) / stated * 100.0, 2)

    return out


def load_seifa_by_division(div_keys: List[str]) -> Dict[str, Dict[str, Any]]:
    mw = json.loads(MOBILITY_WAITS_PATH.read_text(encoding="utf-8"))
    by_dk = mw.get("by_division_key") or {}
    out: Dict[str, Dict[str, Any]] = {}
    for dk in div_keys:
        s = (by_dk.get(dk) or {}).get("seifa") or {}
        out[dk] = {
            "seifa_irsad_score": r1(to_float(s.get("irsad_score"))),
            "seifa_irsad_decile": to_int(s.get("irsad_decile")),
        }
    return out


def top_bottom(by_div: Dict[str, Dict[str, Any]], field: str, n: int = 10) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    items = [
        {"division_key": k, "name": v["name"], "state": v["state"], field: v[field]}
        for k, v in by_div.items()
        if v.get(field) is not None
    ]
    hi = sorted(items, key=lambda x: x[field], reverse=True)[:n]
    lo = sorted(items, key=lambda x: x[field])[:n]
    return hi, lo


def main() -> None:
    print("Loading canonical 150 divisions & SA2->CED2025 weights...")
    divisions, ced_to_key, name_to_key = load_divisions()
    div_keys = sorted(divisions.keys())
    sa2_weights = json.loads(SA2_WEIGHTS_PATH.read_text(encoding="utf-8"))["weights"]

    print("Parsing Pillar 1: WGEA 2024-25 + AusTender ABN cross-reference...")
    austender_abns = parse_austender_abns()
    wgea_summary, wgea_directory = parse_wgea(austender_abns)

    print("Parsing Pillar 1: ABS AWE 2024-2026...")
    abs_awe = parse_abs_awe()

    print("Parsing Pillar 1 & 3: ATO Taxation Statistics 2023-24 Table 15A (Occupations) & Table 16 (Percentiles)...")
    ato_occ_gender, ato_occ_extremes, ato_occ_directory = parse_ato_table15()
    ato_percentiles = parse_ato_table16()

    print("Parsing Pillar 2: ABS Census 2021 Indigenous Profile (AUS, STE, IREG)...")
    first_nations = parse_first_nations()

    print("Parsing Pillar 2: ABS Personal Income 2023-24 Tables 11 & 12 (Migrants)...")
    migrants = parse_abs_migrants()

    print("Parsing Pillar 3: ATO Table 3A (Capital vs Labour) & Table 27A (Landlords)...")
    capital_vs_labour = parse_ato_table3a_capital_vs_labour()
    landlords = parse_ato_table27a_landlords()

    print("Parsing Pillar 3: ABS Employee Earnings Aug 2025 (Education & Casualisation)...")
    edu_casual = parse_abs_employee_earnings_aug2025()

    print("Parsing Pillar 3: ABS Personal Income 2023-24 Tables 3.4 & 7.4 (SA2 -> 150 divisions)...")
    ineq_summary, div_ineq = parse_abs_personal_income_inequality(sa2_weights, div_keys)

    print("Parsing Electorate Census 2021 (C21_G17, C21_G09, C21_G13 + Bullwinkel SA2s) & SEIFA...")
    div_census = parse_electorate_census(ced_to_key, name_to_key, sa2_weights)
    div_seifa = load_seifa_by_division(div_keys)

    # Assemble 150/150 by_division_key
    by_division_key: Dict[str, Dict[str, Any]] = {}
    required_fields = (
        "gender_income_gap_pct",
        "income_gini_2024",
        "capital_income_share_pct",
        "seifa_irsad_score",
        "overseas_born_pct",
        "low_english_pct",
    )
    for dk in div_keys:
        row = {
            "name": divisions[dk]["name"],
            "state": divisions[dk]["state"],
            "ced_code": divisions[dk]["ced_code"],
            **div_census.get(dk, {}),
            **div_ineq.get(dk, {}),
            **div_seifa.get(dk, {}),
        }
        for f in required_fields:
            if row.get(f) is None or (isinstance(row[f], float) and math.isnan(row[f])):
                raise ValueError(f"Missing/NaN required field '{f}' for division '{dk}': {row}")
        by_division_key[dk] = row

    assert len(by_division_key) == 150, f"Expected 150 divisions, got {len(by_division_key)}"

    hi_gpg, lo_gpg = top_bottom(by_division_key, "gender_income_gap_pct", 10)
    hi_ob, lo_ob = top_bottom(by_division_key, "overseas_born_pct", 10)
    hi_le, lo_le = top_bottom(by_division_key, "low_english_pct", 10)
    hi_gini, lo_gini = top_bottom(by_division_key, "income_gini_2024", 10)
    hi_cap, lo_cap = top_bottom(by_division_key, "capital_income_share_pct", 10)
    hi_seifa, lo_seifa = top_bottom(by_division_key, "seifa_irsad_score", 10)

    # Headline summary metrics across all 3 pillars
    ft_awe = abs_awe["full_time_adult_ordinary_time"]
    fn_nat = first_nations["national"]
    top_cap_b = capital_vs_labour["by_bracket"][-1]
    mid_cap_b = next((b for b in capital_vs_labour["by_bracket"] if b["bracket"] == "$45,001–$120,000"), {})
    edu_pg = next((e for e in edu_casual["education_ladder"] if e["qualification"] == "Postgraduate Degree"), {})
    edu_no = next((e for e in edu_casual["education_ladder"] if e["qualification"] == "Without non-school qualification"), {})
    mig_hum = next((m for m in migrants["by_visa_stream"] if m["visa_group"] == "Permanent Humanitarian"), {})
    mig_skl = next((m for m in migrants["by_visa_stream"] if m["visa_group"] == "Permanent Skilled"), {})

    sources = [
        {
            "id": "wgea_2024_25",
            "publisher": "Workplace Gender Equality Agency (WGEA)",
            "title": "Employer Gender Pay Gaps 2024-25 (Private & Commonwealth Public Sector)",
            "period": "2024-25",
            "licence": "CC BY 4.0",
            "url": "https://www.wgea.gov.au/data-statistics/data-explorer",
        },
        {
            "id": "abs_awe_2026",
            "publisher": "Australian Bureau of Statistics (ABS)",
            "title": "Average Weekly Earnings, Australia (AWE SDMX)",
            "period": abs_awe["latest_period"],
            "licence": "CC BY 4.0",
            "url": "https://www.abs.gov.au/statistics/labour/earnings-and-working-conditions/average-weekly-earnings-australia",
        },
        {
            "id": "ato_ts24",
            "publisher": "Australian Taxation Office (ATO)",
            "title": "Taxation Statistics 2023-24 Individuals (Tables 3A, 15A, 16A/B, 27A)",
            "period": "FY 2023-24",
            "licence": "CC BY 2.5 AU",
            "url": "https://data.gov.au/data/dataset/taxation-statistics-2023-24",
        },
        {
            "id": "abs_census21_ced",
            "publisher": "Australian Bureau of Statistics (ABS)",
            "title": "Census of Population and Housing 2021 (C21_G17_CED, C21_G09_CED, C21_G13_CED + SA2 for Bullwinkel)",
            "period": "2021 Census",
            "licence": "CC BY 4.0",
            "url": "https://data.api.abs.gov.au/",
        },
        {
            "id": "abs_census21_ip",
            "publisher": "Australian Bureau of Statistics (ABS)",
            "title": "Census 2021 Indigenous Profile DataPacks (AUS, States/Territories & 37 Indigenous Regions)",
            "period": "2021 Census",
            "licence": "CC BY 4.0",
            "url": "https://www.abs.gov.au/census/find-census-data/datapacks",
        },
        {
            "id": "abs_pi_2023_24",
            "publisher": "Australian Bureau of Statistics (ABS)",
            "title": "Personal Income in Australia, 2023-24 (Tables 3.4, 7.4, 11, 12)",
            "period": "FY 2023-24 (Released Nov 2026)",
            "licence": "CC BY 4.0",
            "url": "https://www.abs.gov.au/statistics/labour/earnings-and-working-conditions/personal-income-australia",
        },
        {
            "id": "abs_ee_aug25",
            "publisher": "Australian Bureau of Statistics (ABS)",
            "title": "Employee Earnings, August 2025 (6337.0 Tables 02 & 06)",
            "period": "August 2025",
            "licence": "CC BY 4.0",
            "url": "https://www.abs.gov.au/statistics/labour/earnings-and-working-conditions/employee-earnings",
        },
        {
            "id": "abs_seifa_2021",
            "publisher": "Australian Bureau of Statistics (ABS)",
            "title": "Socio-Economic Indexes for Areas (SEIFA) 2021 IRSAD (SA2 population-weighted to 2025 CEDs)",
            "period": "2021 Census",
            "licence": "CC BY 4.0",
            "url": "https://www.abs.gov.au/statistics/people/people-and-communities/socio-economic-indexes-areas-seifa-australia",
        },
        {
            "id": "austender_ocds",
            "publisher": "Department of Finance (AusTender)",
            "title": "AusTender OCDS Contract Notices (ABN cross-reference with WGEA 2024-25)",
            "period": "Recent published contracts",
            "licence": "CC BY 4.0",
            "url": "https://www.tenders.gov.au/",
        },
    ]

    summary_payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "coverage": {
            "divisions_total": len(by_division_key),
            "wgea_employers_total": len(wgea_directory),
            "ato_occupations_total": len(ato_occ_directory),
            "indigenous_regions_total": first_nations["ireg_count"],
            "bullwinkel_method": "Population/area-weighted SA2->CED2025 crosswalk applied to Census 2021 SA2 tables (G17, G09, G13) and ABS Personal Income 2023-24 SA2 tables (3.4, 7.4).",
        },
        "headline": {
            "wgea_median_employer_gpg_pct": wgea_summary["median_employer_median_total_gpg_pct"],
            "wgea_yoy_change_pp": wgea_summary["yoy_median_change_pp"],
            "wgea_upper_quartile_pct_women": wgea_summary["quartile_glass_ceiling"]["upper"]["avg_pct_women"],
            "wgea_lower_quartile_pct_women": wgea_summary["quartile_glass_ceiling"]["lower"]["avg_pct_women"],
            "abs_awe_ft_gender_gap_pct": ft_awe["gap_pct"],
            "abs_awe_ft_gender_gap_weekly_aud": ft_awe["gap_weekly_aud"],
            "ato_top1_female_share_pct": ato_percentiles["top1_female_share_pct"],
            "first_nations_personal_gap_pct": fn_nat["personal_gap_pct"],
            "first_nations_personal_weekly_aud": fn_nat["indigenous_personal_weekly_aud"],
            "non_indigenous_personal_weekly_aud": fn_nat["non_indigenous_personal_weekly_aud"],
            "first_nations_home_ownership_pct": fn_nat["indigenous_home_ownership_pct"],
            "non_indigenous_home_ownership_pct": fn_nat["non_indigenous_home_ownership_pct"],
            "migrant_skilled_median_aud": mig_skl.get("median_total_income_2023_24"),
            "migrant_humanitarian_median_aud": mig_hum.get("median_total_income_2023_24"),
            "national_income_gini_2024": ineq_summary["national"]["gini"],
            "national_top10_income_share_pct": ineq_summary["national"]["top10_income_share_pct"],
            "national_top1_income_share_pct": ineq_summary["national"]["top1_income_share_pct"],
            "national_capital_income_share_pct": ineq_summary["national"]["capital_income_share_pct"],
            "millionaire_capital_income_share_pct": top_cap_b["capital_share_pct"],
            "middle_income_capital_share_pct": mid_cap_b.get("capital_share_pct"),
            "postgrad_vs_no_nsq_weekly_premium_pct": edu_pg.get("weekly_premium_vs_no_nsq_pct"),
            "postgrad_median_weekly_aud": edu_pg.get("persons_weekly_aud"),
            "no_nsq_median_weekly_aud": edu_no.get("persons_weekly_aud"),
            "casual_vs_permanent_hourly_gap_pct": edu_casual["permanent_vs_casual_hourly_gap_pct"],
            "negatively_geared_landlords_pct": landlords["negatively_geared_pct"],
        },
        "sources": sources,
        "pillar_1_gender": {
            "wgea": wgea_summary,
            "abs_awe": abs_awe,
            "ato_occupations": ato_occ_gender,
            "ato_percentiles": ato_percentiles,
            "electorate_extremes": {
                "highest_gender_income_gap": hi_gpg,
                "lowest_gender_income_gap": lo_gpg,
            },
        },
        "pillar_2_ethnicity_background": {
            "first_nations": first_nations,
            "migrants": migrants,
            "electorate_extremes": {
                "highest_overseas_born": hi_ob,
                "lowest_overseas_born": lo_ob,
                "highest_low_english": hi_le,
                "lowest_low_english": lo_le,
            },
        },
        "pillar_3_class_capital_area": {
            "income_inequality_2023_24": {
                **ineq_summary,
                "most_unequal_divisions": hi_gini,
                "most_equal_divisions": lo_gini,
                "highest_capital_share_divisions": hi_cap,
                "lowest_capital_share_divisions": lo_cap,
            },
            "capital_vs_labour_by_bracket": capital_vs_labour,
            "property_concentration": landlords,
            "education_and_casualisation": edu_casual,
            "occupation_extremes": ato_occ_extremes,
            "seifa_extremes": {
                "most_advantaged_divisions": hi_seifa,
                "most_disadvantaged_divisions": lo_seifa,
            },
        },
        "by_division_key": by_division_key,
    }

    directory_payload = {
        "generated_at": summary_payload["generated_at"],
        "wgea_field_legend": {
            "n": "employer_name",
            "abn": "abn",
            "sec": "sector",
            "ind": "anzsic_division",
            "sz": "size_band",
            "mg": "median_total_rem_gpg_pct_2024_25",
            "ag": "avg_total_rem_gpg_pct_2024_25",
            "mb": "median_base_gpg_pct_2024_25",
            "pmg": "median_total_rem_gpg_pct_2023_24",
            "w": "pct_women",
            "uq": "upper_quartile_pct_women",
            "lq": "lower_quartile_pct_women",
            "rem": "avg_total_rem_aud",
        },
        "ato_field_legend": {
            "c": "anzsco_6digit_code",
            "n": "occupation_name",
            "ug": "anzsco_unit_group",
            "tot": "individuals_total",
            "f_n": "individuals_female",
            "m_n": "individuals_male",
            "w_pct": "female_share_pct",
            "med": "median_taxable_income_aud",
            "avg": "avg_taxable_income_aud",
            "f_med": "female_median_taxable_aud",
            "m_med": "male_median_taxable_aud",
            "f_avg": "female_avg_taxable_aud",
            "m_avg": "male_avg_taxable_aud",
            "gap_pct": "median_gender_gap_pct",
            "avg_gap_pct": "avg_gender_gap_pct",
            "sal": "median_salary_wages_aud",
        },
        "wgea_employers_count": len(wgea_directory),
        "ato_occupations_count": len(ato_occ_directory),
        "wgea_employers": wgea_directory,
        "ato_occupations": ato_occ_directory,
    }

    atomic_write_json(OUT_SUMMARY, summary_payload, compact=True)
    atomic_write_json(OUT_DIRECTORY, directory_payload, compact=True)

    sum_kb = OUT_SUMMARY.stat().st_size / 1024.0
    dir_kb = OUT_DIRECTORY.stat().st_size / 1024.0
    print(f"\nWrote {OUT_SUMMARY} ({sum_kb:.1f} KB, mode {oct(OUT_SUMMARY.stat().st_mode & 0o777)})")
    print(f"Wrote {OUT_DIRECTORY} ({dir_kb:.1f} KB, mode {oct(OUT_DIRECTORY.stat().st_mode & 0o777)})")
    if sum_kb >= 400.0:
        raise RuntimeError(f"pay_gaps.json exceeded 400 KB budget: {sum_kb:.1f} KB")

    # Print verified headline stats for all 3 pillars
    print("\n=== VERIFIED HEADLINE SUMMARY (150/150 DIVISIONS, 0 NaN/None) ===")
    for k, v in summary_payload["headline"].items():
        print(f"  {k}: {v}")
    print("\nBullwinkel sample:", by_division_key["bullwinkel"])
    print(f"WGEA employers: {len(wgea_directory)} | AusTender ABN matches: {wgea_summary['austender_abn_overlap']['matched_employer_count']}")
    print(f"ATO occupations: {len(ato_occ_directory)} | Indigenous Regions: {first_nations['ireg_count']}")
    print("Highest Gini division:", hi_gini[0], "| Lowest Gini division:", lo_gini[0])
    print("Highest Capital Share division:", hi_cap[0], "| Lowest Capital Share division:", lo_cap[0])
    print("Highest Gender Income Gap division:", hi_gpg[0], "| Lowest:", lo_gpg[0])


if __name__ == "__main__":
    main()
