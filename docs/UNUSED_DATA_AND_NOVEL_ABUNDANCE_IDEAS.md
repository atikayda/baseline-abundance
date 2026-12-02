# Unused Data Audit & Novel Living/Working Abundance Indicators (`openabundance.au`)

**Audit Date:** 2026-12-02  
**Scope:** Complete field-level audit of all 14 processed files in `data/processed/` (`*.json`, `electorates.geojson`, `hansard_fts.sqlite`) against `web/app.js` and `web/index.html`, plus all 4 live-verified open-data catalogs in `config/` (`source_registry.json`, `sources_wave2_transport.json`, `sources_wave2_social.json`, `sources_wave2_macro.json`).

All indicators below measure objective physical, economic, and civic living/working conditions of a place. None are partisan ratings of individual MPs or parties. Every Tier 1 example was computed directly from the live JSON files currently on disk.

---

## Part 1: High-Value Data Already on Disk That `web/app.js` Ignores or Under-Uses

Our 12 processed JSON datasets plus `hansard_fts.sqlite` contain **over 300 distinct fields**, of which **100+ meaningful data fields** (excluding metadata/URLs) are either never referenced in `web/app.js` or never surfaced as map layers, composite index inputs, or drawer comparisons.

### 1.1 Unused & Buried Fields by Dataset

| Processed File | Currently Shown in UI | Rich Fields Sitting Unused on Disk | Why They Matter for Living & Working Reality |
| :--- | :--- | :--- | :--- |
| `mobility_waits.json` (`210 KB`) | `transit_and_active_pct`, `car_pct`, `need_assistance_pct`, `irsad_score`, `irsd_score`, division `median_days` / `p90_days` | **`wfh_pct`**, **`ieo_score`**, **`ier_score`**, **`irsad_decile`**, **`population_stated`**, **`urp_weighted`**, **`pre_lodgement_median_days`**, **`slowest_nsw_councils`**, **`fastest_nsw_councils`**, **`public_transit_count`**, **`active_transport_count`** | `wfh_pct` exposes white-collar flexibility vs. car-locked physical workers; `ieo_score` vs. `ier_score` separates credential-rich renters from asset-rich suburbs; `pre_lodgement_median_days` reveals hidden council delays *before* the statutory DA clock starts. |
| `physical_housing.json` (`101 KB`) | `total_dwellings`, `rented_pct`, `social_housing_pct`, `high_rent_pct`, `high_mortgage_pct` | **`owned_outright_dwellings`**, **`mortgaged_dwellings`**, **`state_housing_dwellings`**, **`community_housing_dwellings`** | Shows the full 3-way tenure split (debt-free owners vs. mortgage-stressed buyers vs. renters) and distinguishes direct public housing from community housing providers. |
| `building_approvals.json` (`80 KB`) | `dwellings_approved_12m`, `houses_approved_12m`, `other_residential_approved_12m`, `higher_density_share_pct`, `approvals_per_1000_dwellings` | **`townhouses_approved_12m`**, **`apartments_approved_12m`** | Splits "higher density" into **missing-middle townhouses** vs. **high-rise apartments**, showing which suburbs actually permit gentle infill. |
| `equity_survival.json` (`179 KB`) | `jobseeker`, `rent_assistance`, `disability_support_pension`, `age_pension`, `parenting_payment_single`, `carer_payment`, `youth_allowance`, top WGEA/NGER rows | **`youth_allowance_student`**, **`youth_allowance_other`** (jobseeker), **`health_care_card`**, **`low_income_card`**, **`pension_concession_card`**, **`family_tax_benefit_a`**, WGEA **`workforce_women_pct`**, **`median_base_salary_gpg_pct`**, **`pct_within_target_band_plus_minus_5`**, NGER **`net_energy_gj`**, **`matched_registers`** | Separating Youth Allowance Student vs. JobSeeker exposes an **18x metro-vs-regional youth opportunity gap**; concession cards measure working-poor & retiree cost-of-living reliance directly. |
| `health_env_integrity.json` (`1.7 MB`) | Hospital count, `ed_4hr_pct_avg`, `elective_median_wait_days_avg`, EPBC count, NPI count, ATO/OAIC top rows | **`ed_seen_on_time_pct_avg`**, **`elective_on_time_pct`**, EPBC **`category_counts`** (`Renewable Energy / Grid` vs. `Mining / Fossil Fuels` vs. `Housing / Urban Development`), **`decision`** / **`stage`**, ATO **`tax_to_income_pct`**, **`prrt_payable_aud`**, OAIC **`charges_collected_aud`**, **`granted_in_part_pct`** | `ed_seen_on_time_pct_avg` and `elective_on_time_pct` measure clinical triage timeliness; EPBC category splits distinguish clean-energy transition hubs from fossil extraction corridors. |
| `divisions_dataset.json` (`230 KB`) | MP name, party, URLs | **`area_sqkm`**, **`votes_attended`**, **`votes_possible`**, **`rebellions`** | `area_sqkm` is essential for normalizing environmental/infrastructure density (fixing the Outback bias in raw NPI facility counts). |
| `money_and_da.json` (`348 KB`) | Party totals, top donors, AusTender summary, overlap list | **`mp_returns`** (`17` individual MP AEC returns), **`by_year`** (`2022-23` / `2023-24` / `2024-25` funding trajectory), **`latest_year_debts_aud`**, **`open_value_aud`** vs. **`limited_value_aud`**, **`top_other_receipts`** | Individual MP disclosures, multi-year donation spikes, and dollar-weighted (not just count-weighted) limited-tender procurement shares are completely invisible today. |
| `parliament_direct.json` (`279 KB`) | APH profile, Register of Interests, ministries, committees | **`mp_email`**, **`mp_website`**, **`mp_contact_form`** (`42` / `58` / `80` MPs populated), **`shadow_ministries`** | Enables one-click civic contact right beside an electorate's physical metrics. |
| `parliament_attention.json` (`122 KB`) & `hansard_fts.sqlite` (`49 MB`) | Division speech-topic counts & House vs. bills card | **`word_pct`**, **`any_physical_kpi_word_pct`** (`68.4%`), **`procedural_only_speech_pct`** (`4.21%`), full **`divisions_catalog`** (`199` divisions), raw `division_votes` (`23,455` votes) | Supports exact MP-vs-electorate alignment checks (e.g. does a division's MP speak on housing/health at rates matching local stress?) and cross-party co-voting matrices from raw XML votes. |
| `physical_energy.json` (`56 KB`) | `solar_kw_total`, `solar_recent_12m_kw`, `battery_kwh_total`, `battery_recent_12m_kwh` | **`solar_installs_total`** / **`battery_installs_total`** ratios (derived attachment %, kWh-per-kW storage hours, average system kW size) | Raw installs are shown as counts, not ratios; the ratio exposes stark battery-rebate inequality between affluent metro seats and regional solar leaders. |

### 1.2 Two Methodological Bugs / Improvements Caught During This Audit

1. **Outback Area Bias in the Current 0-100 Mobility & Environment Pillar (`web/app.js` lines 310-313, 362-365):**  
   The current `buildIndexPillars()` uses raw `Math.log1p(npi_facility_count)`. Huge rural electorates (`Durack`, `Farrer`, `Kennedy`, `Maranoa`) accumulate 100-200 NPI facilities across `100,000+ km²`, while dense urban industrial corridors (`Fraser VIC`: 90 facilities in `97.5 km²`) look cleaner because their raw count is smaller. Switching to **`npi_facility_count / area_sqkm`** (using `area_sqkm` already in `divisions_dataset.json`) measures actual proximity/density of industrial emissions per square kilometre.
2. **2021 CED vs. 2025 ASGS Boundary Mismatch Warning:**  
   When computing per-person ratios, never divide SA2-to-2025-CED aggregated `urp_weighted` (`mobility_waits.json`) by 2021-CED `total_dwellings` (`physical_housing.json`) for divisions whose borders shifted heavily in the 2024-25 AEC redistribution (e.g. `Berowra` yields an artificial `4.42` persons/dwelling if mixed across boundaries). Use **`population_stated`** (from `C21_G18_CED`, same 2021 CED boundary) alongside `total_dwellings` (`C21_G37_CED`) for exact persons-per-dwelling ratios, and use `urp_weighted` alongside SA2-aggregated `dwellings_approved_12m` (`BA_SA2`, same ASGS 2025 boundary) for new homes per 1,000 residents (which also covers **all 150 divisions including Bullwinkel WA**).

---

## Part 2: Highest-Signal Un-Ingested `HTTP 200` Sources Sitting in Our Wave 1 & Wave 2 Catalogs

Across `config/source_registry.json` (40), `sources_wave2_transport.json` (40), `sources_wave2_social.json` (36), and `sources_wave2_macro.json` (29), we have **145 live-probed sources**, including **~110 keyless `HTTP 200` feeds** of which only ~17 are currently ingested. The highest-impact un-ingested living & working datasets ready to pull today are:

| Priority | Source (Catalog File) | Verified Live Format & License | Geographic Grain | Living / Working Gap It Unlocks |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **ACARA 2025 National School Bundle** (`School Profile`, `School Location`, `Enrolments by Grade 2025.xlsx`) (`sources_wave2_social.json`) | Keyless `HTTP 200` Azure Blob XLSX (`ACARA / CC BY 4.0`) | Exact `lat`/`lng` (~9,600 schools) -> all **150 CEDs** | Public vs. private school enrolment shares, median ICSEA socio-educational advantage, Indigenous/LBOTE equity, and school capacity per division. |
| **2** | **4-Capital Keyless GTFS Schedules & Live Performance** (TransLink SEQ + 50c fares, PTV VIC + MR4 `% ontime`/`% cancelled`, Adelaide Metro, Transperth) (`sources_wave2_transport.json`) | Keyless `HTTP 200` GTFS ZIP + CSV (`CC BY 4.0`) | Exact `stop_id` `lat`/`lng` -> metro **CEDs** | Real scheduled peak & weekend transit frequency per dwelling ("10-minute turn-up-and-go access"), cancelled-service rates, and fare affordability. |
| **3** | **NDIS Quarterly Participants & Active Providers (Sept 2026)** (`dataresearch.ndis.gov.au/media/{4611,4621}`) (`sources_wave2_social.json`) | Keyless `HTTP 200` CSV (`7.0 MB` + `4.0 MB`, NDIA / CC BY 4.0) | Service District / LGA / SA3 -> **CEDs** | Disability plan budget utilisation and **active provider thin markets** (comparing NDIS provider supply directly against ABS `C21_G18_CED` disability need). |
| **4** | **Productivity Commission RoGS 2026 (23 CSVs) & Closing the Gap 2026 (34 files)** (`assets.pc.gov.au`) (`sources_wave2_macro.json`) | Keyless `HTTP 200` CSV (`CC BY 4.0`) | State / Remoteness / First Nations | Ambulance 90th-percentile response times, unassisted homelessness turn-aways, public housing waitlists, mental health, aged care, VET, and all 19 Closing the Gap targets. |
| **5** | **ABS Census 2021 Native CED Equity Suite (`C21_G33_CED` Income, `C21_G43_CED` Labour Force, `C21_G07_CED` First Nations, `C21_G13_CED` CALD, `C21_G15_CED` Education)** (`sources_wave2_social.json` & `macro.json`) | Keyless `HTTP 200` SDMX CSV (`CC BY 4.0`) | **Native CED** (`149/150` divisions, zero interpolation) | Direct household income distribution (P80/P20 inequality & low-income share), local unemployment/participation, First Nations, and CALD demographics. |
| **6** | **ATO Taxation Statistics 2023-24 by Postcode + ATO HELP/HECS 2025-26** (`data.gov.au`) (`sources_wave2_macro.json`) | Keyless `HTTP 200` XLSX (`CC BY 2.5 AU`) | `POA` -> all **150 CEDs** via existing POA weights | Mean/median taxable income, salary/wages, **net rental losses (negative gearing)**, super balances, and HECS/HELP student debt burden by division. |
| **7** | **National Public Toilet Map (Daily CSV) + Geofabrik Australia OSM PBF + State Libraries/Sport/Parks** (SLQ 2026, VIC Sport & Rec, Brisbane Parks) (`sources_wave2_social.json`) | Keyless `HTTP 200` CSV / PBF / XLSX (`CC BY` / `ODbL`) | Exact `lat`/`lng` -> all **150 CEDs** | Everyday civic third-places and accessibility: parks, public pools, libraries, sports centres, and accessible/MLAK public toilets per 10,000 residents. |
| **8** | **Road Roughness, Crash Fatalities & Protected Bike Networks** (BITRE ARDD, QLD TMR 1km NAASRA roughness & crashes, VIC AusRAP & crashes, VIC/Brisbane bike networks) (`sources_wave2_transport.json`) | Keyless `HTTP 200` CSV / GeoJSON (`CC BY 4.0 / 3.0 AU`) | `lat`/`lng` & LGA -> **CEDs** | Physical road quality, severe-crash hotspots, and protected active-transport corridors for people who must drive or ride to work. |
| **9** | **Sub-State Crime & Community Safety** (QPS monthly LGA CSV to Oct 2026, NSW BOCSAR `PostcodeData.zip`, VIC CSA 2026 XLSX) (`sources_wave2_macro.json`) | Keyless `HTTP 200` CSV / ZIP / XLSX (`CC BY 4.0`) | LGA / Postcode (~78% of AU population) -> **CEDs** | Objective recorded offence trends and domestic/family violence rates per 100k residents. |
| **10** | **Water Security, Grid Fragility & Extreme Heat** (BOM Water Data Online SOS 2.0, BOM 115-yr climate series, AEMO NEMWeb 5-min dispatch & `CDEII` emissions intensity, AER DNSP `SAIDI`/`SAIFI` outages, Mobile Black Spot Program) (`sources_wave2_macro.json` & `transport.json`) | Keyless `HTTP 200` SOS2 / ZIP / CSV / ArcGIS (`CC BY` / AEMO) | Basin / NEM region / DNSP / `lat`/`lng` | Dam water security, power outage minutes per customer (`SAIDI`), live grid carbon intensity, and regional mobile black-spot resilience. |

---

## Part 3: Novel Cross-Dataset Indicators of Living & Working Abundance

### Tier 1: Zero New Fetches (Buildable TODAY from `data/processed/`)

Every indicator below combines 2-3 datasets **already on disk** and was verified directly against our live JSONs.

#### 1. Population vs. Dwellings: Household Crowding & Per-Capita Build Velocity
- **Formulas:**
  - *Persons per Occupied Dwelling (exact 2021 CED boundary):* `mobility_waits.disability.population_stated / physical_housing.total_dwellings`
  - *New Homes Approved per 1,000 Residents (ASGS 2025 boundary, all 150 divisions incl. Bullwinkel):* `(building_approvals.dwellings_approved_12m / mobility_waits.seifa.urp_weighted) * 1000`
- **Verified Live Australian Reality:**
  - **Highest household density / crowding:** `Werriwa NSW` (**3.30** persons/dwelling), `Lingiari NT` (**3.25**), `Calwell VIC` (**3.19**), `Blaxland NSW` (**3.15**), `Holt VIC` (**3.12**) vs. inner-city single/couple hubs `Macnamara VIC` (**2.01**), `Melbourne VIC` (**2.02**), `Sydney NSW` (**2.03**).
  - **11x gap in per-capita home building:** `Moncrieff QLD` (**27.8** approvals/1k residents), `Pearce WA` (**25.6**), `Hume NSW` (**22.9**), `Longman QLD` (**22.6**), `Hawke VIC` (**20.6**) vs. `Casey VIC` (**2.50**), `Mackellar NSW` (**2.51**), `Wentworth NSW` (**2.65**), `Robertson NSW` (**2.91**), `Parkes NSW` (**2.93**).

#### 2. Income/Advantage vs. Dwellings: The High-Rent Low-Build Exclusionary Gap & Missing-Middle Share
- **Formulas:**
  - *High-Rent Supply Bottleneck:* Divisions with `physical_housing.high_rent_pct >= 25%` ranked by lowest `building_approvals.approvals_per_1000_dwellings` (paired with `mobility_waits.da_wait_times.median_days` & unused `pre_lodgement_median_days`).
  - *Missing-Middle Townhouse Share:* `building_approvals.townhouses_approved_12m / building_approvals.dwellings_approved_12m * 100`
- **Verified Live Australian Reality:**
  - Across SEIFA IRSAD deciles, middle-ring **Decile 5** carries the heaviest national building load (**26.51** median approvals/1k dwellings), while **Deciles 6-9** lag at **16.18-16.92/1k** even as rent stress climbs to **23.1%**.
  - Inside affluent **Decile 10**, CBD apartment hubs lift the decile median (`22.86/1k`), masking extreme leafy-suburb bottlenecks: `Wentworth NSW` (**68.3%** high-rent, only **6.81** approvals/1k = 409 dwellings), `Mackellar NSW` (**63.1%** high-rent, **7.98/1k**), `Kingsford Smith NSW` (**51.1%** high-rent, **8.81/1k**), `Kooyong VIC` (**11.16/1k**), `Goldstein VIC` (**11.32/1k**), and `Warringah NSW` (**65.8%** high-rent, **11.78/1k**).
  - **Missing-Middle Townhouses** (`townhouses_approved_12m`) spotlight infill leaders hidden inside aggregate higher-density stats: `Hughes NSW` (**55.7%** townhouses), `Maribyrnong VIC` (**54.7%**), `Hotham VIC` (**48.9%**), `Banks NSW` (**46.6%**), `Boothby SA` (**44.9%**).
  - **Hidden Pre-Lodgement DA Lag (NSW):** Before a council's statutory clock even starts, `pre_lodgement_median_days` adds another **11.5-14.0 median days** on top of long assessments in `Hughes` (**14.0d** pre-lodgement + **83.0d** assessment), `Werriwa` (**13.5d** + **94.0d**), and `Cook` (**11.5d** + **81.5d**).

#### 3. Cost of Living vs. Population vs. Income: Concession-Card Reliance & Triple Cost Exposure
- **Formulas:**
  - *Concession-Card Population Reliance:* `(equity_survival.health_care_card + low_income_card + pension_concession_card) / mobility_waits.seifa.urp_weighted * 100` (all 3 card counts currently unused!).
  - *Commonwealth Rent Assistance (CRA) Coverage of Renters:* `equity_survival.rent_assistance / physical_housing.rented_dwellings * 100`
  - *Cost-of-Living Cushion vs. Exposure:* Combine `high_rent_pct` + `car_locked_worker_pct` (fuel/toll exposure) minus `solar_kw_per_dwelling` & `battery_kwh_per_dwelling` (household bill insulation).
- **Verified Live Australian Reality:**
  - **5.6x divide in concession-card reliance:** `Hinkler QLD` (**47.5%** of residents), `Cowper NSW` (**41.0%**), `Spence SA` (**40.6%**), `Braddon TAS` (**38.3%**) vs. `Warringah NSW` (**8.5%**), `Bradfield NSW` (**9.0%**), `Wentworth NSW` (**10.1%**).
  - **CRA vs. High-Rent Exclusion:** In regional divisions (`Lyne`, `Wright`, `Hinkler`, `Cowper`), CRA recipients equal **100-114%** of rented dwellings (reflecting multiple eligible individuals/share-houses), whereas in Australia's highest-rent job centres (`Sydney` **12.3%**, `Wentworth` **16.9%**, `Melbourne` **17.0%**), CRA covers only ~1 in 6 to 1 in 8 rented dwellings despite **54-68%** of renters paying `$550+/week`.

#### 4. Car-Locked Commuter Vulnerability (Work-From-Home Flexibility vs. Forced Car Commuting)
- **Formula:** `car_locked_worker_pct = (1 - mobility_waits.commute.wfh_pct / 100) * mobility_waits.commute.car_pct` (percentage of *all* working residents who cannot work from home and commute by private motor vehicle).
- **Verified Live Australian Reality:**  
  Exposes a **5x gap in workplace flexibility and transport-cost vulnerability**:
  - **Most car-locked:** `Hinkler QLD` (**87.6%** of all workers drive; only `7.0%` WFH, `4.3%` transit/active), `Spence SA` (**87.5%**; `5.9%` WFH), `Herbert QLD` (**86.9%**), `Braddon TAS` (**86.7%**), `Groom QLD` (**85.8%**).
  - **Most flexible / transit-served:** `Sydney NSW` (**17.3%** car-locked; `58.7%` WFH, `55.4%` transit/active), `Melbourne VIC` (**21.5%**), `Wentworth NSW` (**24.9%**), `Grayndler NSW` (**25.5%**).

#### 5. Credential-Rich, Asset-Poor Divergence (`SEIFA IEO - IER`)
- **Formula:** `mobility_waits.seifa.ieo_score - mobility_waits.seifa.ier_score` (Education & Occupation minus Economic Resources, paired with `physical_housing.rented_pct` and `owned_outright_dwellings / total_dwellings`).
- **Verified Live Australian Reality:**  
  Reveals two structurally opposite kinds of Australian electorates that composite `IRSAD` blends together:
  - **Credential-rich, asset-poor renter hubs (`IEO >> IER`):** `Melbourne VIC` (**+282.5** pts: `IEO 1147.4` vs `IER 864.9`, `63.0%` renters, `15.7%` owned outright), `Sydney NSW` (**+251.6**, `64.2%` renters, `13.8%` owned outright), `Macnamara VIC` (**+198.9**), `Brisbane QLD` (**+148.7**).
  - **Asset/house-rich, trades & outer-suburban belts (`IER >> IEO`):** `Hume NSW` (**-107.4** pts: `IER 1093.8` vs `IEO 986.4`, `20.6%` renters), `Canning WA` (**-106.0**), `Wright QLD` (**-96.1**), `Hunter NSW` (**-91.3**), `Pearce WA` (**-88.2**).

#### 6. Renter Clean-Energy Exclusion & Battery-to-Solar Attachment Gap
- **Formulas:**
  - *Battery-to-Solar Attachment %:* `physical_energy.battery_installs_total / physical_energy.solar_installs_total * 100`
  - *Renter Solar Split-Incentive Gap:* Plot `physical_housing.rented_pct` against `physical_energy.solar_kw_total / physical_housing.total_dwellings`.
- **Verified Live Australian Reality:**
  - **5.7x battery inequality:** Affluent metro electorates lead battery attachment (`Bradfield NSW` **28.6%**, `Bennelong NSW` **26.9%**, `Mitchell NSW` **26.7%**, `Berowra NSW` **26.6%**), while regional solar giants lag (`Lingiari NT` **5.0%**, `Solomon NT` **5.9%**, `Hinkler QLD` **5.9%**, `Flynn QLD` **6.1%** despite `51,361` solar installs!).
  - **10-15x renter rooftop solar exclusion:** Highest-renter divisions (`Melbourne` `63.0%` renters -> **0.42 kW/dw**, `Sydney` `64.2%` -> **0.48 kW/dw**, `Macnamara` `51.5%` -> **0.53 kW/dw**) vs. lowest-renter owner-occupier divisions (`Mayo SA` `16.9%` renters -> **6.83 kW/dw**, `Berowra NSW` `16.3%` -> **5.04 kW/dw**).

#### 7. Youth Opportunity Divide (Youth Allowance JobSeeker vs. Student Mix)
- **Formula:** `equity_survival.youth_allowance_other / (youth_allowance_other + youth_allowance_student) * 100`
- **Verified Live Australian Reality:**  
  An **18x regional-vs-metro divide** in whether young people receiving Youth Allowance are supported to study or trapped in job-search payments:
  - **JobSeeker-dominated:** `Lingiari NT` (**97.9%** jobseeker: `3,195` vs `70` students), `Durack WA` (**90.9%**), `Kennedy QLD` (**87.7%**), `Parkes NSW` (**86.1%**), `Flynn QLD` (**84.6%**).
  - **Student-dominated:** `Kooyong VIC` (**5.5%** jobseeker: `105` vs `1,805` students), `Bradfield NSW` (**6.0%**), `Bennelong NSW` (**7.6%**), `Ryan QLD` (**8.2%**), `Berowra NSW` (**9.1%**).

#### 8. Industrial Pollutant Density (`NPI / 100 km²`) & EPBC Clean-vs-Fossil Transition Balance
- **Formulas:**
  - *Urban Industrial Exposure:* `health_env_integrity.npi_facilities.facility_count / divisions_dataset.area_sqkm * 100`
  - *EPBC Transition Balance:* `epbc_referrals.category_counts["Renewable Energy / Grid"]` vs. `["Mining / Fossil Fuels"]`
- **Verified Live Australian Reality:**
  - **Highest industrial pollutant density per 100 km²:** `Fraser VIC` (**92.3** facilities/100 km²), `Melbourne VIC` (**80.8**), `Kingsford Smith NSW` (**67.2**), `Isaacs VIC` (**67.0**), `Hotham VIC` (**65.7**).
  - **Clean-energy vs. fossil EPBC frontlines:** `Maranoa QLD` (**35** renewable vs. **2** mining), `Farrer NSW` (**30** vs. **3**), `Flynn QLD` (**32** vs. **15**), `New England NSW` (**24** vs. **8**) vs. `Durack WA` (**19** renewable vs. **34** mining).

#### 9. Disability Safety-Net Coverage (`DSP / Census Core-Activity Need`) & Community vs. State Social Housing Mix
- **Formulas:**
  - *DSP-to-Core-Need Ratio:* `equity_survival.disability_support_pension / mobility_waits.disability.need_assistance_count * 100` (contextualized by `age_pension`, since age-65+ core-activity need is served via Aged Care/Age Pension rather than DSP).
  - *Community Share of Social Housing:* `physical_housing.community_housing_dwellings / physical_housing.social_housing_dwellings * 100` (reaches **46-56%** in NSW seats like `Berowra`, `Bradfield`, `Cowper`, `Lyne`, `Macquarie` vs. `<15%` in states relying on direct public housing).

#### 10. Corporate Public-Accountability Cross-Checks & 1-Click Constituent Action
- Surface **17 individual MP AEC donation returns** (`money_and_da.aec.mp_returns`), **3-year party funding & debt trends** (`by_year`, `latest_year_debts_aud`), **6 of top 40 AusTender federal contractors paying `$0` ATO income tax** (`ato_tax_transparency.austender_abn_matches`), **27 major NGER carbon emitters overlapping 2+ registers** (`ATO` + `AusTender` + `AEC`), WGEA **`workforce_women_pct` & base-salary GPG**, and **direct MP contact links** (`mp_email` / `mp_website` / `mp_contact_form`) from `parliament_direct.json`.

---

### Tier 2: High-Impact Single-Script Ingests from Our Already-Verified Wave 2 Catalogs

Each pipeline below uses **100% keyless `HTTP 200` endpoints already verified in `config/sources_wave2_*.json`**:

1. **Population vs. Dwellings & Income Distribution (`pipeline/ingest_wave4_income_population.py`):**  
   Ingest ABS native CED `C21_G33_CED` (weekly household income brackets -> exact P80/P20 income inequality & low-income `<$800/wk` share), `C21_G43_CED` (unemployment & labour participation), `C21_G07_CED` (First Nations), `C21_G13_CED` (CALD), plus **ATO 2023-24 Individual Tax Stats by Postcode** (mean/median taxable income, salary/wages, **net rental loss / negative gearing**, super) and **ATO HELP/HECS 2025-26** student debt.
2. **Real Commuter Transit Frequency & Fare Burden (`pipeline/ingest_wave4_gtfs_mobility.py`):**  
   Parse keyless static GTFS ZIPs for **SEQ TransLink (+ 50c fares)**, **VIC PTV (+ MR4 `% ontime`/`% cancelled` CSVs)**, **Adelaide Metro**, and **Transperth** to compute **stops with <=15-min peak headways per 1,000 dwellings** and **weekend service drop-off %**, paired with QLD TMR 1km road roughness, VIC AusRAP safety stars, and BITRE road fatalities.
3. **Education & School Equity Access (`pipeline/ingest_wave4_schools.py`):**  
   Ingest the keyless **ACARA 2025 National School Bundle** (`School Profile 2025.xlsx`, `School Location 2025.xlsx`, `Enrolments by Grade 2025.xlsx` -> ~9,600 schools spatially joined onto all 150 divisions) to compute **public vs. private enrolment share**, **median school ICSEA**, **ICSEA spread (local school segregation!)**, and **enrolments per local school**.
4. **NDIS Disability Support & Thin-Market Supply (`pipeline/ingest_wave4_ndis.py`):**  
   Ingest fresh **30 September 2026 NDIS Participants & Plan Budgets CSV** (`7.0 MB`) + **Active Providers CSV** (`4.0 MB`) and divide active providers by participants and by ABS `C21_G18_CED` core-activity need to pinpoint regional disability-support deserts.
5. **Everyday Civic Third-Places & Accessible Amenities (`pipeline/ingest_wave4_amenities.py`):**  
   Combine **National Public Toilet Map daily CSV** (accessible/MLAK & Changing Places per 10k residents), **Geofabrik Australia OSM PBF** (parks, libraries, public pools, community centres, protected cycleways per 10k residents across all 150 divisions), **SLQ 2026 QLD Libraries** (weekly opening hours & visits), **VIC Sport & Rec Facilities**, and **Brisbane Parks** (`shape_area` m² green space per dwelling).
6. **Public Service Outcomes, Water, Grid Reliability & Safety (`pipeline/ingest_wave4_resilience_safety.py`):**  
   Pair **PC RoGS 2026 CSVs** (ambulance response p90, homelessness turn-aways, social housing waitlists) + **PC Closing the Gap 2026** + **AER DNSP `SAIDI`/`SAIFI`** power outage minutes + **AEMO `CDEII`** grid carbon intensity + **BOM Water Data Online** + **QPS / NSW BOCSAR / VIC CSA** sub-state recorded crime rates (~78% of Australia).

---

### Tier 3: Next-Horizon Combinations (Living & Working Affordability)

Combining this audit with `@scout`'s parallel Wave 3 housing/wages discovery unlocks the three deepest questions citizens actually ask about daily life:

1. **Population Growth vs. Physical Building Adequacy (Are We Keeping Up?):**  
   Pair **ABS Annual ERP SA2 population growth** (5-year & 1-year net people added per division) with **ABS `BA_SA2` 12-month dwelling approvals** (divided by local `persons_per_dwelling` from Tier 1) and **ABS unoccupied private dwellings** -> a direct **Housing Surplus / Deficit Ratio** (`new_homes_built / new_households_formed`) showing which divisions are falling behind their own growth.
2. **Essential-Worker "Can You Live Where You Work?" Index:**  
   Pair **Fair Work National Minimum Wage & Award benchmarks** (hospitality, retail, aged care, early childhood, nursing, teaching) + **ABS Employee Earnings by Industry/Occupation** + **ABS Place-of-Work / Distance-to-Work tables** with **state open rental bond median rents** & **ABS `C21_G02_CED` median rent/mortgage** -> directly computing what share of a worker's gross wage goes to a local 1- or 2-bedroom rental (against the 30% housing-stress threshold) and how many kilometres local essential workers are forced to commute.
3. **Real Household Living-Cost Squeeze (`Cost of Living vs. Population vs. Income`):**  
   Combine **ABS Selected Living Cost Indexes (SLCI)** (employee vs. age-pensioner vs. transfer-recipient households) + **RBA `F5`/`F6` new vs. outstanding mortgage rates** + **ATO postcode taxable income & negative-gearing net rental losses** + **CER rooftop solar/battery household bill savings** + **car-locked commuter fuel/toll exposure** -> an honest, transparent picture of whether household purchasing power and physical security are moving forward or backwards in every Australian electorate.
