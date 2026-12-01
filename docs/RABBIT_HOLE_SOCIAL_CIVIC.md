# Wave 2 Discovery — Planning Wait Times, Health/Medicare Gaps, Civic Amenities, Public Salaries, Equity & Education (`openabundance.au`)

**Last Live-Verified:** 2026-12-02  
**Machine-Readable Registry:** [`config/sources_wave2_social.json`](../config/sources_wave2_social.json) (**36 live-probed sources** across 6 civic/social domains)

Every endpoint in this report was live-probed on **2026-12-02** for real HTTP status, payload format, freshness, license, and join keys to `openabundance.au`'s 150 federal divisions (`electorates.geojson`) and corporate ABN graph (`money_and_da.json` / `health_env_integrity.json`).

---

## Executive Summary of Live Probes

| Status Bucket | Count | Highlights |
| :--- | :---: | :--- |
| **Ready Today — Keyless `HTTP 200` (Tier 1)** | **20** | NSW `OnlineDA` determined wait times (`360,375` DAs), ABS `SEIFA 2021` (`SA2`/`POA`), ABS Census native `CED` diversity/disability/income/education suite (`G07`/`G13`/`G18`/`G33`/`G15`), **WGEA 2025** gender pay gap ZIP by **ABN** (`74.4 MB`), **NDIS Sep 2026** participants & active providers CSVs, **ACARA 2025** full national school profile/ICSEA/location XLSX bundle, **National Public Toilet Map** daily CSV, **Geofabrik Australia OSM PBF**, **QLD Health Jun 2026** quarterly ED CSV, **QLD Libraries 2026**, **VIC Sport & Rec**, **QLD PSC 2026**, **APSC 2025 Census**, **Federal Register of Legislation** Remuneration Tribunal OData |
| **Ready Today — Keyless `HTTP 200` / Secondary or Light Scrape (Tier 2)** | **9** | VIC BPC Building Permits, City of Casey Planning Permits, EPBC stage backlog, AIHW Medicare Bulk Billing portal, PBS Expenditure portal, VPSC Remuneration XLSX, NSW PSC Workforce portal, QLD School Enrolments XLSX |
| **Free Registration API Key** | **0** | None of the 6 domains require a paid or registered API key — access bottlenecks are **Cloudflare/Akamai WAFs (`403`)**, **portal URL drift (`404`)**, or **Overpass public server timeouts (`504`)** rather than API keys |
| **Gated / WAF-Blocked / Manual Download (Tier 3)** | **8** | VIC PPARS (`403`), SA PlanSA (`403`), Health.gov.au Medicare Electorate (`404`/timeout) & MBS Item Reports (`503`), NSW BHI (`403`), VIC VAHI (`403`), APSC Remuneration Tables (`404`/timeout), ACECQA National Register (`403`), public OSM Overpass mirrors (`502`/`504`/timeout) |

---

## 1. Ready Today (Keyless `HTTP 200` — Highest-Impact Tier-1 Ingestions)

### Domain A — Planning & Building Approval Wait Times
- **NSW Planning Portal `OnlineDA` Determined DAs (`nsw_onlineda_determined_wait_times`, `HTTP 200`, JSON, CC BY 4.0):**
  - *Already live in our stack!* Filtering `ApplicationStatus: ["Determined"]` returned **360,375 historical determined DAs** (**9,024** determined in Oct–Nov 2026 alone) with **three exact timestamps** per application: `SubmissionDate`, `LodgementDate`, and `DeterminationDate` (plus `CostOfDevelopment`, `NumberOfNewDwellings`, `CouncilName`, and coordinates).
  - Unlocks both **pre-lodgement acceptance lag** (`SubmissionDate → LodgementDate`) and **council assessment wait days** (`LodgementDate → DeterminationDate`) across all 128 NSW councils & 46 NSW divisions.
- **Brisbane City Council `Development.i` (`brisbane_devi_assessment_wait_times`, `HTTP 200`, GeoJSON, CC BY 4.0):**
  - Already cached in `data/cache/national_das/`; includes `date_received`, `date_determined`, and `assessment_level` (`Code` vs `Impact`).

### Domain B — Health, Medicare Gaps & Quarterly Hospital Wait Times
- **Queensland Health Emergency Departments Quarterly CSV (`qld_health_ed_quarterly_csv`, `HTTP 200`, CSV, CC BY 4.0):**
  - Fresh **June 2026** (`ed_hosp_jun26.csv`, 41.8 KB) and **March 2026** (`ed_hosp_mar26.csv`) hospital-level CSVs on `data.qld.gov.au`, filling the lag between annual AIHW MyHospitals releases.

### Domain C — Parks, Libraries, Recreation Centres & Public Amenities
- **National Public Toilet Map (`national_public_toilet_map_csv`, `HTTP 200`, CSV, CC BY 3.0 AU):**
  - Daily national export (`toiletmapexport_261201_074429.csv`, refreshed 2026-12-01) with exact `Latitude`/`Longitude`, accessible/MLAK facilities, Changing Places, and baby-change access across all 150 divisions.
- **OpenStreetMap Australia Daily PBF (`osm_geofabrik_australia_pbf`, `HTTP 200`, 979 MB, ODbL):**
  - **Key engineering finding:** Every public Overpass API mirror we probed (`overpass-api.de`, `lz4`, `z`, `kumi.systems`, `private.coffee`, `mail.ru`) timed out or returned `502`/`504`. Downloading Geofabrik's `australia-latest.osm.pbf` once and extracting `leisure=park`, `leisure=swimming_pool`, `leisure=sports_centre`, `amenity=library`, and `amenity=community_centre` locally is 100% reliable and zero-rate-limit.
- **State Library of Queensland 2026 Directory, Branch Stats & Grants (`qld_slq_public_libraries_2026`, `HTTP 200`, CSV, CC BY 4.0):**
  - Full 2026 QLD branch locations, WiFi availability, weekly opening hours, 2024–25 branch visits/loans, and 2024–26 council library grants.
- **Sport and Recreation Victoria Facilities List (`vic_sport_recreation_facilities`, `HTTP 200`, XLSX, CC BY 4.0):**
  - Statewide Victorian aquatic centres, sports grounds, courts, and indoor recreation centres with coordinates (`srv_ifmd_all-facilities.xlsx`).
- **Brisbane City Council Park Locations (`brisbane_parks_opendatasoft`, `HTTP 200`, JSON, CC BY 4.0):**
  - **2,193** Brisbane parks via Opendatasoft v2.1 with `lat`, `long`, `suburb`, `post_code`, and `shape_area` (m²).

### Domain D — Public Servant & Executive Salaries
- **Federal Register of Legislation OData — Remuneration Tribunal (`legislation_remuneration_tribunal_odata`, `HTTP 200`, OData JSON, CC BY 4.0):**
  - Querying `api.prod.legislation.gov.au/v1/Titles?$filter=indexof(Name,'Remuneration Tribunal') ge 0` returns every authoritative statutory Determination setting **Federal MP, Minister, Judge, and Departmental Secretary salaries**, complementing `remtribunal.gov.au/offices/parliamentary-offices` (`HTTP 200` with browser UA).
- **Queensland Public Sector Commission — State of the Sector 2026 (`qld_psc_state_of_sector_2026`, `HTTP 200`, XLSX, CC BY 4.0):**
  - Fresh **June 2026** open data workbook (`sosr-2026-open-data-v1.0-jun-26.xlsx`) covering agency headcounts, senior executive counts, pay bands, gender pay gap, and diversity.
- **APSC 2025 APS Employee Census (`apsc_aps_employee_census_2025`, `HTTP 200`, CSV, CC BY 3.0 AU):**
  - Agency-level CSV (`2025-aps-employee-census-values.csv`) on `data.gov.au` measuring workforce integrity, leadership, wellbeing, and remuneration satisfaction across Commonwealth agencies.

### Domain E — Diversity, Inclusion & Socioeconomic Equity
- **WGEA 2025 Public Corporate Dataset (`wgea_public_dataset_2025`, `HTTP 200`, ZIP/CSV, `74.4 MB`, CC BY 3.0 AU):**
  - Hosted directly on `data.gov.au` (`wgea_public_dataset_2025.zip`, plus 2024 & 2023 archives) with **ABN** keys — directly cross-joinable onto our **AusTender suppliers** and **ATO Corporate Tax Transparency** records to compare federal contract values, tax paid, and employer gender pay gaps!
- **ABS SEIFA 2021 via ABS Data API (`abs_seifa_2021_sa2_poa`, `HTTP 200`, SDMX CSV, CC BY 4.0):**
  - `ABS_SEIFA2021_SA2` and `ABS_SEIFA2021_POA` publish official IRSD, IRSAD, IER, and IEO socio-economic scores across all SA2s/POAs — plugs directly into our existing `sa2_to_ced2025_weights.json`!
- **ABS Census 2021 Native CED Diversity, Disability & Income Suite (`abs_census_ced_diversity_equity_suite`, `HTTP 200`, SDMX CSV, CC BY 4.0):**
  - Four zero-interpolation native-CED tables ready to ingest identically to `ingest_physical_housing.py`:
    - `C21_G07_CED` — First Nations / Indigenous population by age & sex
    - `C21_G13_CED` — Languages spoken at home & English proficiency (CALD share)
    - `C21_G18_CED` — Core-activity need for assistance (disability prevalence)
    - `C21_G33_CED` — Weekly household income brackets (low-income household share & income inequality ratio)
- **NDIS Quarterly Participant & Active Provider CSVs — Fresh September 2026 (`ndis_quarterly_participants_sep2026` & `ndis_active_providers_sep2026`, `HTTP 200`, CSV):**
  - `Participant numbers and plan budgets data September 2026.csv` (`7.0 MB`) and `Active providers data as at 30 September 2026.csv` (`4.0 MB`) directly downloadable from `dataresearch.ndis.gov.au/media/{4611,4621}/download?attachment` — unlocks regional disability-support funding & provider thin-market mapping!

### Domain F — Education & Childcare Access
- **ACARA 2025 National School Profile, Locations & Enrolments Bundle (`acara_myschool_2025_national_bundle`, `HTTP 200`, XLSX, ACARA Data Access):**
  - Huge win: `acara.edu.au/contact-us/acara-data-access` exposes direct keyless Azure Blob downloads for **every Australian school (~9,600 government, Catholic & independent schools)** through **2025**:
    - `School Profile 2025.xlsx` (`2.06 MB` — ICSEA socio-educational index, sector, Indigenous %, LBOTE %, staff/student ratios)
    - `School Location 2025.xlsx` (`2.32 MB` — exact `lat`/`lng` & postcode for spatial join onto all 150 divisions)
    - `Enrolments by Grade 2025.xlsx` (`2.11 MB` + 2008–2025 historical series)
- **ABS Census 2021 Education Attendance (`abs_census_c21_g15_education_ced`, `HTTP 200`, SDMX CSV, CC BY 4.0):**
  - Native CED preschool, government vs non-government school, TAFE/VET, and university attendance counts.
- **NSW Public Schools Master CSV (`nsw_public_schools_master_csv`, `HTTP 200`) & VIC School Locations 2025 CSV (`vic_school_locations_2025_csv`, `HTTP 200`):**
  - Granular state supplements with NSW FOEI socio-educational need scores and up-to-date state school coordinates.

---

## 2. Secondary / Light-Scrape Keyless Sources (`HTTP 200`, Tier 2)

| Source ID | Endpoint | Format | Engineering Note |
| :--- | :--- | :---: | :--- |
| `vic_bpc_building_permit_activity` | DataVic CKAN (`Building Permit Activity Data`) | `xlsb` / `xlsx` | Annual files use `.xlsb` (needs `pyxlsb` or LibreOffice conversion); monthly summaries are standard `.xlsx`. |
| `vic_casey_planning_permit_register` | `data.casey.vic.gov.au/.../exports/json` | `json` / `geojson` | Clean Opendatasoft council exemplar covering outer SE Melbourne growth corridor. |
| `epbc_referrals_stage_backlog` | `gis.environment.gov.au/.../EPBC_Referrals/MapServer/0` | `geojson` | Already ingested; gives referral `YEAR` + `STAGE_NAME` backlog, but exact day-level decision timestamps live only in the JS portal. |
| `aihw_medicare_bulk_billing_over_time` | `aihw.gov.au/.../medicare-bulk-billing-of-gp-attendances-over-time/data` | `xlsx` / `pdf` | Page is `HTTP 200`; static HTML exposes PDF summary while Excel tables render via client-side data-tab bindings. |
| `pbs_expenditure_prescriptions` | `pbs.gov.au/info/statistics/expenditure-prescriptions/...` | `xlsx` | `HTTP 200` index linking to annual financial-year Excel workbooks. |
| `vpsc_public_sector_remuneration` | `vpsc.vic.gov.au/wp-content/uploads/2022/03/Remuneration.xlsx` | `xlsx` | `HTTP 200` with browser User-Agent; newer 2023–25 workbooks linked from VPSC State of the Sector page (`HTTP 200`). |
| `nsw_psc_workforce_profile` | `psc.nsw.gov.au/reports-and-data/workforce-profile` | `xlsx` | `HTTP 200` landing page; annual workbooks require link extraction. |
| `qld_school_enrolments_feb_xlsx` | `data.qld.gov.au/.../february-enrolments-by-school-and-year-level.xlsx` | `xlsx` | `HTTP 200` Queensland state school February census headcounts. |

---

## 3. Gated, WAF-Blocked & Broken Feeds (Honest Live-Probe Caveats — Tier 3)

No paid/registered API keys were required in this wave, but **8 high-value government portals actively block automated HTTP clients or experienced URL drift**:

1. **ACECQA National Register of Childcare Services (`acecqa.gov.au/resources/national-registers` → `HTTP 403`):** Blocks non-browser HTTP clients via WAF; `startingblocks.gov.au` loads (`HTTP 200`) as a SPA without a public REST API. *Workaround:* Periodic manual CSV snapshot from ACECQA's NQA ITS download page into `data/cache/` to map childcare deserts & NQS quality ratings across all 150 divisions.
2. **VIC PPARS (`planning.vic.gov.au/.../planning-permit-activity-reporting-system` → `HTTP 403`) & SA PlanSA (`plan.sa.gov.au/...` → `HTTP 403`):** Both state planning performance dashboards block automated HTTP fetches, and `"PPARS"` is not mirrored on DataVic CKAN (`0` results). *Workaround:* Manual quarterly XLSX snapshot for VIC/SA; NSW & Brisbane already deliver live keyless wait-time dates via API.
3. **Health.gov.au Quarterly Medicare Bulk Billing by Electorate (`HTTP 404` / Akamai timeout) & Services Australia MBS Item Reports (`HTTP 503`):** Federal electorate-level bulk-billing & out-of-pocket gap spreadsheets exist on `health.gov.au` but moved slugs and drop non-browser TCP reads. *Workaround:* Resolve current XLSX URL via browser session or use AIHW SA3/PHN bulk-billing workbooks.
4. **State Hospital Performance Portals — NSW BHI (`HTTP 403`), VIC VAHI (`HTTP 403`), QLD Health Performance Portal (`HTTP 403`):** All three web portals enforce strict bot WAFs. *Workaround:* Use our already-live keyless **AIHW MyHospitals REST API** (`691` hospitals nationwide) plus **QLD Health `data.qld.gov.au` quarterly CSVs** (`ed_hosp_jun26.csv`, `HTTP 200`).
5. **APSC Annual APS Remuneration Report (`apsc.gov.au` → timeout / `HTTP 404`):** Year-specific APS/SES agency remuneration workbooks (Tables 1–37) live on `apsc.gov.au` behind bot-throttling and changing slugs. *Workaround:* Pair **APSC 2025 Employee Census CSV** (`data.gov.au`, `HTTP 200`) + **Remuneration Tribunal OData** (`legislation.gov.au`, `HTTP 200`) + periodic browser-downloaded APSC Remuneration XLSX.
6. **Public OSM Overpass Mirrors (`overpass-api.de`, `lz4`, `z`, `kumi`, `private.coffee`, `mail.ru` → `502`/`504`/timeout):** Unsuitable for automated 150-division batch ingestion. *Workaround:* Use **Geofabrik daily Australia PBF** (`HTTP 200`, `ODbL`) processed locally.

---

## Recommended Next Wave-2 Pipelines (Highest Civic Leverage)

1. **`pipeline/ingest_social_equity.py` (100% Keyless `HTTP 200`):** Combine **ABS SEIFA 2021 (`SA2 → CED`)** + **ABS Census Native CED (`G07` First Nations, `G13` CALD, `G18` Disability, `G33` Income Inequality, `G15` Education)** + **NDIS Sep 2026 Participants & Active Providers CSVs** → instant nationwide equity, disability-access & income-floor map layers across all 150 divisions!
2. **`pipeline/ingest_schools_amenities.py` (100% Keyless `HTTP 200`):** Combine **ACARA 2025 School Profile + Location + Enrolments** (~9,600 schools, ICSEA + public/private mix) + **National Public Toilet Map** + **QLD Libraries 2026** + **VIC Sport & Rec** + **Brisbane Parks** → concrete per-division education equity & public amenity access!
3. **`pipeline/ingest_wgea_and_wait_times.py` (100% Keyless `HTTP 200`):** Cross-join **WGEA 2025 Gender Pay Gap ZIP** by **ABN** onto our existing AusTender + ATO Corporate Tax records, AND compute live **NSW 128-council DA approval wait times** (`SubmissionDate → LodgementDate → DeterminationDate`) straight from `api.apps1.nsw.gov.au/eplanning/data/v0/OnlineDA`!
