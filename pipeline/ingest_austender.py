#!/usr/bin/env python3
"""Ingest recent federal procurement contracts from the AusTender OCDS REST API.

Queries the official Department of Finance AusTender Open Contracting Data
Standard (OCDS) endpoint (`https://api.tenders.gov.au/ocds/findByDates/contractPublished/...`,
CC BY 4.0) across recent 2–3 day windows, caches each page locally, computes
agency-level open vs. limited tender statistics, and identifies strictly factual
normalized-name overlaps with AEC disclosed returns.

Outputs:
  - Cached raw pages: data/cache/money/austender/*.json
  - Parsed cache:     data/cache/money/austender_parsed.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    atomic_write_json,
    fetch_cached_json,
    get_cache_path,
    utc_now_iso,
)
from ingest_aec_donations import (  # noqa: E402
    AEC_PORTAL_URL,
    PARSED_CACHE_PATH as AEC_PARSED_CACHE_PATH,
    canonical_entity_key,
)

AUSTENDER_API_BASE = "https://api.tenders.gov.au/ocds/findByDates/contractPublished"
AUSTENDER_PORTAL_URL = "https://www.tenders.gov.au/"
AUSTENDER_CN_URL_PREFIX = "https://www.tenders.gov.au/Cn/Show/"
AUSTENDER_LICENSE = "CC BY 4.0 (Commonwealth of Australia — Department of Finance, AusTender)"

AUSTENDER_CACHE_DIR = get_cache_path("money", "austender")
PARSED_CACHE_PATH = get_cache_path("money", "austender_parsed.json")

OVERLAP_LABEL = (
    "Entities appearing in both AEC disclosed returns and recent AusTender contract notices — "
    "see primary citations"
)
OVERLAP_METHODOLOGY_NOTE = (
    "Strictly factual exact normalized legal-name overlap between organisations appearing in "
    "official AEC Transparency Register returns and suppliers in recent AusTender OCDS contract "
    "notices. Appearance in both public registers is common for large Australian enterprises and "
    "implies no impropriety or causal link; always inspect the linked primary citations."
)


def _format_iso_z(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_amount(raw: Any) -> float:
    if raw is None:
        return 0.0
    try:
        return float(str(raw).replace(",", "").strip())
    except ValueError:
        return 0.0


def _extract_abn(party_obj: Dict[str, Any]) -> str:
    for ident in party_obj.get("additionalIdentifiers") or []:
        if not isinstance(ident, dict):
            continue
        scheme = str(ident.get("scheme") or "").upper()
        if "ABN" in scheme and ident.get("id"):
            return str(ident["id"]).strip()
    ident = party_obj.get("identifier")
    if isinstance(ident, dict) and ident.get("id"):
        return str(ident["id"]).strip()
    return ""


def _parse_release(release: Dict[str, Any], package_uri: str = "") -> List[Dict[str, Any]]:
    """Extract normalized contract records from a single OCDS release."""
    parties = release.get("parties") or []
    party_by_id: Dict[str, Dict[str, Any]] = {}
    procuring_entity = ""
    default_supplier: Optional[Dict[str, Any]] = None

    for p in parties:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("id") or "")
        if pid:
            party_by_id[pid] = p
        roles = [str(r).lower() for r in (p.get("roles") or [])]
        if not procuring_entity and ("procuringentity" in roles or "buyer" in roles):
            procuring_entity = str(p.get("name") or "").strip()
        if default_supplier is None and "supplier" in roles:
            default_supplier = p

    if not procuring_entity:
        buyer = release.get("buyer")
        if isinstance(buyer, dict):
            procuring_entity = str(buyer.get("name") or "").strip()

    tender = release.get("tender") or {}
    proc_method = str(tender.get("procurementMethod") or "unspecified").strip().lower() or "unspecified"
    proc_method_details = str(tender.get("procurementMethodDetails") or "").strip()

    awards_by_id: Dict[str, Dict[str, Any]] = {}
    for aw in release.get("awards") or []:
        if isinstance(aw, dict) and aw.get("id"):
            awards_by_id[str(aw["id"])] = aw

    release_date_raw = str(release.get("date") or "").strip()
    release_date = release_date_raw[:10] if len(release_date_raw) >= 10 else ""

    records: List[Dict[str, Any]] = []
    for c in release.get("contracts") or []:
        if not isinstance(c, dict):
            continue
        cn_id = str(c.get("id") or release.get("ocid") or release.get("id") or "").strip()
        if not cn_id:
            continue

        # Match supplier via awardID -> awards[].suppliers[], else fallback to default supplier party
        supplier_name = ""
        supplier_abn = ""
        award_id = str(c.get("awardID") or "")
        award = awards_by_id.get(award_id)
        if award and award.get("suppliers"):
            sup0 = award["suppliers"][0]
            if isinstance(sup0, dict):
                supplier_name = str(sup0.get("name") or "").strip()
                sup_party = party_by_id.get(str(sup0.get("id") or ""))
                if sup_party:
                    supplier_abn = _extract_abn(sup_party)
                    if not supplier_name:
                        supplier_name = str(sup_party.get("name") or "").strip()
        if not supplier_name and default_supplier:
            supplier_name = str(default_supplier.get("name") or "").strip()
            supplier_abn = _extract_abn(default_supplier)

        val_obj = c.get("value") or {}
        value_aud = _parse_amount(val_obj.get("amount"))
        currency = str(val_obj.get("currency") or "AUD").strip().upper()

        desc = " ".join(str(c.get("description") or "").split())
        raw_title = " ".join(str(c.get("title") or "").split())
        title = desc or raw_title or cn_id

        date_signed = str(c.get("dateSigned") or "")[:10]
        published_date = release_date or date_signed

        # Clean official AusTender contract notice citation URL
        cn_clean = cn_id.split("-")[0] if cn_id.upper().startswith("CN") else cn_id
        if cn_clean.upper().startswith("CN"):
            citation_url = f"{AUSTENDER_CN_URL_PREFIX}{cn_clean}"
        else:
            citation_url = package_uri or AUSTENDER_PORTAL_URL

        records.append(
            {
                "cn_id": cn_id,
                "title": title[:220],
                "agency": procuring_entity or "Unspecified Agency",
                "supplier_name": supplier_name or "Unspecified Supplier",
                "supplier_abn": supplier_abn,
                "value_aud": round(value_aud, 2),
                "currency": currency,
                "procurement_method": proc_method,
                "procurement_method_details": proc_method_details,
                "published_date": published_date,
                "release_timestamp": release_date_raw,
                "citation_url": citation_url,
            }
        )
    return records


def fetch_recent_contracts(
    days: int = 21,
    window_days: int = 3,
    max_pages_per_window: int = 4,
    force: bool = False,
    end_dt: Optional[datetime] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Fetch recent AusTender OCDS contracts in polite cached date windows."""
    if end_dt is None:
        # Snap to end of current UTC day (rounded down to hour) so cache keys stay stable across reruns
        now = datetime.now(timezone.utc)
        end_dt = now.replace(minute=0, second=0, microsecond=0)
    start_dt = end_dt - timedelta(days=days)

    windows: List[Tuple[datetime, datetime]] = []
    cur = start_dt
    while cur < end_dt:
        nxt = min(cur + timedelta(days=window_days), end_dt)
        windows.append((cur, nxt))
        cur = nxt

    contracts_by_id: Dict[str, Dict[str, Any]] = {}
    pages_fetched = 0
    truncated_windows = 0

    for w_start, w_end in windows:
        s_iso = _format_iso_z(w_start)
        e_iso = _format_iso_z(w_end)
        tag = f"{w_start.strftime('%Y%m%d')}_{w_end.strftime('%Y%m%d')}"
        url: Optional[str] = f"{AUSTENDER_API_BASE}/{s_iso}/{e_iso}"

        for page_idx in range(1, max_pages_per_window + 1):
            if not url:
                break
            cache_file = AUSTENDER_CACHE_DIR / f"window_{tag}_p{page_idx}.json"
            was_cached = cache_file.exists() and not force
            try:
                data = fetch_cached_json(
                    url,
                    cache_file,
                    force=force,
                    max_age_seconds=86400 * 7,
                    timeout=45,
                    retries=3,
                )
            except Exception as exc:
                print(f"[AusTender] Warning: failed {tag} page {page_idx}: {exc}", file=sys.stderr)
                break

            pages_fetched += 1
            pkg_uri = str(data.get("uri") or "")
            releases = data.get("releases") or []
            for rel in releases:
                if not isinstance(rel, dict):
                    continue
                for rec in _parse_release(rel, package_uri=pkg_uri):
                    cid = rec["cn_id"]
                    prev = contracts_by_id.get(cid)
                    if prev is None or rec["release_timestamp"] >= prev["release_timestamp"]:
                        contracts_by_id[cid] = rec

            next_url = (data.get("links") or {}).get("next")
            if next_url and page_idx == max_pages_per_window:
                truncated_windows += 1
            url = next_url if (next_url and len(releases) > 0) else None
            if not was_cached and url:
                time.sleep(0.15)

    # Remove internal sort helper field before returning
    contracts = list(contracts_by_id.values())
    for rec in contracts:
        rec.pop("release_timestamp", None)

    window_meta = {
        "start_iso": _format_iso_z(start_dt),
        "end_iso": _format_iso_z(end_dt),
        "days": days,
        "window_days": window_days,
        "windows_fetched": len(windows),
        "pages_fetched": pages_fetched,
        "max_pages_per_window": max_pages_per_window,
        "truncated_windows": truncated_windows,
    }
    return contracts, window_meta


def compute_overlaps(
    contracts: List[Dict[str, Any]],
    aec_donor_index: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Compute strictly factual exact normalized-name overlaps between AusTender suppliers and AEC entities."""
    if not aec_donor_index:
        return []

    by_supplier_key: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for c in contracts:
        sname = c.get("supplier_name") or ""
        ckey = canonical_entity_key(sname)
        # Require at least 6 characters so short abbreviations never falsely collide
        if len(ckey) >= 6 and ckey in aec_donor_index:
            by_supplier_key[ckey].append(c)

    overlaps: List[Dict[str, Any]] = []
    for ckey, c_list in by_supplier_key.items():
        aec_info = aec_donor_index[ckey]
        c_list_sorted = sorted(c_list, key=lambda x: x["value_aud"], reverse=True)
        total_val = round(sum(x["value_aud"] for x in c_list), 2)
        open_cnt = sum(1 for x in c_list if x["procurement_method"] == "open")
        limited_cnt = sum(1 for x in c_list if x["procurement_method"] == "limited")
        agencies = sorted({x["agency"] for x in c_list if x.get("agency")})
        abns = [x["supplier_abn"] for x in c_list if x.get("supplier_abn")]

        overlaps.append(
            {
                "entity_name": c_list_sorted[0]["supplier_name"],
                "aec_entity_name": aec_info["display_name"],
                "canonical_key": ckey,
                "supplier_abn": abns[0] if abns else "",
                "austender_contract_count": len(c_list),
                "austender_total_value_aud": total_val,
                "austender_open_count": open_cnt,
                "austender_limited_count": limited_cnt,
                "austender_agencies": agencies[:8],
                "sample_contracts": [
                    {
                        "cn_id": x["cn_id"],
                        "title": x["title"],
                        "agency": x["agency"],
                        "value_aud": x["value_aud"],
                        "procurement_method": x["procurement_method"],
                        "published_date": x["published_date"],
                        "citation_url": x["citation_url"],
                    }
                    for x in c_list_sorted[:5]
                ],
                "aec_total_disclosed_aud": aec_info["total_disclosed_aud"],
                "aec_donation_aud": aec_info["donation_aud"],
                "aec_financial_years": aec_info["financial_years"],
                "aec_parties": aec_info["parties"],
                "aec_receipt_types": aec_info["receipt_types"],
                "aec_sample_records": aec_info.get("sample_records", [])[:5],
                "aec_source_url": aec_info.get("source_url") or AEC_PORTAL_URL,
            }
        )

    overlaps.sort(key=lambda x: (x["austender_total_value_aud"], x["aec_total_disclosed_aud"]), reverse=True)
    return overlaps


def summarize_austender(
    contracts: List[Dict[str, Any]],
    window_meta: Dict[str, Any],
    aec_donor_index: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build summary, agency breakdown, top contracts, and factual donor-supplier overlaps."""
    total_count = len(contracts)
    total_val = round(sum(c["value_aud"] for c in contracts), 2)
    open_contracts = [c for c in contracts if c["procurement_method"] == "open"]
    limited_contracts = [c for c in contracts if c["procurement_method"] == "limited"]
    other_contracts = [c for c in contracts if c["procurement_method"] not in ("open", "limited")]

    open_val = round(sum(c["value_aud"] for c in open_contracts), 2)
    limited_val = round(sum(c["value_aud"] for c in limited_contracts), 2)

    agency_map: Dict[str, Dict[str, Any]] = {}
    unique_suppliers = set()

    for c in contracts:
        ag = c["agency"]
        unique_suppliers.add(canonical_entity_key(c["supplier_name"]) or c["supplier_name"])
        row = agency_map.get(ag)
        if row is None:
            row = {
                "agency": ag,
                "contract_count": 0,
                "open_count": 0,
                "limited_count": 0,
                "other_count": 0,
                "total_value_aud": 0.0,
                "open_value_aud": 0.0,
                "limited_value_aud": 0.0,
                "source_url": AUSTENDER_PORTAL_URL,
            }
            agency_map[ag] = row
        row["contract_count"] += 1
        row["total_value_aud"] += c["value_aud"]
        if c["procurement_method"] == "open":
            row["open_count"] += 1
            row["open_value_aud"] += c["value_aud"]
        elif c["procurement_method"] == "limited":
            row["limited_count"] += 1
            row["limited_value_aud"] += c["value_aud"]
        else:
            row["other_count"] += 1

    by_agency = sorted(agency_map.values(), key=lambda x: x["total_value_aud"], reverse=True)[:30]
    for row in by_agency:
        row["total_value_aud"] = round(row["total_value_aud"], 2)
        row["open_value_aud"] = round(row["open_value_aud"], 2)
        row["limited_value_aud"] = round(row["limited_value_aud"], 2)
        denom = row["contract_count"] or 1
        row["limited_pct"] = round((row["limited_count"] / denom) * 100.0, 1)

    top_contracts = sorted(contracts, key=lambda x: x["value_aud"], reverse=True)[:40]

    overlaps = compute_overlaps(contracts, aec_donor_index or {})

    denom_all = total_count or 1
    summary = {
        "total_contracts": total_count,
        "total_value_aud": total_val,
        "open_count": len(open_contracts),
        "limited_count": len(limited_contracts),
        "other_method_count": len(other_contracts),
        "open_value_aud": open_val,
        "limited_value_aud": limited_val,
        "open_pct": round((len(open_contracts) / denom_all) * 100.0, 1),
        "limited_pct": round((len(limited_contracts) / denom_all) * 100.0, 1),
        "agency_count": len(agency_map),
        "unique_suppliers": len(unique_suppliers),
        "overlap_entity_count": len(overlaps),
    }

    return {
        "source": "Department of Finance AusTender OCDS REST API",
        "source_url": AUSTENDER_PORTAL_URL,
        "api_base_url": AUSTENDER_API_BASE,
        "license": AUSTENDER_LICENSE,
        "window": window_meta,
        "summary": summary,
        "by_agency": by_agency,
        "top_contracts": top_contracts,
        "donor_supplier_overlaps_label": OVERLAP_LABEL,
        "donor_supplier_overlaps_note": OVERLAP_METHODOLOGY_NOTE,
        "donor_supplier_overlaps": overlaps[:50],
    }


def _load_aec_donor_index() -> Dict[str, Any]:
    if not AEC_PARSED_CACHE_PATH.exists():
        return {}
    try:
        data = json.loads(AEC_PARSED_CACHE_PATH.read_text(encoding="utf-8"))
        return data.get("donor_entity_index") or {}
    except Exception:
        return {}


def run(
    days: int = 21,
    window_days: int = 3,
    max_pages_per_window: int = 4,
    force: bool = False,
) -> Dict[str, Any]:
    """Fetch recent AusTender contracts, compute summaries & AEC overlaps, and cache."""
    contracts, window_meta = fetch_recent_contracts(
        days=days,
        window_days=window_days,
        max_pages_per_window=max_pages_per_window,
        force=force,
    )
    aec_donor_index = _load_aec_donor_index()
    austender_obj = summarize_austender(contracts, window_meta, aec_donor_index=aec_donor_index)
    payload = {
        "generated_at": utc_now_iso(),
        "austender": austender_obj,
    }
    atomic_write_json(PARSED_CACHE_PATH, payload, indent=2)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest recent AusTender OCDS contract notices.")
    parser.add_argument("--days", type=int, default=21, help="Days back to fetch (default: 21).")
    parser.add_argument("--window-days", type=int, default=3, help="Days per API window (default: 3).")
    parser.add_argument("--max-pages", type=int, default=4, help="Max OCDS pages per window (default: 4).")
    parser.add_argument("--force", action="store_true", help="Ignore cached AusTender pages.")
    args = parser.parse_args()

    result = run(
        days=args.days,
        window_days=args.window_days,
        max_pages_per_window=args.max_pages,
        force=args.force,
    )
    au = result["austender"]
    s = au["summary"]
    print(
        f"[AusTender] Window {au['window']['start_iso']} -> {au['window']['end_iso']}: "
        f"{s['total_contracts']} contracts (${s['total_value_aud']:,.0f} AUD), "
        f"open={s['open_count']} ({s['open_pct']}%), limited={s['limited_count']} ({s['limited_pct']}%), "
        f"agencies={s['agency_count']}, AEC overlaps={s['overlap_entity_count']}"
    )
    for ov in au["donor_supplier_overlaps"][:10]:
        print(
            f"  [overlap] {ov['entity_name']} (AEC: {ov['aec_entity_name']}) | "
            f"AusTender: {ov['austender_contract_count']} contracts (${ov['austender_total_value_aud']:,.0f}) | "
            f"AEC: ${ov['aec_total_disclosed_aud']:,.0f} ({', '.join(ov['aec_parties'][:3])})"
        )


if __name__ == "__main__":
    main()
