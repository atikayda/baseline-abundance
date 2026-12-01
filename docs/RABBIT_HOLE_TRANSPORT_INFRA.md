# Wave 2 Open-Data Rabbit Hole: Transport, Mobility, Infrastructure, EVs & Carbon Emissions

**Last Live-Verified:** 2026-12-02  
**Machine-Readable Registry:** [`config/sources_wave2_transport.json`](../config/sources_wave2_transport.json) (**40 live-probed sources** across 7 domains: **23 Tier-1 Keyless `HTTP 200`**, **14 Tier-2 Free-Key / Spatial**, **3 Tier-3 Manual / Scrape**)

This engineering report separates what `openabundance.au` can ingest **today with zero API keys** from feeds requiring a **free developer registration key** (via environment variable) or **manual/scrape extraction**, plus exact live-probe caveats observed on 2026-12-02.

---

## 1. Ready Today (Keyless `HTTP 200` — Zero Auth Required)

### Top 8 Immediate Pipeline Wins (Highest KPI Signal per Line of Code)

| # | Source ID | Domain | Exact Verified Keyless Endpoint (`HTTP 200`) | Format & License | Join to 150-Div Map | Concrete KPI Signal |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | `abs_census_travel_to_work_ced` | Active & Public Transport | `https://data.api.abs.gov.au/rest/data/ABS,C21_G62_CED,1.0.0/all?dimensionAtObservation=AllDimensions` | SDMX CSV (`CC BY 4.0`) | **Native `CED`!** | Exact walking, cycling, train, bus, tram, ferry, car-driver, and WFH commute mode shares across all 149 Census divisions. |
| **2** | `cer_nger_corporate_emissions_2024_25` | Carbon Emissions | `https://cer.gov.au/document/greenhouse-and-energy-information-registered-corporation-2024-25-0` | CSV (`CC BY 4.0`) | `ABN` / `ACN` / `entity_name` | Official **2024–25** corporate Scope 1 & Scope 2 emissions (`t CO2-e`) + net energy consumed — joins directly to ATO tax, AusTender, and AEC donors! |
| **3** | `aemo_cdeii_nem_emissions_2026` | Carbon Emissions | `https://nemweb.com.au/Reports/CURRENT/CDEII/CO2EII_SUMMARY_RESULTS_2026.CSV` <br> `.../CO2EII_AVAILABLE_GENERATORS.CSV` | CSV (`AEMO Public Terms`) | `DUID`, `NEM_region`, `state` | Weekly-updated **2026** NEM grid carbon intensity (`t CO2-e/MWh`, verified fresh to `2026-11-25`) + per-generator emissions factors. |
| **4** | `qld_translink_seq_gtfs_static` & `gtfs_rt` | Public Transport | `https://gtfsrt.api.translink.com.au/GTFS/SEQ_GTFS.zip` <br> `https://gtfsrt.api.translink.com.au/api/realtime/SEQ/TripUpdates` | ZIP + Protobuf (`CC BY 4.0`) | `stop_id`, `lat`/`lng → CED` | Every SEQ bus/train/ferry stop, scheduled frequency, **50c flat fare rules**, and live real-time delay protobuf feed! |
| **5** | `vic_ptv_gtfs_schedule` & `vic_ptv_operational_performance` | Public Transport | `https://opendata.transport.vic.gov.au/dataset/3f4e292e-7f8a-4ffe-831f-1953be0fe448/resource/8af7737c-5c9e-4022-aa98-911aa04370a7/download/gtfs.zip` <br> `.../metro_train_operational_performance_mr4_by_month.csv` | ZIP (`294 MB`) + CSV (`CC BY 4.0`) | `stop_id`, `lat`/`lng → CED`, `line_name` | Complete Victorian transit network + monthly `% timetable delivered`, `% on-time`, and `% cancelled` for Melbourne trains, trams & buses. |
| **6** | `qld_tmr_road_roughness_1km` & `vic_ausrap_road_safety` | Road Condition & Safety | `https://www.data.qld.gov.au/dataset/dbf8643a-1bc2-49aa-9e20-f92e30ce3cee/resource/d618ce2e-7d29-4569-97bd-d97bd5831924/download/road-system-condition-roughness-1km-and-class.csv` <br> `https://opendata.transport.vic.gov.au/dataset/da201a82-372b-4f23-8e88-9819a6672bd0/resource/4148542e-6e7b-476f-bcb2-de94114bc40a/download/ausrap.csv` | CSV (`CC BY 4.0` / `CC BY 3.0 AU`) | `LGA`, `lat`/`lng → CED` | Direct 1km NAASRA road surface roughness (QLD) and geocoded AusRAP safety engineering star attributes (VIC). |
| **7** | `qld_tmr_ev_registrations_2026` & `act_ev_registrations_socrata` | EV Takeup & Charging | `https://www.data.qld.gov.au/dataset/f70d8de3-c284-41af-887e-be885381dd46/resource/f91b225c-f5ac-4a17-9d54-2142ae3fd229/download/data_01c6e00d-0206-f6ec-0000-7e910e736186_0196_0_1.csv` <br> `https://www.data.act.gov.au/resource/x4hp-vihn.json?$limit=1000` | CSV + JSON (`CC BY 4.0`) | `LGA`, `postcode → CED` | Live **2026** vehicle registrations by motive power (`QLD` by LGA, `ACT` updated daily to `2026-12-01`) + QLD public EV chargers (`csl_ev.csv`). |
| **8** | `qld_qtrip_capital_works` | Public Infra Works | `https://www.data.qld.gov.au/dataset/74299520-a41b-41d2-8721-7ff279d40a69/resource/ee8f3ef9-cf86-4a12-9e4c-3d831eaee829/download/qtrip-2024-25-v2.0_open-data-20240925.csv` | CSV (`CC BY 4.0`) | `LGA`, `district → CED` | Full 4-year Queensland Transport & Roads Investment Program (`2024–25 to 2027–28`) capital works budgets by LGA & network mode. |

### Complete Keyless `HTTP 200` Inventory by Domain (All 23 Tier-1 Sources)

- **Road Condition & Safety:**
  - `qld_tmr_road_roughness_1km` (`road-system-condition-roughness-1km-and-class.csv`, CC BY 4.0)
  - `qld_tmr_crash_locations` (`_1_crash_locations.csv` & `_a_road_casualties.csv`, CC BY 4.0)
  - `vic_ausrap_road_safety` (`ausrap.csv`, CC BY 3.0 AU)
  - `vic_road_crash_data` (`accident.csv`, `vehicle.csv`, `person.csv` on `opendata.transport.vic.gov.au`, CC BY 4.0)
- **Traffic Congestion & Volumes:**
  - `qld_tmr_traffic_census_2025` (`aadt_2025.xlsx` & `trafficcensus2025.kml`, CC BY 4.0)
  - `vic_traffic_signal_volumes` (`traffic_signal_volume_data_november_2026.zip`, `31.5 MB`, CC BY 4.0)
- **Public Transport (4 Major Capitals Keyless Today!):**
  - **SEQ QLD:** `SEQ_GTFS.zip` + live keyless protobuf `TripUpdates` + Traveltrain/Regional Bus patronage CSVs (`CC BY 4.0 / 3.0 AU`)
  - **Victoria:** PTV `gtfs.zip` (`294 MB`) + Metro Train, Tram & Bus monthly MR4 on-time/cancellation CSVs (`CC BY 4.0`)
  - **Adelaide SA:** `https://gtfs.adelaidemetro.com.au/v1/static/latest/google_transit.zip` (`17.2 MB`) + live keyless protobuf `https://gtfs.adelaidemetro.com.au/v1/realtime/trip_updates` (`CC BY 4.0`)
  - **Perth WA:** `https://www.transperth.wa.gov.au/TimetablePDFs/GoogleTransit/Production/google_transit.zip` (`26.2 MB`, `CC BY 4.0`)
- **Active Transport (Bikes & Walking):**
  - `abs_census_travel_to_work_ced` (`ABS,C21_G62_CED,1.0.0`, CC BY 4.0)
  - `vic_bicycle_infrastructure_network` (`bicycle_infrastructure_network.geojson`, CC BY 4.0)
  - `brisbane_bicycle_network_ods` (`cp14-bicycle-network-overlay`, `3,508` records, Opendatasoft v2.1 JSON, CC BY 4.0)
- **Public Infrastructure Works:**
  - `qld_qtrip_capital_works` (`qtrip-2024-25-v2.0_open-data-20240925.csv`, CC BY 4.0)
  - `fed_mbsp_base_stations` (`mbsp-all-funded-base-stations.zip`, `297 KB`, CC BY 4.0)
- **EV Takeup & Public Charging:**
  - `qld_tmr_ev_registrations_2026` (2026 new/transfer registration CSVs by LGA & fuel type, CC BY 4.0)
  - `qld_tmr_ev_charging_stations` (`https://www.tmr.qld.gov.au/-/media/aboutus/corpinfo/Open%20data/findachargingev/csl_ev.csv`, CC BY 4.0)
  - `act_ev_registrations_socrata` (`x4hp-vihn.json`, daily motive-power counts, CC BY 4.0)
- **Carbon & Greenhouse Gas Emissions:**
  - `cer_nger_corporate_emissions_2024_25` (`greenhouse-and-energy-information-registered-corporation-2024-25-0`, CC BY 4.0)
  - `aemo_cdeii_nem_emissions_2026` (`CO2EII_SUMMARY_RESULTS_2026.CSV` & `CO2EII_AVAILABLE_GENERATORS.CSV`, AEMO Public Terms)

---

## 2. Free Registration API Key & Moderate Spatial Effort (Tier 2 — 14 Sources)

### Requires Free Developer API Key (Supply via Environment Variable)

| Source ID | Provider | Live Gate Status | What Unlocks Once Keyed |
| :--- | :--- | :---: | :--- |
| `nsw_tfnsw_gtfs_hub` | **Transport for NSW Open Data Hub** (`opendata.transport.nsw.gov.au`) | Portal `HTTP 200` (API requires free key) | Complete NSW GTFS timetables (Sydney Trains, Metro, Light Rail, Ferries, NSW buses), GTFS-RT live delays, and Opal patronage across all 46 NSW divisions. |
| `nsw_tfnsw_toll_calculator_api` | **TfNSW Toll Calculator API v2** (`opendata.transport.nsw.gov.au/dataset/toll-calculator`) | Portal `HTTP 200` (free key) | Official route-based toll schedules & vehicle-class tariffs for WestConnex, M2, M7, NorthConnex, and Harbour crossings. |
| `tfnsw_traffic_volume_counts` | **TfNSW Roads Traffic Volume Counts API** | CKAN `HTTP 200` (API requires free key) | Hourly & AADT permanent traffic counting stations statewide across NSW. |
| `openchargemap_api_v3` | **Open Charge Map API v3** (`api.openchargemap.io/v3/poi`) | Live **`HTTP 403`** without `X-API-Key` | Nationwide public EV charger registry (coordinates, kW power ratings, CCS2/Type 2 plugs, operators) across all 150 electorates (`CC BY 4.0`). |
| `openelectricity_grid_emissions_v4` | **OpenElectricity API v4** (`api.openelectricity.org.au/v4/facilities/`) | Live **`HTTP 401`** unauth (`/v4/openapi.json` `200`) | Clean facility-level & regional NEM + WA WEM generation, battery storage, and grid carbon intensity (free non-commercial Bearer token). |

### Keyless Bulk Spatial / Multi-Step Extraction (Moderate Engineering Effort)

- **OpenStreetMap Australia Bulk Extract (`osm_geofabrik_australia_pbf` — `HTTP 200`, `979 MB`, ODbL):**
  - *Why bulk PBF beats Overpass:* Both `overpass-api.de` and `overpass.kumi.systems` timed out under public load during our 2026-12-02 live probes. Pulling `https://download.geofabrik.de/australia-oceania/australia-latest.osm.pbf` once (cached locally) lets a fast extractor compute `highway=cycleway`, `footway`/`sidewalk`, `amenity=bicycle_parking`, and `public_transport=stop_position` across all 150 divisions offline with zero rate limits!
- **Main Roads WA ArcGIS Hub & REST (`wa_mainroads_gis_hub` — `HTTP 200`):** `gisservices.mainroads.wa.gov.au/arcgis/rest/services/Connect/MapServer` + `portal-mainroads.opendata.arcgis.com` (`CC BY 4.0`).
- **Geoscience Australia National Roads (`ga_national_roads` — `HTTP 200`):** `775 MB` FGDB ZIP for nationwide sealed vs unsealed road density per electorate.
- **Transport Canberra (`act_transport_canberra_socrata` — `HTTP 200`):** Keyless Socrata APIs for Light Rail stops (`28a2-f2xq`) & historical bus patronage (`r67q-zq6b`); live MyWay+ GTFS-RT requires free ACT developer onboarding.
- **QLD Principal Cycle Network (`qld_principal_cycle_network` — `HTTP 200`), SA Traffic Volumes (`sa_dit_traffic_volumes` — `HTTP 200`), BITRE on `data.gov.au` (`bitre_transport_stats_dga` — `HTTP 200`).**
- **CER Safeguard Mechanism (`cer_safeguard_facility_emissions` — `HTTP 200`) & DCCEEW National Greenhouse Accounts / AGEIS (`dcceew_national_greenhouse_accounts` — `HTTP 200`):** Both portals are live `HTTP 200` (`CC BY 4.0`) but require selecting/parsing annual facility CSV/XLSX releases or NGA query exports rather than a single static URL.

---

## 3. Manual / PDF / Gated Sources & Live-Probe Caveats (Tier 3)

| Source / Endpoint | Live Result (2026-12-02) | Status & Engineering Workaround |
| :--- | :---: | :--- |
| **Federal Infrastructure Investment Program** (`investment.infrastructure.gov.au`) & **Infrastructure Australia** (`infrastructureaustralia.gov.au`) | `HTTP 200` (HTML/JS portal) | No bulk CSV/JSON API exposed on landing pages; requires periodic HTML/table extraction or FOI/Senate Estimates budget table parsing to map Commonwealth projects to all 150 CEDs. |
| **Linkt / Transurban Toll Schedules** (`linkt.com.au`) | `HTTP 200` (HTML) | Private motorway operator publishes web rate cards & quarterly PDFs (no public API); use **TfNSW Toll Calculator API v2** for official Sydney data and periodic scrape for Brisbane/Melbourne toll roads. |
| **AAA Quarterly EV Index** (`data.aaa.asn.au/ev-index/`) | `HTTP 200` (HTML dashboard) | State/national sales share summary; use **QLD TMR 2026 CSVs** and **ACT Socrata daily JSON** for granular local adoption until federal FCAI/BITRE postcode-level EV datasets become open. |
| **OpenStreetMap Overpass APIs** (`overpass-api.de`, `overpass.kumi.systems`) | Timeout (3/3 attempts) | Public Overpass instances frequently throttle/time out; use **`download.geofabrik.de/australia-oceania/australia-latest.osm.pbf` (`HTTP 200`)** for reproducible national offline extraction. |
| **AEMO Corporate Site CDEII Page** (`aemo.com.au/.../carbon-dioxide-equivalent-intensity-index`) | `HTTP 403` (WAF) | **Clean keyless bypass:** Pull directly from **`https://nemweb.com.au/Reports/CURRENT/CDEII/` (`HTTP 200 text/csv`)** — zero WAF block, updated weekly! |
| **SA Legacy Traffic KML Server** (`dptiapps.com.au/dataportal/TrafficVolumeEstimates_kml.zip`) | `No route to host` | Legacy link listed in `data.sa.gov.au` metadata is unreachable; use Location SA / `data.sa.gov.au` updated resources. |
| **NSW Independent Toll Review URL** (`nsw.gov.au/.../nsw-toll-review`) | `HTTP 404` | Page moved post-review; use **TfNSW Toll Calculator API v2** for live statutory toll prices. |

---

## 4. Recommended Wave-2 Ingestion Order for `openabundance.au`

1. **Immediate National Layer (`pipeline/ingest_mobility_emissions.py` — 100% Keyless `HTTP 200`):**
   - **ABS `C21_G62_CED`** → adds *Active & Public Transport Commute Share (%)* natively across all 149 Census divisions!
   - **CER 2024–25 NGER Corporate Emissions CSV** (`greenhouse-and-energy-information-registered-corporation-2024-25-0`) → joins directly to ATO Corporate Tax Transparency + AusTender + AEC donors in Tab 4 (*Money & Integrity*)!
   - **AEMO NEMWeb CDEII 2026** (`CO2EII_SUMMARY_RESULTS_2026.CSV`) → adds real-time state/NEM electricity emissions intensity (`t CO2-e/MWh`) to Tab 1 (*Physical Reality*)!
2. **Multi-Capital Transit Access Layer (100% Keyless `HTTP 200` for QLD, VIC, SA, WA):**
   - Parse `stops.txt` & `stop_times.txt` from **TransLink SEQ**, **PTV VIC**, **Adelaide Metro**, and **Transperth** GTFS ZIPs (point-in-polygon to `electorates.geojson`) to compute **frequent transit stops per 1,000 dwellings** and **median scheduled headway** across ~95 federal divisions — then add NSW once a free `TFNSW_KEY` environment variable is configured!
3. **QLD/VIC/ACT Granular Physical Infra & EV Pilot (100% Keyless `HTTP 200`):**
   - Combine **QLD 1km Road Roughness + QTRIP Capital Works + 2026 EV Registrations + EV Chargers**, **VIC AusRAP + Bike Network GeoJSON + PTV Train/Tram/Bus On-Time % + Traffic Signal Volumes**, and **ACT Daily EV Share**, then expand nationwide via **Geofabrik Australia OSM PBF** + free **OpenChargeMap** key!
