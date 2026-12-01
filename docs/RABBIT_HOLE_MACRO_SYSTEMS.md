# Whole-of-Society Macro Systems & Survival KPI Tree (`openabundance.au`)

*Wave 2C Discovery Report — Live-probed 1–2 December 2026 (`config/sources_wave2_macro.json`)*

Zooming out from individual council DAs and parliamentary votes, this document maps the **whole-of-civilization KPI tree** required to measure whether Australia is moving toward **universal baseline abundance** — or sliding into ecological, social, fiscal, or infrastructural fragility.

Every endpoint listed in Tiers 1 and 2 was **live-probed via HTTP** on 1–2 December 2026. Section 4 explicitly documents **structural transparency blind spots** where Australian governments either hide data behind PDFs/WAFs, publish at 3–5 year lags, or fail to collect electorate-level data altogether.

---

## 1. The Whole-of-Civilization KPI Tree (8 Macro Systems)

```mermaid
flowchart TD
    ROOT["Universal Baseline Abundance (openabundance.au)"]
    S1["1. Whole-of-Gov Performance\n(PC RoGS 2026 CSVs, Closing the Gap 2026, ABS Wellbeing)"]
    S2["2. Water, Food & Biosphere\n(BOM SOS2, ALA API, QLD SLATS, ABS Ag, ABARES, AIMS)"]
    S3["3. Homelessness & Social Floor\n(DSS Payments by CED, AIHW/RoGS SHS, ABS Income CED)"]
    S4["4. Disasters, Insurance & Grid\n(AER SAIDI/SAIFI, BOM Climate, GA Hazards, ACCC)"]
    S5["5. Mental Health & Aged Care\n(ABS Mortality SDMX, RoGS Sec 10/13/14, AIHW GEN)"]
    S6["6. Education, Trades & Youth Debt\n(ATO HELP 2025-26, ATO Postcode Tax, RoGS School/VET)"]
    S7["7. Safety, Justice & Trust\n(QPS Monthly CSV, NSW BOCSAR Postcode, VIC CSA 2026)"]
    S8["8. Digital Sovereignty & Access\n(Mobile Black Spot ArcGIS, ACCC NBN Speeds)"]

    ROOT --> S1
    ROOT --> S2
    ROOT --> S3
    ROOT --> S4
    ROOT --> S5
    ROOT --> S6
    ROOT --> S7
    ROOT --> S8
```

### Headline Game-Changing Discoveries (Highest Impact Per Line of Code)

1. **DSS Payments by Commonwealth Electoral Division (`data.gov.au`, CC BY 2.5 AU, HTTP 200 CSV — Updated Nov 15, 2026 through `2026-09`)**:
   - **Zero spatial interpolation needed.** Direct quarterly CSV (`1,201` rows) keyed natively by `CED_CODE_2024` / `CED_2024` across all **150 federal electorates** with **25 income-support columns**: `JobSeeker Payment`, `Commonwealth Rent Assistance`, `Disability Support Pension`, `Age Pension`, `Parenting Payment Single`, `Youth Allowance (other / student)`, `Carer Payment`, `Low Income Card`, `Health Care Card`, `ABSTUDY`, `Special Benefit`.
   - Instantly turns every electorate drawer into a real-time **Economic Security & Social Floor** monitor updated quarterly!
2. **Productivity Commission RoGS 2026 Complete CSV Suite (`assets.pc.gov.au`, CC BY 4.0, HTTP 200 — 23 Normalized CSV Datasets)**:
   - Unlike legacy Excel-only reports, RoGS 2026 publishes clean machine-readable CSVs across **18 whole-of-government survival domains** in one uniform schema:
     - **Emergency & Health:** Ambulance response times (`Section 11`), Fire/Emergency (`Section 9`), Primary & Community Health (`Section 10`), Public Hospitals (`Section 12`), Mental Health (`Section 13`).
     - **Care & Shelter Floor:** Aged Care (`Section 14`), Disability (`Section 15`), Child Protection (`Section 16`), Youth Justice (`Section 17`), Social Housing (`Section 18`), Specialist Homelessness Services (`Section 19`).
     - **Capability & Justice:** Early Childhood (`Section 3`), Schools (`Section 4`), VET/Trades (`Section 5`), Police (`Section 6`), Courts (`Section 7`), Corrective Services (`Section 8`).
3. **Productivity Commission *Closing the Gap* 2026 (`assets.pc.gov.au`, CC BY 4.0, HTTP 200 — 34 CSV/XLSX files)**:
   - Direct machine-readable CSVs for all **19 socio-economic survival targets** (life expectancy, healthy birthweight, housing overcrowding, suicide reduction, youth detention, incarceration, digital inclusion) published July 2026.
4. **ABS SDMX Macro API (`data.api.abs.gov.au`, CC BY 4.0, HTTP 200 — 36 Non-Census Macro Dataflows Verified)**:
   - Keyless real-time SDMX feeds for `CPI` (`2.0.0`), `CPI_M` (monthly food/insurance/housing inflation), `WPI` (`1.2.0` wages), `LCI` (`1.0.0` pensioner & transfer-recipient living costs), `LF_UNDER` (`1.0.1` underemployment), `PROV_MORTALITY_CAUSE` (`1.0.0` monthly mortality by cause), `AG_BROADACRE` & `AG_HORTICULTURE` (food production), plus native CED Census income (`C21_G33_CED`) and labour (`C21_G43_CED`).
5. **ATO HELP/HECS 2025–26 (`help-statistics-2006-2026.xlsx`, updated Nov 24, 2026) + ATO Taxation Statistics 2023–24 by Postcode (`ts24individual25countaveragemedianbypostcode.xlsx`)**:
   - Directly maps median/average income inequality, net rental losses (negative gearing), super balances, and student debt burdens to every Australian postcode — immediately joinable onto all 150 CEDs via our existing `poa_to_ced2025_weights.json`.
6. **Live High-Resolution Crime Feeds Covering ~78% of Australia's Population**:
   - **QLD (QPS S3 CSV)**: Live HTTP 200 CSV updated through **October 2026 (`OCT26`)** — `24,180` rows × `94` offence columns by LGA.
   - **NSW (BOCSAR Azure Blob ZIP)**: Live HTTP 200 `PostcodeData.zip` & `SuburbData.zip` — directly joinable to all 46 NSW federal divisions.
   - **VIC (Crime Statistics Agency)**: Live HTTP 200 — 34 XLSX datasets through **Year Ending June 2026**.

---

## 2. Readiness Classification

### Tier A — Keyless HTTP 200 Ready Today (Direct CSV / JSON / SDMX / GeoJSON — Zero Extra Dependencies)

| Macro System | Source | Verified Endpoint / Protocol | Join Key | Freshness |
| :--- | :--- | :--- | :--- | :--- |
| **1. Whole-of-Gov** | PC RoGS 2026 Suite (18 sectors) | `assets.pc.gov.au/2026-*/rogs-2026*-dataset*.csv` (`HTTP 200`) | `state`, `remoteness` | Jan–Jun 2026 |
| **1. Whole-of-Gov** | PC Closing the Gap 2026 (19 targets) | `assets.pc.gov.au/2026-07/adcr-2026-ctg*-dataset*.csv` (`HTTP 200`) | `state`, `remoteness` | Jul 2026 |
| **2. Water / Food / Bio** | ABS CPI / CPI_M / WPI / LCI / Agriculture | `data.api.abs.gov.au/rest/data/ABS,{CPI,WPI,LCI,AG_BROADACRE}` (`HTTP 200`) | `state`, `quarter` | Live 2026 |
| **2. Water / Food / Bio** | BOM Water Data Online | `bom.gov.au/waterdata/services?service=SOS&version=2.0` (`HTTP 200`) | `station_id`, `basin`, `lat/lng` | Live |
| **2. Water / Food / Bio** | Atlas of Living Australia (ALA) | `biocache-ws.ala.org.au/ws/occurrences/search` (`HTTP 200`) | `wkt_polygon`, `CED`, `lat/lng` | Live |
| **2. Water / Food / Bio** | QLD SLATS Land Clearing | `data.qld.gov.au/.../2022_2023_01_clearing_qld.csv` (`HTTP 200`) | `bioregion`, `catchment`, `LGA` | 2022–23 (Aug 2025) |
| **3. Social Floor** | **DSS Payments by CED** | `data.gov.au/.../dss-benefit-...-2024-ced-september-2026.csv` (`HTTP 200`) | **`CED_CODE_2024` (150 divs!)** | **Sep 2026** |
| **3. Social Floor** | ABS Census Income & Labour (CED) | `data.api.abs.gov.au/rest/data/ABS,{C21_G33_CED,C21_G43_CED}` (`HTTP 200`) | **`CED`** | Census 2021 |
| **3. Social Floor** | Homelessness Unmet Demand (RoGS/AIHW) | `assets.pc.gov.au/2026-01/rogs-2026-partg-section19-homelessness-services-dataset.csv` (`HTTP 200`) | `state`, `remoteness` | 2024–25 (Jan 2026) |
| **4. Climate / Disasters** | BOM National Climate Time Series | `bom.gov.au/web01/ncc/www/cli_chg/timeseries/{tmean,rain}/0112/aus/latest.txt` (`HTTP 200`) | `year`, `region` | 1900–present |
| **4. Climate / Disasters** | Geoscience Australia Earthquakes WFS | `earthquakes.ga.gov.au/geoserver/earthquakes/wfs?...application/json` (`HTTP 200`) | `lat/lng`, `CED` | Live 7d |
| **5. Health / Aged Care** | ABS Provisional Mortality & Causes | `data.api.abs.gov.au/rest/data/ABS,{PROV_MORTALITY_CAUSE,DEATHS_SUMMARY}` (`HTTP 200`) | `state`, `age`, `cause` | Live 2026 |
| **5. Health / Aged Care** | RoGS Mental Health & Aged Care CSVs | `assets.pc.gov.au/2026-01/rogs-2026-{parte-section13,partf-section14}-dataset.csv` (`HTTP 200`) | `state`, `remoteness` | Jan 2026 |
| **6. Education / VET** | RoGS School, VET & ECEC CSVs | `assets.pc.gov.au/2026-06/rogs-202606-partb-section{3,4,5}-dataset.csv` (`HTTP 200`) | `state`, `sector` | Jun 2026 |
| **7. Safety / Justice** | QPS Monthly Offence Rates by LGA | `open-crime-data.s3-ap-southeast-2.amazonaws.com/.../LGA_Reported_Offences_Rates.csv` (`HTTP 200`) | `LGA`, `month` | **Oct 2026** |
| **8. Digital Access** | Mobile Black Spot Funded Towers | `spatial.infrastructure.gov.au/server/rest/services/Mobile_Black_Spot_Program_Funded_Base_Stations/MapServer` (`HTTP 200`) | `lat/lng`, `CED` | Live |
| **8. Digital Access** | ACCC Measuring Broadband CSVs | `data.gov.au/.../mba-report-12-data-release-april-2021.csv` (`HTTP 200`) | `state`, `nbn_tech` | Apr 2021 (archive) |

### Tier B — Needs XLSX / ZIP Parsing (Keyless HTTP 200, Straightforward Stdlib `zipfile` + XML Parser)

- **ATO HELP / HECS Student Debt (`help-statistics-2006-2026.xlsx`)** — HTTP 200, updated Nov 24, 2026 (plus AASL & VSL workbooks).
- **ATO Taxation Statistics 2023–24 by Postcode (`ts24individual25countaveragemedianbypostcode.xlsx`, `ts24individual06...xlsx`, `ts24individual08...xlsx`)** — HTTP 200, 96 XLSX tables; parse via stdlib `zipfile` + `xml.etree.ElementTree` (same pattern as ATO Corporate Tax Transparency).
- **NSW BOCSAR Crime by Postcode & Suburb (`PostcodeData.zip`, `SuburbData.zip`)** — HTTP 200 Azure Blob ZIP containing clean CSVs.
- **VIC Crime Statistics Agency 2026 (`Data_Tables_Criminal_Incidents_Visualisation_Year_Ending_June_2026.xlsx` + 33 sibling workbooks)** — HTTP 200, published Sep 2026.
- **ABARES Agricultural Commodities Outlook (`daff.ent.sirsidynix.net.au/.../.xlsx`)** — HTTP 200 XLSX data tables.
- **AER Electricity Distribution Network Operational Performance (SAIDI / SAIFI)** — Portal HTTP 200 (`aer.gov.au/industry/registers/charts/operational-performance-data-electricity-distribution-networks`); underlying RIN datasets are multi-sheet Excel workbooks published per regulatory period.
- **AIHW Specialist Homelessness Services (SA3 tables), Suicide & Self-Harm Monitoring, and GEN Aged Care Data (`gen-agedcaredata.gov.au`)** — HTTP 200 (note `gen-agedcaredata.gov.au` requires TLS 1.2+/1.3; Python 3.9's older LibreSSL fails TLS handshake while `curl`/OpenSSL 3 succeeds).
- **ABS Measuring What Matters (`abs.gov.au/statistics/measuring-what-matters`)** — Responsibility transferred from Treasury to ABS; indicator pages expose CSV/XLSX downloads, while core macro indicators are cleaner to ingest directly from ABS SDMX API.

---

## 3. Structural Transparency Gaps (Where Government Hides, Lags, or Doesn't Collect Data)

Making these **data blind spots** visible inside `openabundance.au` is itself a civic-accountability feature:

1. **Property-Level Climate Uninsurability & Insurance Premium Redlining (CRITICAL GAP):**
   - Insurers hold granular flood/bushfire/cyclone risk models, yet **no public agency publishes postcode- or SA2-level home-insurance refusal rates or median premiums nationwide**.
   - Even the **ACCC Insurance Monitoring** pages return **HTTP 403 WAF blocks** to automated civic clients and publish primarily PDF reports focused on Northern Australia rather than machine-readable national CSVs.
2. **Real-Time Supermarket Margin & Food Price Gouging Data (HIGH GAP):**
   - ABS CPI gives broad food categories at capital-city level only; there is **no open public API for regional/remote grocery basket prices** (especially remote Indigenous communities where food costs 40–60% more) or wholesale-to-retail supermarket margin spreads.
3. **NBN Real-World Speeds & Regional Outage Telemetry (POST-2021 REGRESSION):**
   - ACCC stopped mirroring raw **Measuring Broadband Australia** CSVs onto `data.gov.au` after Report 12 (April 2021), and `accc.gov.au` blocks programmatic fetches (`HTTP 403`). NBN Co does not publish an open electorate-level FTTN/FTTP upgrade & outage API.
4. **National Deforestation & Real-Time Biosphere Loss (5-YEAR FEDERAL LAG):**
   - Queensland publishes satellite-verified **SLATS** clearing CSVs, and NSW has SLATS equivalents, but **Australia has no unified, annual, open national land-clearing API** — the federal *State of the Environment* report is published only once every **5 years** (2021 baseline), and **AIMS v2.0 Reef API** gates automated access behind registration (`HTTP 403` without free API key).
5. **Electorate-Level (CED) Public Hospital Waitlists, Ambulance Ramping & Aged-Care Waitlists:**
   - PC RoGS 2026 and AIHW publish ambulance response times, mental health follow-up, homelessness turnaways, and aged-care home-care waitlists primarily at **State/Territory or PHN level**, obscuring stark regional vs. inner-metro disparities across the 150 federal divisions.
6. **School-Level Funding & MySchool Equity Data (RESTRICTED ACCESS):**
   - While RoGS provides state-level school funding totals, granular school-by-school **ACARA MySchool** recurrent funding, capital grants, and ICSEA datasets require formal ACARA Data Access approval rather than keyless CC BY download.
7. **Unified National Crime & Domestic Violence API:**
   - QLD (QPS CSV), NSW (BOCSAR Postcode ZIP), and VIC (CSA XLSX) publish strong open sub-state data, whereas WA, SA, TAS, NT, and ACT publish fragmented PDFs or non-standardized summaries — forcing reliance on annual state-level ABS *Recorded Crime* tables for national comparisons.
8. **Unified National Real-Time Dam Storage JSON/CSV API:**
   - BOM's public Water Storage dashboard renders via frontend bundles while legacy JSON routes 404; programmatic extraction requires speaking verbose OGC **SOS 2.0 / WaterML 2.0 XML** (`bom.gov.au/waterdata/services`).

---

## 4. Recommended Next Ingestion Priority Order (Wave 3)

1. **`ingest_social_floor.py` (Immediate 150-Division Impact — Pure Stdlib CSV + SDMX):**
   - **DSS Payments by CED** (`Sep 2026`, all 150 divisions directly — JobSeeker, Rent Assistance, DSP, Age Pension, Parenting Payment Single, Youth Allowance!).
   - **ABS Census Income & Labour by CED** (`C21_G33_CED`, `C21_G43_CED`).
   - **ATO Taxation Statistics 2023–24 by Postcode** + **ATO HELP 2025–26** (joined via `poa_to_ced2025_weights.json`).
2. **`ingest_macro_rogs_wellbeing.py` (Whole-of-Government State & National Benchmark Spine — Pure Stdlib CSV + SDMX):**
   - **PC RoGS 2026 CSVs** (Ambulance response, Homelessness turnaways, Social housing waitlists, Mental health, Aged care, Courts/Prisons, Schools/VET) + **PC Closing the Gap 2026 CSVs** + **ABS CPI / WPI / LCI / Provisional Mortality SDMX** + **BOM National Temperature & Rainfall Time Series**.
3. **`ingest_biosphere_safety_connectivity.py` (Sub-State Physical & Safety Layers):**
   - **Mobile Black Spot Program ArcGIS** (point-in-polygon onto 150 divisions), **ALA Threatened Species counts per division**, **QLD SLATS**, and **QPS + NSW BOCSAR + VIC CSA** crime rates mapped to electorates.
