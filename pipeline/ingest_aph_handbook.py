#!/usr/bin/env python3
"""Direct ingestion of Australian Parliamentarian metadata from official sources.

Fetches:
  1. Parliament of Australia Parliamentary Handbook OData API (keyless):
     - Current House of Representatives individuals
     - Current Ministry & Shadow Ministry appointments
     - Current Parliamentary Committees (where member lists are exposed)
  2. OpenAustralia open XML member metadata (keyless):
     - members/representatives.xml
     - members/people.xml
     - members/links-register-of-interests.xml

Outputs:
  - data/processed/parliament_direct.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.common import (
    PROCESSED_DIR,
    atomic_write_json,
    fetch_cached_bytes,
    fetch_cached_json,
    get_cache_path,
    norm_name,
    utc_now_iso,
)

APH_API_BASE = "https://handbookapi.aph.gov.au/api"
APH_INDIVIDUALS_URL = f"{APH_API_BASE}/individuals"
APH_MINISTRY_RECORDS_URL = f"{APH_API_BASE}/ministryrecords"
APH_SHADOW_MINISTRY_RECORDS_URL = f"{APH_API_BASE}/shadowministryrecords"
APH_COMMITTEES_URL = f"{APH_API_BASE}/committees"

OPENAUST_BASE = "https://data.openaustralia.org/"
OPENAUST_REPS_XML = f"{OPENAUST_BASE}members/representatives.xml"
OPENAUST_PEOPLE_XML = f"{OPENAUST_BASE}members/people.xml"
OPENAUST_INTERESTS_XML = f"{OPENAUST_BASE}members/links-register-of-interests.xml"
OPENAUST_WEBSITES_XML = f"{OPENAUST_BASE}members/websites.xml"
APH_HOUSE_REGISTER_URL = "https://www.aph.gov.au/Senators_and_Members/Members/Register"

OUTPUT_PATH = PROCESSED_DIR / "parliament_direct.json"
DIVISIONS_DATASET_PATH = PROCESSED_DIR / "divisions_dataset.json"
CACHE_TTL_SECONDS = 24 * 3600


def _extract_numeric_id(publicwhip_id: str) -> str:
    """Extract trailing numeric ID from 'uk.org.publicwhip/person/10007'."""
    if not publicwhip_id:
        return ""
    return publicwhip_id.rstrip("/").rsplit("/", 1)[-1].strip()


def _is_active_date_end(value: Any) -> bool:
    """Return True when APH Handbook end-date denotes an active/ongoing role."""
    s = str(value or "").strip()
    return s in ("", "1900-01-01", "9999-12-31", "0001-01-01") or s.startswith("1900-01-01")


def _fetch_odata_all(
    base_url: str,
    params: Optional[Dict[str, str]],
    cache_prefix: str,
    force: bool = False,
) -> List[Dict[str, Any]]:
    """Fetch all pages of an APH Handbook OData endpoint with local caching."""
    url = base_url
    if params:
        url = f"{base_url}?{urllib.parse.urlencode(params)}"

    records: List[Dict[str, Any]] = []
    seen_urls = set()
    page = 1

    while url and url not in seen_urls:
        seen_urls.add(url)
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]
        cache_file = get_cache_path("parliament", "aph", f"{cache_prefix}_p{page}_{digest}.json")
        payload = fetch_cached_json(
            url,
            cache_file,
            force=force,
            max_age_seconds=CACHE_TTL_SECONDS,
            timeout=45,
        )
        batch = payload.get("value", []) if isinstance(payload, dict) else []
        records.extend(batch)
        next_link = None
        if isinstance(payload, dict):
            next_link = payload.get("@odata.nextLink") or payload.get("$odata.nextLink")
        url = next_link
        page += 1

    return records


def _format_ministry_role(rec: Dict[str, Any]) -> str:
    """Format an APH ministryrecords / shadowministryrecords row into a clean title."""
    role = str(rec.get("Role") or "").strip()
    prep = str(rec.get("Prep") or "").strip()
    entity = str(rec.get("Entity") or "").strip()
    parts = [p for p in (role, prep, entity) if p]
    return " ".join(parts)


def _fetch_aph_ministries(force: bool = False) -> Tuple[Dict[str, List[str]], Dict[str, List[str]]]:
    """Return (ministries_by_phid, shadow_ministries_by_phid) for active appointments."""
    ministries: Dict[str, List[str]] = {}
    shadow_ministries: Dict[str, List[str]] = {}

    try:
        rows = _fetch_odata_all(
            APH_MINISTRY_RECORDS_URL,
            {"$filter": "MDateEnd eq ''"},
            cache_prefix="ministryrecords_current",
            force=force,
        )
        for rec in rows:
            if not _is_active_date_end(rec.get("RDateEnd")):
                continue
            phid = str(rec.get("PHID") or "").strip()
            title = _format_ministry_role(rec)
            if phid and title:
                bucket = ministries.setdefault(phid, [])
                if title not in bucket:
                    bucket.append(title)
    except Exception as exc:
        print(f"[warn] APH ministryrecords fetch skipped: {exc}", file=sys.stderr)

    try:
        rows = _fetch_odata_all(
            APH_SHADOW_MINISTRY_RECORDS_URL,
            {"$filter": "MDateEnd eq ''"},
            cache_prefix="shadowministryrecords_current",
            force=force,
        )
        for rec in rows:
            if not _is_active_date_end(rec.get("RDateEnd")):
                continue
            phid = str(rec.get("PHID") or "").strip()
            title = _format_ministry_role(rec)
            if phid and title:
                bucket = shadow_ministries.setdefault(phid, [])
                if title not in bucket:
                    bucket.append(title)
    except Exception as exc:
        print(f"[warn] APH shadowministryrecords fetch skipped: {exc}", file=sys.stderr)

    return ministries, shadow_ministries


def _fetch_aph_committees(force: bool = False) -> Dict[str, List[str]]:
    """Extract current committee memberships keyed by PHID when available in APH OData."""
    committees_by_phid: Dict[str, List[str]] = {}
    try:
        rows = _fetch_odata_all(
            APH_COMMITTEES_URL,
            {"$filter": "Current eq true"},
            cache_prefix="committees_current",
            force=force,
        )
        for comm in rows:
            cname = str(comm.get("CommitteeName") or comm.get("Name") or "").strip()
            if not cname:
                continue
            # Inspect any nested member list fields defensively
            for key in ("CommitteeMembers", "Members", "CurrentMembers", "Membership"):
                members = comm.get(key)
                if not isinstance(members, list):
                    continue
                for m in members:
                    if not isinstance(m, dict):
                        continue
                    if m.get("DateEnd") and not _is_active_date_end(m.get("DateEnd")):
                        continue
                    if m.get("ServiceEnd") and not _is_active_date_end(m.get("ServiceEnd")):
                        continue
                    phid = str(m.get("PHID") or "").strip()
                    role = str(m.get("Role") or m.get("Position") or "").strip()
                    label = f"{cname} ({role})" if role and role.lower() != "member" else cname
                    if phid:
                        bucket = committees_by_phid.setdefault(phid, [])
                        if label not in bucket:
                            bucket.append(label)
    except Exception as exc:
        print(f"[warn] APH committees fetch skipped: {exc}", file=sys.stderr)
    return committees_by_phid


def _is_current_house_member(ind: Dict[str, Any]) -> bool:
    """Return True if an APH individuals record is a current House of Representatives MP."""
    if str(ind.get("InCurrentParliament", "")).lower() != "true":
        return False
    electorate = str(ind.get("Electorate") or "").strip()
    senate_state = str(ind.get("SenateState") or "").strip()
    if not electorate:
        return False
    if senate_state:
        # Former MP who is currently serving in the Senate
        el_service = ind.get("ElectorateService") or []
        has_active_el = any(_is_active_date_end(es.get("ServiceEnd")) for es in el_service if isinstance(es, dict))
        if not has_active_el:
            return False
    mp_or_sen = ind.get("MPorSenator") or []
    if isinstance(mp_or_sen, list) and mp_or_sen and "Member" not in mp_or_sen:
        return False
    return True


def _parse_openaustralia_xml(
    force: bool = False,
) -> Tuple[Dict[str, str], Dict[str, Dict[str, Any]], Dict[str, Dict[str, str]], Dict[str, Dict[str, str]]]:
    """Fetch and parse OpenAustralia people.xml, representatives.xml, links-register-of-interests.xml, and websites.xml.

    Returns:
      - member_to_person: member_id -> person_id
      - current_reps_by_div: division_key -> rep dict
      - interests_by_person: person_id -> {interests_register_url, interests_last_updated}
      - websites_by_person: person_id -> {mp_email, mp_website, mp_contact_form}
    """
    people_bytes = fetch_cached_bytes(
        OPENAUST_PEOPLE_XML,
        get_cache_path("parliament", "people.xml"),
        force=force,
        max_age_seconds=CACHE_TTL_SECONDS,
    )
    reps_bytes = fetch_cached_bytes(
        OPENAUST_REPS_XML,
        get_cache_path("parliament", "representatives.xml"),
        force=force,
        max_age_seconds=CACHE_TTL_SECONDS,
    )
    interests_bytes = fetch_cached_bytes(
        OPENAUST_INTERESTS_XML,
        get_cache_path("parliament", "links-register-of-interests.xml"),
        force=force,
        max_age_seconds=CACHE_TTL_SECONDS,
    )
    websites_bytes = fetch_cached_bytes(
        OPENAUST_WEBSITES_XML,
        get_cache_path("parliament", "websites.xml"),
        force=force,
        max_age_seconds=CACHE_TTL_SECONDS,
    )

    # 1. people.xml: member_id -> person_id
    member_to_person: Dict[str, str] = {}
    people_root = ET.fromstring(people_bytes)
    for person in people_root.findall("person"):
        pid = _extract_numeric_id(person.attrib.get("id", ""))
        if not pid:
            continue
        for office in person.findall("office"):
            oid = office.attrib.get("id", "")
            if "/member/" in oid:
                mid = _extract_numeric_id(oid)
                if mid:
                    member_to_person[mid] = pid

    # 2. representatives.xml: current MPs (todate == 9999-12-31 or towhy == still_in_office)
    current_reps_by_div: Dict[str, Dict[str, Any]] = {}
    reps_root = ET.fromstring(reps_bytes)
    for m in reps_root.findall("member"):
        todate = m.attrib.get("todate", "")
        towhy = m.attrib.get("towhy", "")
        if todate != "9999-12-31" and towhy != "still_in_office":
            continue
        division = m.attrib.get("division", "").strip()
        dkey = norm_name(division)
        if not dkey:
            continue
        mid = _extract_numeric_id(m.attrib.get("id", ""))
        pid = member_to_person.get(mid, "")
        firstname = m.attrib.get("firstname", "").strip()
        lastname = m.attrib.get("lastname", "").strip()
        full_name = f"{firstname} {lastname}".strip()
        fromdate = m.attrib.get("fromdate", "").strip()
        existing = current_reps_by_div.get(dkey)
        # If multiple active rows exist for a division, keep the latest fromdate
        if existing and existing.get("fromdate", "") > fromdate:
            continue
        current_reps_by_div[dkey] = {
            "person_id": pid,
            "member_id": mid,
            "name": full_name,
            "firstname": firstname,
            "lastname": lastname,
            "division": division,
            "division_key": dkey,
            "party": m.attrib.get("party", "").strip(),
            "fromdate": fromdate,
        }

    # 3. links-register-of-interests.xml: person_id -> {url, last_updated}
    interests_by_person: Dict[str, Dict[str, str]] = {}
    interests_root = ET.fromstring(interests_bytes)
    for pi in interests_root.findall("personinfo"):
        pid = _extract_numeric_id(pi.attrib.get("id", ""))
        if not pid:
            continue
        interests_by_person[pid] = {
            "interests_register_url": pi.attrib.get("aph_interests_url", "").strip(),
            "interests_last_updated": pi.attrib.get("aph_interests_last_updated", "").strip(),
        }

    # 4. websites.xml: person_id -> official contact/website links
    websites_by_person: Dict[str, Dict[str, str]] = {}
    websites_root = ET.fromstring(websites_bytes)
    for pi in websites_root.findall("personinfo"):
        pid = _extract_numeric_id(pi.attrib.get("id", ""))
        if not pid:
            continue
        websites_by_person[pid] = {
            "mp_email": pi.attrib.get("mp_email", "").strip() or None,
            "mp_website": pi.attrib.get("mp_website", "").strip() or None,
            "mp_contact_form": pi.attrib.get("mp_contact_form", "").strip() or None,
        }

    return member_to_person, current_reps_by_div, interests_by_person, websites_by_person


def _load_divisions_dataset() -> Dict[str, Dict[str, Any]]:
    """Load baseline divisions_dataset.json if available to align division keys and person IDs."""
    candidates = [
        DIVISIONS_DATASET_PATH,
        Path("/Users/kaity/.gemini/antigravity/scratch/aus-civic-lens/data/processed/divisions_dataset.json"),
    ]
    for path in candidates:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            divs = data.get("divisions")
            if isinstance(divs, dict):
                return divs
    return {}


def _name_key(name: str) -> str:
    return norm_name(name)


def build_parliament_direct(force: bool = False) -> Dict[str, Any]:
    """Run the full APH Handbook + OpenAustralia XML merge and write parliament_direct.json."""
    print("[parliament] Fetching APH Handbook current individuals...")
    aph_all_current = _fetch_odata_all(
        APH_INDIVIDUALS_URL,
        {"$filter": "InCurrentParliament eq 'True'"},
        cache_prefix="individuals_current",
        force=force,
    )
    aph_house = [ind for ind in aph_all_current if _is_current_house_member(ind)]
    print(f"[parliament] APH current parliamentarians: {len(aph_all_current)}, House MPs: {len(aph_house)}")

    print("[parliament] Fetching APH ministries, shadow ministries, and committees...")
    ministries_by_phid, shadow_by_phid = _fetch_aph_ministries(force=force)
    committees_by_phid = _fetch_aph_committees(force=force)

    print("[parliament] Fetching OpenAustralia XML member feeds...")
    _, oa_reps_by_div, interests_by_person, websites_by_person = _parse_openaustralia_xml(force=force)
    baseline_divs = _load_divisions_dataset()

    # Index APH House MPs by normalized electorate and by normalized full name
    aph_by_div: Dict[str, Dict[str, Any]] = {}
    aph_by_name: Dict[str, Dict[str, Any]] = {}
    for ind in aph_house:
        dkey = norm_name(ind.get("Electorate", ""))
        if dkey:
            aph_by_div[dkey] = ind
        given = str(ind.get("PreferredName") or ind.get("GivenName") or "").strip()
        family = str(ind.get("FamilyName") or "").strip()
        if given and family:
            aph_by_name[_name_key(f"{given} {family}")] = ind
        given2 = str(ind.get("GivenName") or "").strip()
        if given2 and family:
            aph_by_name[_name_key(f"{given2} {family}")] = ind

    # Union of all known division keys across OpenAustralia XML, baseline dataset, and APH Handbook
    all_div_keys = sorted(set(oa_reps_by_div.keys()) | set(baseline_divs.keys()) | set(aph_by_div.keys()))

    by_person_id: Dict[str, Dict[str, Any]] = {}
    by_division_key: Dict[str, Dict[str, Any]] = {}

    matched_aph = 0
    matched_individual_interests = 0
    house_register_fallback = 0
    with_ministries = 0
    with_shadow_ministries = 0
    with_parl_positions = 0
    with_committees = 0
    with_websites = 0

    for dkey in all_div_keys:
        oa_rep = oa_reps_by_div.get(dkey, {})
        base_div = baseline_divs.get(dkey, {})
        base_rep = base_div.get("representative", {}) if isinstance(base_div, dict) else {}

        # Prefer OpenAustralia current XML (most up to date, e.g. 2026 by-elections), fallback to baseline dataset
        person_id = str(oa_rep.get("person_id") or base_rep.get("person_id") or "").strip()
        member_id = str(oa_rep.get("member_id") or base_rep.get("member_id") or "").strip()
        rep_name = str(oa_rep.get("name") or base_rep.get("name") or "").strip()

        # Match APH Handbook record by division key first, then by normalized name
        aph_rec = aph_by_div.get(dkey)
        if not aph_rec and rep_name:
            aph_rec = aph_by_name.get(_name_key(rep_name))

        phid = str(aph_rec.get("PHID") or "").strip() if aph_rec else ""
        if phid:
            matched_aph += 1

        aph_profile_url = (
            f"https://www.aph.gov.au/Senators_and_Members/Parliamentarian?MPID={phid}" if phid else None
        )

        # Register of Members' Interests: prefer individual OpenAustralia XML link when present,
        # otherwise point directly to the official APH House Register of Members' Interests index.
        interest_info = interests_by_person.get(person_id, {}) if person_id else {}
        if interest_info.get("interests_register_url"):
            interests_url = interest_info["interests_register_url"]
            interests_updated = interest_info.get("interests_last_updated") or None
            interests_scope = "individual"
            matched_individual_interests += 1
        else:
            interests_url = APH_HOUSE_REGISTER_URL
            interests_updated = None
            interests_scope = "house_register"
            house_register_fallback += 1

        website_info = websites_by_person.get(person_id, {}) if person_id else {}
        if website_info:
            with_websites += 1

        # Ministries & shadow ministries
        ministries: List[str] = []
        shadow_ministries: List[str] = []
        if phid:
            ministries = list(ministries_by_phid.get(phid, []))
            shadow_ministries = list(shadow_by_phid.get(phid, []))

        # Parliamentary positions & committees
        committees: List[str] = list(committees_by_phid.get(phid, [])) if phid else []
        parl_positions: List[str] = []
        if aph_rec:
            raw_positions = aph_rec.get("ParliamentaryPositions") or []
            if isinstance(raw_positions, list):
                for pos in raw_positions:
                    s = str(pos).strip()
                    if s and s not in parl_positions:
                        parl_positions.append(s)

        if ministries:
            with_ministries += 1
        if shadow_ministries:
            with_shadow_ministries += 1
        if parl_positions:
            with_parl_positions += 1
        if committees:
            with_committees += 1

        electorate = (
            str(aph_rec.get("Electorate") or "").strip()
            if aph_rec
            else ""
        ) or str(oa_rep.get("division") or base_div.get("division") or dkey.title()).strip()

        party = (
            str(oa_rep.get("party") or "").strip()
            or (str(aph_rec.get("Party") or "").strip() if aph_rec else "")
            or str(base_rep.get("party") or "").strip()
        )
        state = (
            (str(aph_rec.get("State") or "").strip() if aph_rec else "")
            or str(base_div.get("state") or "").strip()
        )
        display_name = (
            (str(aph_rec.get("DisplayName") or "").strip() if aph_rec else "")
            or rep_name
        )
        if not rep_name and aph_rec:
            given = str(aph_rec.get("PreferredName") or aph_rec.get("GivenName") or "").strip()
            family = str(aph_rec.get("FamilyName") or "").strip()
            rep_name = f"{given} {family.title()}".strip()

        record: Dict[str, Any] = {
            "person_id": person_id or None,
            "member_id": member_id or None,
            "name": rep_name,
            "display_name": display_name,
            "phid": phid or None,
            "aph_profile_url": aph_profile_url,
            "interests_register_url": interests_url,
            "interests_last_updated": interests_updated,
            "interests_register_scope": interests_scope,
            "electorate": electorate,
            "division_key": dkey,
            "state": state,
            "party": party,
            "service_start": (str(aph_rec.get("ServiceHistory_Start") or "").strip() if aph_rec else None)
            or oa_rep.get("fromdate")
            or None,
            "mp_email": website_info.get("mp_email"),
            "mp_website": website_info.get("mp_website"),
            "mp_contact_form": website_info.get("mp_contact_form"),
            "committees": committees,
            "ministries": ministries,
            "shadow_ministries": shadow_ministries,
            "parliamentary_positions": parl_positions,
        }

        by_division_key[dkey] = record
        if person_id:
            by_person_id[person_id] = record

        # Also index baseline person_id if a recent by-election changed the sitting MP vs baseline_divs
        base_pid = str(base_rep.get("person_id") or "").strip()
        if base_pid and base_pid not in by_person_id:
            base_interest = interests_by_person.get(base_pid, {})
            by_person_id[base_pid] = {
                **record,
                "person_id": base_pid,
                "interests_register_url": base_interest.get("interests_register_url") or interests_url,
                "interests_last_updated": base_interest.get("interests_last_updated") or interests_updated,
            }

    payload = {
        "generated_at": utc_now_iso(),
        "sources": {
            "aph_handbook": APH_INDIVIDUALS_URL,
            "openaustralia_xml": OPENAUST_BASE,
            "aph_house_interests_register": APH_HOUSE_REGISTER_URL,
        },
        "stats": {
            "total_divisions": len(by_division_key),
            "total_by_person_id": len(by_person_id),
            "aph_house_records_fetched": len(aph_house),
            "matched_aph_phid": matched_aph,
            "openaustralia_interests_xml_entries": len(interests_by_person),
            "matched_individual_interests": matched_individual_interests,
            "house_register_index_links": house_register_fallback,
            "with_current_ministries": with_ministries,
            "with_shadow_ministries": with_shadow_ministries,
            "with_parliamentary_positions": with_parl_positions,
            "with_current_committees": with_committees,
            "with_openaustralia_websites": with_websites,
        },
        "by_person_id": by_person_id,
        "by_division_key": by_division_key,
    }

    atomic_write_json(OUTPUT_PATH, payload, indent=2)
    print(f"[parliament] Wrote {OUTPUT_PATH}")
    print(f"[parliament] Stats: {json.dumps(payload['stats'])}")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest APH Parliamentary Handbook and OpenAustralia XML member metadata.")
    parser.add_argument("--force", action="store_true", help="Ignore local cache and re-fetch all upstream feeds.")
    args = parser.parse_args()
    build_parliament_direct(force=args.force)


if __name__ == "__main__":
    main()
