# Australian Open Data Sources Catalog (`openabundance.au`)

**Last Live-Verified:** 2026-12-01  
**Machine-Readable Registry:** [`config/source_registry.json`](../config/source_registry.json) (**40 live-probed sources** across Federal, all 8 States/Territories, and Local Government)

This catalog documents primary Australian open data APIs, bulk downloads, spatial services, and transparency registers that measure **universal baseline abundance** (housing supply, clean energy & grid storage, water & environment, health & education, transport & connectivity) alongside **institutional accountability** (corporate tax, political finance, procurement, lobbying, and FOI performance).

Every endpoint listed below was live-probed on **2026-12-01** for real HTTP status, content type, and payload integrity (catching broken/redirected/WAF-blocked feeds transparently in the [Live-Probe Caveats](#live-probe-caveats--blockedbroken-feeds) section).

---

## How New Sources Join to `openabundance.au`'s 150-Division Map

`openabundance.au` anchors all 150 federal electorates in `data/processed/electorates.geojson` and `data/processed/divisions_dataset.json` using four core identifiers:

| Join Pathway | Existing Anchor in `openabundance.au` | How External Sources Join |
| :--- | :--- | :--- |
| **1. Native CED Code** | `ced_code` (`"101"`–`"803"`) & normalized `key` (`"banks"`, `"longman"`) | **Zero-loss direct join.** ABS Census 2021 tables (`C21_G36_CED`, `C21_G38_CED`, `C21_G40_CED`) natively publish rows keyed by `CED` code. |
| **2. Spatial Point-in-Polygon / Overlay** | `electorates.geojson` ABS ASGS 2025 polygons (`EPSG:4326`) | **Exact spatial join.** Any dataset with `latitude`/`longitude` or GeoJSON polygons (NPI Facilities, EPBC Referrals, BOM gauges, QSpatial, NSW EPI, Vicmap WFS, Brisbane/Moreton Bay layers) intersects directly against the 150 division polygons. |
| **3. Postcode / SA2 / LGA → CED Crosswalk** | Division `centroid`, `state`, and ABS ASGS 2021/2025 correspondences | **Population-weighted allocation.** Postcode-level feeds (CER Solar & Battery CSVs, ABR businesses, ACARA schools) and SA2/LGA feeds (ABS `BA_SA2`, BITRE ARDD, state planning DAs) map cleanly to `CED` via ABS ASGS Postal Area (POA) / SA2 / LGA-to-CED correspondence tables (or polygon area/population overlap). |
| **4. Entity / ABN & Person Graph** | `money_and_da.json` (AEC donors + AusTender suppliers) & `parliament_direct.json` (`PHID`, `person_id`) | **Cross-registry accountability join.** The **ABR Weekly Bulk Extract** resolves messy donor/supplier strings to canonical **11-digit ABNs**, unlocking direct joins across **ATO Corporate Tax Transparency**, **NPI Facilities**, **CER Safeguard/NGER**, **AusTender OCDS**, and **AEC/State Disclosures**; **Wikidata SPARQL** connects `APH_PHID` and corporate parent/subsidiary trees. |

---

## Tier 1: Pull Today, Keyless & Verified

All **18 Tier-1 sources** below returned **live `HTTP 200`**, require **zero API keys (`auth: "none"`)**, and return structured CSV, SDMX, JSON, GeoJSON, ZIP, OData, or CKAN responses suitable for direct Python standard-library ingestion (`pipeline/`).

### Top 8 Recommended Next Ingestions (Highest Impact per Line of Code)

| Rank | Source ID | Exact Verified Endpoint / Download | Format | License | Map Join Key | Abundance / Capture Signal |
| :---: | :--- | :--- | :---: | :--- | :--- | :--- |
| **1** | `cer_postcode_solar_battery` | `https://cer.gov.au/document/sgu-solar-capacity-2011-to-present-and-totals` <br> `https://cer.gov.au/document/sgu-battery-capacity-2011-to-present-and-totals` | `csv` | CC BY 4.0 | `postcode → CED` | Live monthly rooftop solar (kW) & home battery usable storage (kWh) per postcode (2011–present). |
| **2** | `abs_census_housing_stress_ced` | `https://data.api.abs.gov.au/rest/data/ABS,C21_G40_CED,1.0.0/all?dimensionAtObservation=AllDimensions` <br> `https://data.api.abs.gov.au/rest/data/ABS,C21_G38_CED,1.0.0/all?dimensionAtObservation=AllDimensions` | `sdmx` (CSV) | CC BY 4.0 | **`CED` (native!)** | Weekly rent ranges, public/community vs private landlord shares, and monthly mortgage repayments directly for all 150 divisions. |
| **3** | `abs_building_approvals_sa2` | `https://data.api.abs.gov.au/rest/data/ABS,BA_SA2,2.0.0/all?lastNObservations=12` | `sdmx` (CSV) | CC BY 4.0 | `SA2 → CED` | Rolling 12-month dwelling approvals (houses, townhouses, apartments) measuring real physical housing build rate. |
| **4** | `ato_corporate_tax_transparency` | `https://data.gov.au/data/api/3/action/package_show?id=corporate-transparency` <br> *(2024–25 XLSX: `.../download/2024-25-corporate-report-of-entity-tax-information.xlsx`)* | `ckan` / XLSX | CC BY 3.0 AU | `ABN`, `entity_name` | Total income, taxable income, and tax payable by ABN — cross-linkable directly to AEC donors & AusTender winners. |
| **5** | `npi_facility_emissions` | `https://data.gov.au/data/dataset/043f58e0-a188-4458-b61c-04e5b540aea4/resource/f83cdee9-ebcb-4f24-941b-34bb2f0996cf/download/facilities.csv` <br> *(+ `emissions.csv` & `facilities.geojson`)* | `csv` / `geojson` | CC BY 4.0 | `ABN`, `lat`/`lng → CED` | 93 toxic pollutants across Australian industrial sites with built-in **ABN, postcode, and lat/lng** columns. |
| **6** | `epbc_referrals_spatial` | `https://gis.environment.gov.au/gispubmap/rest/services/ogc_services/EPBC_Referrals/MapServer/0/query?where=1%3D1&resultRecordCount=100&outFields=*&f=geojson` | `geojson` | CC BY 4.0 | `polygon → CED` | Live GeoJSON polygons of major energy, housing, mining, and infrastructure referrals under federal environmental law. |
| **7** | `aihw_myhospitals_api` | `https://myhospitalsapi.aihw.gov.au/api/v1/datasets` <br> `https://myhospitalsapi.aihw.gov.au/api/v1/measures` | `json` | CC BY 4.0 | `hospital_id`, `postcode → CED` | Official hospital-level ED wait times, elective surgery waitlists, and bed capacity metrics. |
| **8** | `oaic_foi_statistics` | `https://data.gov.au/data/dataset/b0771c28-09cc-4c4e-9e61-9a96f6e3d040/resource/7cfb87b8-1e0a-4d25-acee-90de8f0f2be1/download/foi-requests-costs-and-charges-1982-2024.csv` <br> *(+ `agency-foi-data-2025-26-q1-to-q3...xlsx` via CKAN)* | `csv` / `ckan` | CC BY 3.0 AU | `agency_name`, `portfolio` | Federal agency FOI grant/refusal rates, delays, and fees (1982 through Q3 2025–26). |

### Remaining Tier-1 Keyless & Verified Sources (10 additional sources)

| Source ID | Name | Verified Endpoint (`HTTP 200`) | Format | License | Join Keys | Notes & Sample Usage |
| :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| `abr_bulk_extract` | **ABR Weekly Public ABN Bulk Extract** | `https://data.gov.au/data/dataset/5bd7fcab-e315-42cb-8daf-50b7efc2027e/resource/0ae4d427-6fa8-4d40-8e76-c6909b5a071b/download/public_split_1_10.zip` | `zip` (XML) | CC BY 3.0 AU | `ABN`, `postcode`, `CED` | Two weekly ZIPs (`1_10` & `11_20`) cover all active/historical ABNs with legal/trading names, GST, DGR status, and postcode. |
| `federal_register_of_legislation` | **Federal Register of Legislation OData v1** | `https://api.prod.legislation.gov.au/v1/Titles?$top=50` | `odata` | CC BY 4.0 | `act_id`, `bill_title` | Keyless OData v1 (`$metadata`, `$filter`, `$orderby`). Links parliamentary votes directly to authoritative Act text. |
| `aemo_nemweb_dispatch` | **AEMO NEMWeb Live Dispatch SCADA & Prices** | `https://nemweb.com.au/Reports/CURRENT/Dispatch_SCADA/` | `zip` (CSV) | AEMO Public Data Terms | `DUID`, `NEM_region`, `state` | Live 5-minute generator SCADA ZIPs (verified fresh to current trading day) plus `DispatchIS_Reports/` regional wholesale prices. |
| `bitre_road_deaths_transport` | **BITRE Australian Road Deaths Database (ARDD)** | `https://data.gov.au/data/dataset/5b530fb8-526e-4fbf-b0f6-aa24e84e4277/resource/fd646fdc-7788-4bea-a736-e4aeb0dd09a8/download/ardd_fatalities.csv` | `csv` | CC BY 3.0 AU | `LGA`, `SA4`, `state`, `CED` | Crash- and fatality-level CSVs (`ardd_fatalities.csv`, `ardd_fatal_crashes.csv`) with bus/heavy-vehicle flags and LGA/SA4 codes. |
| `accc_broadband_performance` | **ACCC Measuring Broadband Australia (NBN)** | `https://data.gov.au/data/dataset/f7a6987f-4979-47eb-934e-47ce82c75c61/resource/5b8e7547-9ca2-4834-926e-8619b3970263/download/mba-report-12-data-release-april-2021.csv` | `csv` | CC BY 2.5 AU | `state`, `nbn_technology` | Unit-level observed download/upload speeds, latency, RSP, and technology (`FTTP`, `FTTN`, `HFC`, `FTTC`). |
| `wikidata_au_parliament_companies` | **Wikidata SPARQL (AU MPs & Companies)** | `https://query.wikidata.org/sparql` | `json` | CC0 1.0 | `person_name`, `APH_PHID`, `ABN` | **Important:** Must send a descriptive Bot `User-Agent` (e.g., `OpenAbundance/1.0 (+https://openabundance.au)`); generic browser UAs receive `HTTP 429`. |
| `qld_open_data_ckan` | **Queensland Open Data Portal (`data.qld.gov.au`)** | `https://www.data.qld.gov.au/api/3/action/package_search?q=housing&rows=20` | `ckan` | CC BY 4.0 | `LGA`, `postcode`, `CED` | Supports full CKAN Datastore SQL queries (`/api/3/action/datastore_search`), housing grants, and *Building our Regions* project coordinates. |
| `qld_lobbyists_psc_ckan` | **QLD PSC Contact with Lobbyists Register** | `https://www.data.qld.gov.au/api/3/action/package_show?id=lobbyist-register-public-sector-commission` | `ckan` | CC BY 4.0 | `entity_name`, `department`, `date` | Quarterly spreadsheets updated through **Sep 2026** (`lobbyist-register-year-to-date-as-at-30-september-2026.xlsx`, verified `HTTP 200`). |
| `brisbane_city_council_ods` | **Brisbane City Council Open Data (Explore v2.1)** | `https://data.brisbane.qld.gov.au/api/explore/v2.1/catalog/datasets?limit=20` | `json` | CC BY 4.0 | `suburb`, `postcode`, `lat`/`lng`, `CED` | 448+ keyless Opendatasoft datasets (`City Plan 2014` overlays, LGIP infrastructure, stormwater/enterococci water health, transport). |
| `moreton_bay_open_data_hub` | **Moreton Bay Open Data Hub (OGC API — Records)** | `https://datahub.moretonbay.qld.gov.au/api/search/v1/collections/dataset/items?limit=20` | `geojson` | CC BY 4.0 | `suburb`, `postcode`, `lat`/`lng`, `CED` | Pairs directly with `pipeline/ingest_moreton_da.py` to overlay council zoning, flood risk, and infrastructure across Longman, Dickson & Petrie. |

> **Tip for ABS Data API (`data.api.abs.gov.au`):** Pass `Accept: application/vnd.sdmx.data+csv;labels=both` to get clean CSV with both numeric codes and human-readable labels, and always append `?lastNObservations=12` on time-series cubes like `BA_SA2` to avoid multi-decade timeouts.

---

## State & Regional Open Data Portals

Every Australian state and territory exposes an authoritative open-data or spatial service (all live-verified `HTTP 200` on 2026-12-01), complemented by statutory political finance and ministerial transparency portals:

### Queensland (`qld`) & South-East Queensland Local Hubs (`local`)
- **Open Data CKAN (`data.qld.gov.au`):** `https://www.data.qld.gov.au/api/3/action/package_search` (`HTTP 200`, CC BY 4.0, Tier 1).
- **QSpatial Planning & Land Use ArcGIS REST:** `https://spatial-gis.information.qld.gov.au/arcgis/rest/services/PlanningCadastre/LandUse/MapServer/0/query?where=1%3D1&resultRecordCount=100&outFields=*&f=geojson` (`HTTP 200`, GeoJSON, CC BY 4.0, Tier 2).
- **ECQ Real-Time Political Disclosures:** `https://disclosures.ecq.qld.gov.au/` (`HTTP 200`, 7-business-day disclosures >$1,000, web CSV export / scrape, Tier 2).
- **QLD Lobbyists Register:** CKAN quarterly XLSX on `data.qld.gov.au` (`lobbyist-register-public-sector-commission`, `HTTP 200`, Tier 1) + Integrity Commissioner portal `https://lobbyists.integrity.qld.gov.au/` (`HTTP 200`).
- **QLD Ministerial Diaries:** `https://cabinet.qld.gov.au/ministers-portfolios.aspx` (`HTTP 200`, monthly PDF tables requiring PDF-table extraction, Tier 3).
- **City of Moreton Bay Open Data Hub:** `https://datahub.moretonbay.qld.gov.au/api/search/v1/collections/dataset/items?limit=20` (`HTTP 200`, OGC API — Records GeoJSON, Tier 1; complements existing `api.moretonbay.qld.gov.au/mplu/da/search/advanced`).
- **Brisbane City Council Open Data:** `https://data.brisbane.qld.gov.au/api/explore/v2.1/catalog/datasets?limit=20` (`HTTP 200`, Opendatasoft v2.1 JSON, 448 datasets, Tier 1).

### New South Wales (`nsw`)
- **Open Data CKAN (`data.nsw.gov.au`):** `https://data.nsw.gov.au/data/api/3/action/package_search?q=planning&rows=20` (`HTTP 200`, CC BY 4.0, Tier 2).
- **NSW Planning Portal — EPI Primary Zoning, Height & FSR MapServer:** `https://mapprod3.environment.nsw.gov.au/arcgis/rest/services/Planning/EPI_Primary_Planning_Layers/MapServer?f=pjson` (`HTTP 200`, ArcGIS REST, CC BY 4.0, Tier 2). *Note:* Use bounded spatial bbox queries per division — unbounded full-state layer queries time out. Live DA transactional APIs require developer registration (`ePlanningAPI@planning.nsw.gov.au`).
- **NSW Electoral Commission Public Register:** `https://elections.nsw.gov.au/electoral-funding/public-register-and-lists` (`HTTP 200`, statutory donations register including property developer ban disclosures, Tier 3).
- **NSW Ministerial Diaries:** `https://www.nsw.gov.au/departments-and-agencies/cabinet-office/access-to-information/ministers-diary-disclosures` (`HTTP 200`, quarterly disclosures, CC BY 4.0, Tier 3).

### Victoria (`vic`)
- **DataVic CKAN (`discover.data.vic.gov.au`):** `https://discover.data.vic.gov.au/api/3/action/package_search?q=vicmap+planning&rows=20` (`HTTP 200`, CC BY 4.0, Tier 2).
- **Vicmap Planning Zones & Overlays (GeoServer WFS):** `https://opendata.maps.vic.gov.au/geoserver/wfs?service=WFS&version=2.0.0&request=GetCapabilities` (`HTTP 200`, OGC WFS 2.0 XML/GeoJSON, CC BY 4.0, Tier 2).
- **VEC Real-Time Donation Disclosures:** `https://disclosures.vec.vic.gov.au/` (`HTTP 200`, 21-day continuous donation disclosures with CSV export, Tier 3).
- **Victorian Lobbyists Register:** `https://www.lobbyists.vic.gov.au/` (`HTTP 200`, searchable public register, Tier 3).

### Western Australia (`wa`), South Australia (`sa`), Tasmania (`tas`), ACT (`act`), & Northern Territory (`nt`)
- **WA — Data WA CKAN & SLIP Open Services:** `https://catalogue.data.wa.gov.au/api/3/action/package_search?q=planning&rows=20` (`HTTP 200`, 900+ planning datasets) + `https://public-services.slip.wa.gov.au/public/rest/services?f=pjson` (`HTTP 200`, keyless SLIP public ArcGIS REST). *Note:* `DPLH-071` Local Planning Scheme GeoJSON downloads use an active-acceptance license gate.
- **SA — Data.SA CKAN:** `https://data.sa.gov.au/data/api/3/action/package_search?q=development+applications&rows=20` (`HTTP 200`, CC BY 4.0, 73 planning/DA packages).
- **TAS — LISTdata Public Planning MapServer:** `https://services.thelist.tas.gov.au/arcgis/rest/services/Public/Planning/MapServer?f=pjson` (`HTTP 200`, CC BY 3.0 AU — Tasmanian Planning Scheme layers, cadastral parcels, agricultural land, waterways).
- **ACT — dataACT Socrata & ACTmapi ArcGIS Hub:** `https://www.data.act.gov.au/api/catalog/v1?domains=www.data.act.gov.au&limit=20` (`HTTP 200`, 785 ACT datasets — always pass `domains=www.data.act.gov.au` so Socrata doesn't return global portals!) + `https://actmapi-actgov.opendata.arcgis.com/api/search/v1/collections/dataset/items?limit=20` (`HTTP 200`, GeoJSON).
- **NT — NT Open Data CKAN:** `https://data.nt.gov.au/api/3/action/package_search?q=water+OR+planning&rows=20` (`HTTP 200`, 1,081 datasets including Water Allocation Planning Areas & 10-Year Infrastructure Plans).

---

## Next-Wave Integrations (Tier 2 & Tier 3)

These high-value datasets either require a free API key, XML/SOS/WFS client parsing, or lightweight HTML/table extraction:

1. **BOM Water Data Online (SOS 2.0 / WaterML 2.0)** — `bom_water_data_online_sos2` (`HTTP 200`, keyless XML, CC BY 3.0 AU)
   - *Endpoint:* `https://www.bom.gov.au/waterdata/services?service=SOS&version=2.0&request=GetCapabilities`
   - *Integration Plan:* Use `GetFeatureOfInterest` to map reservoir/dam stations to `electorates.geojson` polygons, then pull daily storage % and streamflow time series via `GetObservation` to display water-security gauges per division.
2. **OpenElectricity (formerly OpenNEM) API v4** — `openelectricity_api_v4` (`HTTP 200` on `/v4/openapi.json`; `HTTP 401` without Bearer token)
   - *Endpoint:* `https://api.openelectricity.org.au/v4/facilities/` (supply free non-commercial token via environment variable — never commit keys).
   - *Integration Plan:* Join facility lat/lng to `CED` polygons to show every utility-scale solar farm, wind farm, grid battery, and coal/gas plant inside each electorate alongside real-time renewable share.
3. **CER Safeguard Mechanism & NGER Corporate Emissions** — `cer_safeguard_nger_emissions` (`HTTP 200`, CC BY 4.0)
   - *Endpoints:* `https://cer.gov.au/markets/reports-and-data/safeguard-data` & `https://cer.gov.au/markets/reports-and-data/nger-reporting-data-and-registers`
   - *Integration Plan:* Parse annual facility covered-emissions CSV/XLSX releases, match `controlling_corporation` to ABR ABNs, and link to AEC donations & ATO tax filings in the *Follow the Money* drawer tab.
4. **AIHW Medicare Bulk Billing of GP Attendances** — `aihw_medicare_bulk_billing` (`HTTP 200`, CC BY 4.0)
   - *Endpoint:* `https://www.aihw.gov.au/reports/medicare/medicare-bulk-billing-of-gp-attendances-over-time/data`
   - *Integration Plan:* Extract PHN/SA3 Excel/CSV tables and allocate to `CED` via ABS SA3-to-CED population weights to map bulk-billing access beside MyHospitals ED wait times.
5. **ANAO Performance Audit Reports** — `anao_performance_audits` (`HTTP 200`, CC BY 3.0 AU)
   - *Endpoint:* `https://www.anao.gov.au/pubs/performance-audit`
   - *Integration Plan:* Scrape report titles, dates, audited agencies, and findings summaries; link audited Commonwealth agencies directly to AusTender procurement concentration and OAIC FOI refusal rates.
6. **NHSAC Housing Supply Reports & ACARA School Funding** — `nhsac_housing_supply_reports` (`HTTP 200`) & `acara_school_funding_data` (`HTTP 200`)
   - *Integration Plan:* Ingest NHSAC state/GCCSA dwelling-shortfall benchmarks as reference baselines on the Housing Supply compass preset; request bulk ACARA School Profile & Finance tables under the ACARA Data Access Program and map school postcodes to `CED`.
7. **State Real-Time Donations & Ministerial Diaries (`ECQ`, `VEC`, `NSWEC`, `QLD/NSW Diaries`)**
   - *Integration Plan:* Build scheduled CSV/PDF harvesters starting with **ECQ** (`disclosures.ecq.qld.gov.au`) and **VEC** (`disclosures.vec.vic.gov.au`), which both offer near-real-time disclosures (7–21 days vs AEC's ~18-month lag), then normalize donor entities against the ABR Bulk Extract.

---

## Live-Probe Caveats & Blocked/Broken Feeds

During live verification on **2026-12-01**, we detected and excluded or flagged the following upstream issues so pipeline engineers do not waste cycles on dead endpoints:

| Source / Endpoint | Observed Live Result | Diagnosis & Workaround |
| :--- | :--- | :--- |
| **City of Adelaide Current DAs S3 CSV** (`s3.ap-southeast-2.amazonaws.com/.../DAcurrent.csv`) | `HTTP 200` with body: `Sqlcmd: Error: Login failed for user 'gisdba'` | Upstream council export job is currently emitting a SQL error message instead of CSV data. Use `data.sa.gov.au` CKAN API (`sa_open_data_ckan`) to discover working SA council DA resources. |
| **NSW eTendering Legacy OCDS API** (`tenders.nsw.gov.au/?event=public.api.contract.search`) | Redirects to `https://buy.nsw.gov.au/` (`text/html`) | NSW Government migrated `tenders.nsw.gov.au` to `buy.nsw.gov.au`. Documented in `github.com/NSW-eTendering/NSW-eTendering-API`; monitor `buy.nsw.gov.au` developer docs for updated machine-readable contract endpoints. |
| **NSW Caselaw** (`www.caselaw.nsw.gov.au`) | `HTTP 504 Gateway Time-out` (two attempts) | Intermittent upstream gateway timeout during probe; excluded from `source_registry.json` until stable. |
| **Buying for Victoria / VIC Tenders** (`www.tenders.vic.gov.au`) | `HTTP 403 Forbidden` | Bot/WAF protection blocks automated HTTP clients; check DataVic (`discover.data.vic.gov.au`) for published Victorian contract disclosure CSV exports instead. |
| **ACCC & BITRE Corporate Websites** (`accc.gov.au`, `bitre.gov.au`) | `HTTP 403 Forbidden` (Cloudflare/Akamai WAF) | **Clean workaround verified:** Both agencies publish their underlying CSV datasets directly on **`data.gov.au`** (`accc_broadband_performance` and `bitre_road_deaths_transport`), which return clean keyless `HTTP 200 text/csv`. |
| **ACARA MySchool Direct Portal** (`www.myschool.edu.au`) | `HTTP 503 Service Unavailable` | Use the official `https://www.acara.edu.au/contact-us/acara-data-access` (`HTTP 200`) program for structured bulk tables. |
| **Wikidata SPARQL** (`query.wikidata.org/sparql`) | `HTTP 429` with browser UA; **`HTTP 200`** with Bot UA | Always identify requests with a compliant Wikimedia Bot User-Agent (`OpenAbundance/1.0 (+https://openabundance.au)`). |
