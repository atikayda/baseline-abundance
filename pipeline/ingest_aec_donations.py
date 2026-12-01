#!/usr/bin/env python3
"""Ingest Australian Electoral Commission (AEC) annual financial disclosure data.

Downloads the official AEC Transparency Register ZIP (`AllAnnualData`) directly
from https://transparency.aec.gov.au/Download/AllAnnualData (CC BY 4.0), caches
it locally, and aggregates strictly factual party receipts, state branch totals,
top disclosed donors, and Member of Parliament returns for the latest 3
financial years.

Outputs:
  - Cached raw ZIP: data/cache/money/AllAnnualData.zip
  - Parsed cache:   data/cache/money/aec_parsed.json
  - Also refreshes data/processed/money_and_da.json if sibling caches exist.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    PROCESSED_DIR,
    atomic_write_json,
    fetch_cached_bytes,
    get_cache_path,
    norm_entity,
    utc_now_iso,
)

AEC_DOWNLOAD_URL = "https://transparency.aec.gov.au/Download/AllAnnualData"
AEC_PORTAL_URL = "https://transparency.aec.gov.au/"
AEC_LICENSE = "CC BY 4.0 (Australian Electoral Commission)"

CACHE_DIR = get_cache_path("money")
ZIP_CACHE_PATH = CACHE_DIR / "AllAnnualData.zip"
PARSED_CACHE_PATH = CACHE_DIR / "aec_parsed.json"
COMBINED_OUTPUT_PATH = PROCESSED_DIR / "money_and_da.json"

# Government/electoral/tax bodies that appear in Detailed Receipts as public funding
# or tax refunds rather than private political donors.
GOV_AND_PUBLIC_FUNDING_PATTERNS = (
    "australian electoral commission",
    "electoral commission of queensland",
    "electoral commission",
    "nsw electoral commission",
    "victorian electoral commission",
    "western australian electoral commission",
    "australian taxation office",
    "department of finance",
    "department of parliamentary services",
    "state revenue office",
    "revenue nsw",
    "qld treasury",
    "treasury corporation",
)

STATE_CODES = (
    ("New South Wales", ("nsw", "n.s.w.", "new south wales")),
    ("Victoria", ("victoria", "victorian", "vic")),
    ("Queensland", ("queensland", "qld")),
    ("Western Australia", ("western australia", "western australian", "w.a.", " wa ")),
    ("South Australia", ("south australia", "south australian", "s.a.", " sa ")),
    ("Tasmania", ("tasmania", "tasmanian", "tas")),
    ("Australian Capital Territory", ("australian capital territory", "act")),
    ("Northern Territory", ("northern territory", " nt ", "(nt)")),
)


def parse_aud(raw: Any) -> float:
    """Parse an AEC currency string into a float (0.0 on empty/invalid)."""
    if raw is None:
        return 0.0
    s = str(raw).strip().replace(",", "").replace("$", "")
    if not s or s.upper() == "N/A":
        return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def normalize_party_name(raw_name: str, party_group: str = "") -> str:
    """Normalize AEC registered party / state branch names to national party keys.

    Matches the party naming used by Parliament / divisions_dataset.json:
      - 'Australian Labor Party'
      - 'Liberal Party'
      - 'Liberal National Party'
      - 'National Party'
      - 'Australian Greens'
      - \"Pauline Hanson's One Nation Party\"
      - \"Katter's Australian Party\"
      - 'Centre Alliance'
      - 'Country Liberal Party'
    """
    name = " ".join((raw_name or "").strip().split())
    grp = " ".join((party_group or "").strip().split())
    low = name.lower()
    grp_low = grp.lower()

    # Keep Queensland LNP distinct because federal QLD Coalition MPs sit as LNP
    if "liberal national party" in low:
        return "Liberal National Party"
    if "country liberal party" in low or low == "country liberals (nt)":
        return "Country Liberal Party"
    if "liberal democratic party" in low or "libertarian party" in low:
        return "Libertarian Party (Liberal Democratic Party)"
    if grp_low == "australian labor party" or "australian labor party" in low:
        return "Australian Labor Party"
    if grp_low == "liberal" or low.startswith("liberal party"):
        return "Liberal Party"
    if grp_low == "the nationals" or low.startswith("national party"):
        return "National Party"
    if grp_low == "the greens" or "greens" in low:
        if "green" in low and ("australian greens" in low or "greens nsw" in low or "queensland greens" in low or "the greens" in low):
            return "Australian Greens"
    if grp_low == "one nation" or "one nation" in low:
        return "Pauline Hanson's One Nation Party"
    if "katter's australian party" in low or "katters australian party" in low:
        return "Katter's Australian Party"
    if "centre alliance" in low:
        return "Centre Alliance"
    if "jacqui lambie network" in low:
        return "Jacqui Lambie Network"
    if "united australia party" in low:
        return "United Australia Party"
    if "shooters, fishers and farmers" in low:
        return "Shooters, Fishers and Farmers Party"
    if "animal justice party" in low:
        return "Animal Justice Party"
    if "legalise cannabis" in low:
        return "Legalise Cannabis Party"
    return name


def infer_branch_state(branch_name: str) -> str:
    """Infer Australian state/territory or Federal from a party branch name."""
    padded = f" {branch_name.lower()} "
    for state_name, tokens in STATE_CODES:
        if any(tok in padded for tok in tokens):
            return state_name
    return "Federal / National"


def is_public_funding_entity(name: str) -> bool:
    """Return True if an entity name is an electoral commission or government body."""
    low = " ".join((name or "").lower().split())
    if not low:
        return True
    if any(pat in low for pat in GOV_AND_PUBLIC_FUNDING_PATTERNS):
        return True
    if low.startswith("[ecq]") or low.startswith("ecq "):
        return True
    return False


def is_internal_party_transfer(received_from: str, norm_party: str) -> bool:
    """Return True if a receipt is an internal transfer from the same party family."""
    low = " ".join((received_from or "").lower().split())
    if not low:
        return True
    if norm_party == "Australian Labor Party":
        if "australian labor party" in low or re.search(r"\balp\b", low) or "labor party" in low:
            return True
    elif norm_party in ("Liberal Party", "Liberal National Party"):
        if "liberal party" in low or "liberal national party" in low or re.search(r"\blnp\b", low):
            return True
    elif norm_party == "National Party":
        if "national party" in low or "the nationals" in low:
            return True
    elif norm_party == "Australian Greens":
        if "australian greens" in low or "the greens" in low or "queensland greens" in low or "greens nsw" in low:
            return True
    elif norm_party == "Pauline Hanson's One Nation Party":
        if "one nation" in low:
            return True
    return False


def _read_csv_from_zip(zf: zipfile.ZipFile, filename: str) -> List[Dict[str, str]]:
    with zf.open(filename) as raw_f:
        text = io.TextIOWrapper(raw_f, encoding="utf-8-sig", errors="replace")
        return list(csv.DictReader(text))


def canonical_entity_key(name: str) -> str:
    """Normalize an organisation name for exact factual cross-dataset matching.

    Normalizes case, punctuation, whitespace, and standard Australian corporate
    suffixes ('pty limited' -> 'pty ltd', 'limited' -> 'ltd', 'incorporated' -> 'inc')
    while preserving the full legal name so unrelated names never collide.
    """
    s = norm_entity(name)
    if not s:
        return ""
    # Strip trailing trading-as parenthetical noise only if needed? No — keep exact tokens,
    # only canonicalize equivalent Australian ASIC corporate suffixes.
    s = re.sub(r"\bproprietary limited\b", "pty ltd", s)
    s = re.sub(r"\bpty limited\b", "pty ltd", s)
    s = re.sub(r"\bpty\s+ltd\b", "pty ltd", s)
    s = re.sub(r"\blimited\b", "ltd", s)
    s = re.sub(r"\bincorporated\b", "inc", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def parse_aec_zip(zip_path: Path, years_count: int = 3) -> Dict[str, Any]:
    """Parse the AEC AllAnnualData ZIP into structured party, donor, and MP summaries."""
    with zipfile.ZipFile(zip_path) as zf:
        files_in_zip = sorted(zf.namelist())
        party_rows = _read_csv_from_zip(zf, "Party Returns.csv")
        detailed_rows = _read_csv_from_zip(zf, "Detailed Receipts.csv")
        donations_made_rows = _read_csv_from_zip(zf, "Donations Made.csv")
        mp_return_rows = _read_csv_from_zip(zf, "MemberOfParliamentReturns.csv")

    all_years = sorted({r["Financial Year"].strip() for r in party_rows if r.get("Financial Year")}, reverse=True)
    target_years = all_years[:years_count]
    target_year_set = set(target_years)

    # Map every branch name -> normalized national party name using Party Returns
    branch_to_norm: Dict[str, str] = {}
    branch_to_group: Dict[str, str] = {}
    for r in party_rows:
        bname = " ".join((r.get("Name") or "").strip().split())
        grp = " ".join((r.get("Party Group") or "").strip().split())
        if bname:
            branch_to_norm[bname.lower()] = normalize_party_name(bname, grp)
            if grp:
                branch_to_group[bname.lower()] = grp

    # 1. Aggregate Party Returns by normalized party + state branch + financial year
    party_totals: Dict[str, float] = defaultdict(float)
    party_by_year: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
    party_payments: Dict[str, float] = defaultdict(float)
    party_debts_latest: Dict[str, float] = defaultdict(float)
    # branch_stats[norm_party][branch_name] = {state, total_disclosed_aud, by_year}
    branch_stats: Dict[str, Dict[str, Dict[str, Any]]] = defaultdict(dict)

    latest_year = target_years[0] if target_years else ""

    for r in party_rows:
        fy = (r.get("Financial Year") or "").strip()
        if fy not in target_year_set:
            continue
        bname = " ".join((r.get("Name") or "").strip().split())
        grp = " ".join((r.get("Party Group") or "").strip().split())
        if not bname:
            continue
        norm_p = normalize_party_name(bname, grp)
        receipts = parse_aud(r.get("Total Receipts"))
        payments = parse_aud(r.get("Total Payments"))
        debts = parse_aud(r.get("Total Debts"))

        party_totals[norm_p] += receipts
        party_by_year[norm_p][fy] += receipts
        party_payments[norm_p] += payments
        if fy == latest_year:
            party_debts_latest[norm_p] += debts

        bdict = branch_stats[norm_p].get(bname)
        if bdict is None:
            bdict = {
                "branch_name": bname,
                "state": infer_branch_state(bname),
                "total_disclosed_aud": 0.0,
                "by_year": {},
                "source_url": AEC_PORTAL_URL,
            }
            branch_stats[norm_p][bname] = bdict
        bdict["total_disclosed_aud"] = round(bdict["total_disclosed_aud"] + receipts, 2)
        bdict["by_year"][fy] = round(bdict["by_year"].get(fy, 0.0) + receipts, 2)

    # 2. Parse Detailed Receipts for Political Party Returns & Member of HOR Returns
    # Aggregate external donations per (norm_party, canonical_donor, fy, receipt_type)
    party_donors_agg: Dict[str, Dict[Tuple[str, str, str], Dict[str, Any]]] = defaultdict(dict)
    party_other_agg: Dict[str, Dict[Tuple[str, str, str], Dict[str, Any]]] = defaultdict(dict)
    # Index of all external donor/receipt entities for factual AusTender overlap matching
    donor_entity_index: Dict[str, Dict[str, Any]] = {}

    def _record_entity(
        raw_donor: str,
        amount: float,
        fy: str,
        recipient: str,
        norm_party: str,
        receipt_type: str,
        source_table: str,
    ) -> None:
        if amount <= 0 or is_public_funding_entity(raw_donor):
            return
        ckey = canonical_entity_key(raw_donor)
        # Skip overly short/ambiguous tokens (< 4 chars)
        if len(ckey) < 4:
            return
        entry = donor_entity_index.get(ckey)
        if entry is None:
            entry = {
                "canonical_key": ckey,
                "display_name": " ".join(raw_donor.strip().split()),
                "party_reported_aud": 0.0,
                "party_reported_donation_aud": 0.0,
                "donor_reported_aud": 0.0,
                "financial_years": set(),
                "parties": set(),
                "receipt_types": set(),
                "source_tables": set(),
                "records": [],
            }
            donor_entity_index[ckey] = entry
        if source_table == "Donations Made.csv":
            entry["donor_reported_aud"] += amount
        else:
            entry["party_reported_aud"] += amount
            if "donation" in receipt_type.lower():
                entry["party_reported_donation_aud"] += amount
        entry["financial_years"].add(fy)
        if norm_party:
            entry["parties"].add(norm_party)
        entry["receipt_types"].add(receipt_type or "Disclosed Receipt")
        entry["source_tables"].add(source_table)
        if len(entry["records"]) < 25:
            entry["records"].append(
                {
                    "financial_year": fy,
                    "recipient": recipient,
                    "party": norm_party,
                    "receipt_type": receipt_type,
                    "amount_aud": round(amount, 2),
                    "source_table": source_table,
                }
            )

    mp_detailed_receipts: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    detailed_party_row_count = 0

    for r in detailed_rows:
        fy = (r.get("Financial Year") or "").strip()
        if fy not in target_year_set:
            continue
        return_type = (r.get("Return Type") or "").strip()
        recipient = " ".join((r.get("Recipient Name") or "").strip().split())
        received_from = " ".join((r.get("Received From") or "").strip().split())
        receipt_type = (r.get("Receipt Type") or "").strip() or "Other Receipt"
        val = parse_aud(r.get("Value"))
        if val <= 0 or not received_from:
            continue

        if return_type == "Political Party Return":
            detailed_party_row_count += 1
            norm_p = branch_to_norm.get(recipient.lower()) or normalize_party_name(recipient)
            if is_public_funding_entity(received_from) or is_internal_party_transfer(received_from, norm_p):
                continue

            ckey = canonical_entity_key(received_from)
            target_bucket = party_donors_agg[norm_p] if receipt_type == "Donation Received" else party_other_agg[norm_p]
            agg_key = (ckey, fy, receipt_type)
            item = target_bucket.get(agg_key)
            if item is None:
                item = {
                    "donor_name": received_from,
                    "financial_year": fy,
                    "receipt_type": receipt_type,
                    "amount_aud": 0.0,
                    "tranche_count": 0,
                    "recipient_branches": set(),
                    "source_url": AEC_PORTAL_URL,
                }
                target_bucket[agg_key] = item
            item["amount_aud"] += val
            item["tranche_count"] += 1
            item["recipient_branches"].add(recipient)

            _record_entity(received_from, val, fy, recipient, norm_p, receipt_type, "Detailed Receipts.csv")

        elif return_type == "Member of HOR Return":
            if not is_public_funding_entity(received_from):
                mp_detailed_receipts[recipient].append(
                    {
                        "donor_name": received_from,
                        "financial_year": fy,
                        "receipt_type": receipt_type,
                        "amount_aud": round(val, 2),
                        "source_url": AEC_PORTAL_URL,
                    }
                )
                _record_entity(received_from, val, fy, recipient, "Member of HOR", receipt_type, "Detailed Receipts.csv")

        elif return_type in ("Associated Entity Return", "Significant Third Party Return"):
            # Record donations/receipts to associated entities & significant third parties
            # in the donor entity index for transparency cross-referencing
            if receipt_type == "Donation Received":
                _record_entity(received_from, val, fy, recipient, return_type, receipt_type, "Detailed Receipts.csv")

    # 3. Also scan Donations Made.csv (donor-lodged returns) for the target years
    donations_made_count = 0
    for r in donations_made_rows:
        fy = (r.get("Financial Year") or "").strip()
        if fy not in target_year_set:
            continue
        donor = " ".join((r.get("Donor Name") or "").strip().split())
        made_to = " ".join((r.get("Donation Made To") or "").strip().split())
        val = parse_aud(r.get("Value"))
        if val <= 0 or not donor:
            continue
        donations_made_count += 1
        norm_p = branch_to_norm.get(made_to.lower()) or normalize_party_name(made_to)
        if not is_internal_party_transfer(donor, norm_p):
            _record_entity(donor, val, fy, made_to, norm_p, "Donation Made (Donor Return)", "Donations Made.csv")

    # 4. Assemble by_party dictionary
    by_party: Dict[str, Any] = {}
    sorted_parties = sorted(party_totals.keys(), key=lambda p: party_totals[p], reverse=True)

    for p in sorted_parties:
        branches_list = sorted(
            branch_stats[p].values(),
            key=lambda b: b["total_disclosed_aud"],
            reverse=True,
        )
        for b in branches_list:
            b["latest_year_aud"] = round(b["by_year"].get(latest_year, 0.0), 2)

        def _finalize_rows(bucket: Dict[Tuple[str, str, str], Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
            items = sorted(bucket.values(), key=lambda x: x["amount_aud"], reverse=True)[:limit]
            out = []
            for it in items:
                out.append(
                    {
                        "donor_name": it["donor_name"],
                        "financial_year": it["financial_year"],
                        "receipt_type": it["receipt_type"],
                        "amount_aud": round(it["amount_aud"], 2),
                        "tranche_count": it["tranche_count"],
                        "recipient_branches": sorted(it["recipient_branches"]),
                        "source_url": it["source_url"],
                    }
                )
            return out

        top_donors = _finalize_rows(party_donors_agg.get(p, {}), limit=20)
        top_other_receipts = _finalize_rows(party_other_agg.get(p, {}), limit=10)

        # If a smaller party disclosed receipts only under Other Receipt / Subscription,
        # keep top_donors populated strictly with Donation Received, and surface other_receipts separately.
        by_year_clean = {fy: round(party_by_year[p].get(fy, 0.0), 2) for fy in target_years}

        by_party[p] = {
            "party": p,
            "total_disclosed_aud": round(party_totals[p], 2),
            "latest_year_aud": round(party_by_year[p].get(latest_year, 0.0), 2),
            "total_payments_aud": round(party_payments[p], 2),
            "latest_year_debts_aud": round(party_debts_latest[p], 2),
            "by_year": by_year_clean,
            "branch_count": len(branches_list),
            "state_branches": branches_list,
            "top_donors": top_donors,
            "top_other_receipts": top_other_receipts,
            "source_url": AEC_PORTAL_URL,
        }

    # 5. Member of Parliament returns (useful for Independent MPs)
    mp_returns: List[Dict[str, Any]] = []
    mp_agg: Dict[str, Dict[str, Any]] = {}
    for r in mp_return_rows:
        fy = (r.get("Financial Year") or "").strip()
        if fy not in target_year_set:
            continue
        mp_name = " ".join((r.get("Name") or "").strip().split())
        total_don = parse_aud(r.get("Total Donations Received"))
        num_donors = int(parse_aud(r.get("Number of Donors")))
        if not mp_name:
            continue
        entry = mp_agg.get(mp_name)
        if entry is None:
            entry = {
                "member_name": mp_name,
                "total_donations_aud": 0.0,
                "by_year": {},
                "detailed_receipts": [],
                "source_url": AEC_PORTAL_URL,
            }
            mp_agg[mp_name] = entry
        entry["total_donations_aud"] = round(entry["total_donations_aud"] + total_don, 2)
        entry["by_year"][fy] = {"total_donations_aud": round(total_don, 2), "donor_count": num_donors}

    for mp_name, recs in mp_detailed_receipts.items():
        if mp_name not in mp_agg:
            mp_agg[mp_name] = {
                "member_name": mp_name,
                "total_donations_aud": round(sum(x["amount_aud"] for x in recs), 2),
                "by_year": {},
                "detailed_receipts": [],
                "source_url": AEC_PORTAL_URL,
            }
        mp_agg[mp_name]["detailed_receipts"] = sorted(recs, key=lambda x: x["amount_aud"], reverse=True)[:15]

    mp_returns = sorted(mp_agg.values(), key=lambda x: x["total_donations_aud"], reverse=True)

    # 6. Serialize donor_entity_index cleanly for AusTender overlap matching
    # Avoid double-counting: use party-reported Detailed Receipts as primary total,
    # falling back to donor-reported Donations Made only when not in Detailed Receipts,
    # while keeping donor_reported_donations_aud as a separate cross-check field.
    serializable_donor_index: Dict[str, Any] = {}
    for ckey, entry in donor_entity_index.items():
        party_rep = entry["party_reported_aud"]
        party_don = entry["party_reported_donation_aud"]
        donor_rep = entry["donor_reported_aud"]
        primary_total = party_rep if party_rep > 0 else donor_rep
        primary_donation = party_don if party_don > 0 else donor_rep
        serializable_donor_index[ckey] = {
            "canonical_key": ckey,
            "display_name": entry["display_name"],
            "total_disclosed_aud": round(primary_total, 2),
            "donation_aud": round(primary_donation, 2),
            "donor_reported_donations_aud": round(donor_rep, 2),
            "financial_years": sorted(entry["financial_years"], reverse=True),
            "parties": sorted(entry["parties"]),
            "receipt_types": sorted(entry["receipt_types"]),
            "source_tables": sorted(entry["source_tables"]),
            "sample_records": sorted(entry["records"], key=lambda x: x["amount_aud"], reverse=True)[:8],
            "source_url": AEC_PORTAL_URL,
        }

    total_all_parties_aud = round(sum(party_totals.values()), 2)

    return {
        "aec": {
            "source": "Australian Electoral Commission (AEC) Transparency Register — AllAnnualData",
            "source_url": AEC_PORTAL_URL,
            "download_url": AEC_DOWNLOAD_URL,
            "license": AEC_LICENSE,
            "financial_years": target_years,
            "latest_financial_year": latest_year,
            "files_parsed": [
                "Party Returns.csv",
                "Detailed Receipts.csv",
                "Donations Made.csv",
                "MemberOfParliamentReturns.csv",
            ],
            "archive_files": files_in_zip,
            "summary": {
                "party_count": len(by_party),
                "total_disclosed_party_receipts_aud": total_all_parties_aud,
                "detailed_party_receipt_rows": detailed_party_row_count,
                "donations_made_rows": donations_made_count,
                "unique_external_donor_entities": len(serializable_donor_index),
                "mp_return_count": len(mp_returns),
            },
            "methodology_note": (
                "Party totals come directly from AEC 'Party Returns.csv' (Total Receipts) across the "
                "selected financial years. Top donors are aggregated from 'Detailed Receipts.csv' "
                "(Receipt Type = 'Donation Received') excluding electoral commissions, tax refunds, "
                "and same-party internal transfers. Separate 'top_other_receipts' capture non-donation "
                "external receipts above disclosure thresholds. See primary AEC Transparency Register records."
            ),
            "by_party": by_party,
            "mp_returns": mp_returns,
        },
        "donor_entity_index": serializable_donor_index,
    }


def run(force: bool = False, years_count: int = 3) -> Dict[str, Any]:
    """Download (or reuse cached) AEC AllAnnualData ZIP and parse into structured JSON."""
    fetch_cached_bytes(
        AEC_DOWNLOAD_URL,
        ZIP_CACHE_PATH,
        force=force,
        max_age_seconds=86400,
        timeout=60,
    )
    parsed = parse_aec_zip(ZIP_CACHE_PATH, years_count=years_count)
    payload = {
        "generated_at": utc_now_iso(),
        **parsed,
    }
    atomic_write_json(PARSED_CACHE_PATH, payload, indent=2)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest AEC Transparency Register annual disclosure data.")
    parser.add_argument("--force", action="store_true", help="Re-download AEC AllAnnualData.zip even if cached.")
    parser.add_argument("--years", type=int, default=3, help="Number of latest financial years to include (default: 3).")
    args = parser.parse_args()

    result = run(force=args.force, years_count=args.years)
    aec = result["aec"]
    s = aec["summary"]
    print(
        f"[AEC] Parsed {aec['financial_years']}: {s['party_count']} normalized parties, "
        f"${s['total_disclosed_party_receipts_aud']:,.0f} total receipts, "
        f"{s['unique_external_donor_entities']} unique external entities, "
        f"{s['mp_return_count']} MP returns."
    )
    for p in list(aec["by_party"].keys())[:8]:
        info = aec["by_party"][p]
        top1 = info["top_donors"][0]["donor_name"] if info["top_donors"] else "(none)"
        print(
            f"  - {p:35s} | ${info['total_disclosed_aud']:14,.0f} | "
            f"{info['branch_count']:2d} branches | top donor: {top1}"
        )


if __name__ == "__main__":
    main()
