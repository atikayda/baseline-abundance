# openabundance.au (`baseline-abundance`)

An open-source Australian civic explainer and interactive public-record map covering all **150 federal electorates** ([openabundance.au](https://openabundance.au)).

The project pairs an Australian guide to universal baseline abundance (`/`) with a **51-layer** interactive electorate map (`/map`) built directly from **21 official Australian public datasets**, with every figure, vote, speech, contract, school, and council planning application linked back to its primary source.

**Open-Data Policy:** Every pipeline script downloads directly from public Australian government and statutory data releases (no commercial real-estate scraping, no private paywalls, reproducible on the Python 3 standard library).

---

## Features

- **Explainer Homepage (`/`):** Overview of universal baseline abundance, five physical essentials (housing, food, clean power & water, healthcare, open tools), practical bottlenecks, short-term cycles vs. multi-decade building horizons, global benchmarks with trade-offs, live Australian worker rent affordability, headline vs. primary measures, GP/Medicare & Education/Schools gradients, and non-partisan FAQs — every figure linked directly to `/map`.
- **51-Layer Live Australia Map (`/map`):**
  - Opens to an overall **"How Are We Doing?" Physical Baseline Index (0–100)** across all 150 electorates (combining Housing, Clean Energy, Health, Economic/Social Floor, and Mobility/Environment with live user-adjustable weights).
  - Backed by **21 official Australian datasets** (ABS, ACARA, Productivity Commission RoGS, DoHDA NHWDS, AIHW, RBA, ATO, CER, DSS, DEWR/JSA SALM, Fair Work Commission, Services Australia, DCCEEW, WGEA, OAIC, AEC, AusTender, APH, OpenAustralia, and open state/council rental-bond & DA portals) covering housing approvals, 9-group worker rent affordability, 2021–2026 state housing inflation vs. wages, 9,755 schools (ICSEA, public vs. private gaps, student-teacher ratios), GP supply & gap fees, avoidable deaths, taxable incomes & landlord negative gearing, unemployment vs. JobSeeker, concession cards, solar/batteries, hospitals, commute modes, emissions, and parliamentary records.
  - **Clipped Sub-Division Local Heat-Map:** Selecting any electorate overlays a smooth Inverse-Distance-Weighted (IDW) local gradient clipped strictly inside the electorate border across **2,454 SA2s, 2,635 postcodes, 331 SA3s, and 9,755 schools**, paired with a **Local Spread** card in the drawer so internal pockets of disadvantage are not masked by a seat average.
  - **Pure Vector SVG default** (ABS ASGS 2025 boundaries with inter-state borders and capital/major city labels) plus an optional **OpenStreetMap (ODbL)** toggle — no proprietary map vendors.
  - **Responsive Desktop & Mobile Slide-Over UX:** Full-screen map on mobile with slide-over layer controls and bottom-peek electorate drawer.
  - **5-Tab Electorate Drawer:** Physical Reality (5-pillar scorecard, Local Spread, 9-group rent affordability, state housing inflation, Education & Schools, Health/GP access, population vs. approvals & DA wait times), 2026 House Votes (with speech-vs-bills attention audit), local SQLite FTS5 Hansard search, Money & Integrity (AEC, AusTender, ATO personal & corporate tax, negative gearing, WGEA, NGER, OAIC), and Council DAs.
- **Accessible & Shareable:** Interactive hover/tap `i` glossary icons for civic/agency abbreviations, plus `# Link` / `Copy Link` deep links across every section, benchmark, FAQ, map layer, electorate, drawer tab, and card.
- **Zero Python Dependencies:** Both the web server (`server/app.py`) and all ingestion pipelines (`pipeline/*.py`) run strictly on the Python 3 standard library.

---

## Quick Start

Prebuilt processed JSON datasets are included in `data/processed/`, so the site runs immediately with **no API keys and no `pip install`**.

### Run locally with Python 3

```bash
python3 server/app.py
```

Then open [http://127.0.0.1:8770](http://127.0.0.1:8770) (`/` is the explainer; `/map` is the live map). Override host/port with `HOST=0.0.0.0 PORT=8770`.

### Run with Docker Compose

```bash
docker compose up --build
```

### Optional Environment Variables

The web server and all direct ingestion scripts run without API keys. Only one optional environment variable is used at runtime (and `THEYVOTE_KEY` is only needed if re-running the legacy `pipeline/fetch_all.py` sync):

| Variable | Purpose |
| --- | --- |
| `OPENAUST_KEY` | Optional live OpenAustralia API fallback for the secondary Hansard search button (`server/app.py`; primary search uses local SQLite FTS5 with no API key) |

---

## Rebuilding Datasets (`pipeline/`)

All ingestion scripts use the Python 3 standard library, query official public endpoints directly, and cache upstream downloads under `data/cache/` (git-ignored).

```bash
# Core official datasets (ABS, ACARA, PC RoGS, DoHDA, AIHW, RBA, ATO, CER, DCCEEW, DSS, JSA SALM, WGEA, OAIC, AEC, AusTender, APH, State Bonds & DAs)
python3 pipeline/ingest_aph_handbook.py
python3 pipeline/ingest_physical_housing.py
python3 pipeline/ingest_physical_energy.py
python3 pipeline/ingest_building_approvals.py
python3 pipeline/ingest_national_das.py
python3 pipeline/ingest_moreton_da.py
python3 pipeline/ingest_health_env_integrity.py
python3 pipeline/ingest_medicare_health.py         # -> data/processed/medicare_health.json (NHWDS 2025 GPs, AIHW Medicare gap fees, AIHW MORT avoidable deaths)
python3 pipeline/ingest_aec_donations.py
python3 pipeline/ingest_austender.py
python3 pipeline/ingest_wave3_equity_survival.py
python3 pipeline/ingest_wave3_mobility_waits.py
python3 pipeline/fetch_housing_living_floor.py     # -> data/processed/housing_living_floor.json (9-group rent affordability, state housing inflation vs wages, RBA F5/F6, ERP, state bonds)
python3 pipeline/fetch_income_labour.py            # -> data/processed/income_and_labour.json (ATO FY 2023-24 incomes & negative gearing, JSA SALM Jun-26 unemployment, DSS JobSeeker & concession ratios)
python3 pipeline/build_headline_vs_reality.py      # -> data/processed/headline_vs_reality.json (ABS LF_UNDER, BUILDING_ACTIVITY, ANA_AGG, LCI vs WPI, bond vs CPI rent gap)
python3 pipeline/fetch_education.py                # -> data/processed/education.json (ACARA 2025 9,755 schools, ABS Census G15/G16/G49, PC RoGS 2026 Part B)
python3 pipeline/build_subdivision_index.py        # -> data/processed/subdivision_index.json (2,454 SA2s, 2,635 postcodes, 331 SA3s, 9,755 schools for clipped local heat-maps)

# Local Hansard XML -> SQLite FTS5 index (data/processed/hansard_fts.sqlite, git-ignored) + 2026 votes & attention audit
python3 pipeline/ingest_openaustralia_xml.py
python3 pipeline/build_direct_votes.py
python3 pipeline/build_attention_audit.py
```

---

## Repository Structure

```text
baseline-abundance/
├── Dockerfile & compose.yaml       # Non-root python:3.12-slim container setup
├── config/                         # Benchmark definitions & open-data source registries
├── data/
│   ├── cache/                      # Git-ignored raw upstream caches
│   └── processed/                  # 20 processed JSON/GeoJSON datasets (+ local hansard_fts.sqlite = 21 health-checked datasets)
├── docs/                           # Source discovery notes & benchmark references
├── pipeline/                       # Pure-stdlib ingestion & aggregation scripts
├── server/
│   └── app.py                      # Threading HTTP server, static routes & local FTS5 / API proxy
└── web/
    ├── guide.html, guide.css, guide-links.js  # Explainer homepage (/)
    ├── index.html, style.css, app.js          # 51-layer Live Australia Map & local heat-map (/map)
    └── glossary.js, glossary.css              # Interactive hover/tap abbreviation glossary
```

---

## Licences & Data Attribution

### Code Licence
Source code in this repository is licensed under the **MIT License** (see [`LICENSE`](LICENSE)).

### Upstream Public Data Licences
Third-party public datasets remain governed by their respective upstream licences and attribution requirements. Notably, **OpenAustralia Hansard XML is licensed under `CC BY-NC-ND 3.0 AU`**, which applies independently of this repository's MIT code licence.

| Source | Data Used | Licence |
| --- | --- | --- |
| **ABS (ASGS 2025, Census 2021 G01/G02/G15/G16/G18/G36–G40/G49/G62, BA_SA2, BUILDING_ACTIVITY, LF_UNDER, ANA_AGG, SEIFA 2021, ERP, RES_DWELL, CPI, WPI, LCI, AWE, Employee Earnings)** | Electorate polygons, housing stress/tenure, rent/mortgage medians, dwelling counts, population growth, building approvals & completions, labour underutilisation, GDP per capita, state dwelling prices vs. rents & wages, living-cost indexes, earnings benchmarks, Year 12 & tertiary education attainment, commute modes, disability need, SEIFA IRSAD/IEO/IER | CC BY 4.0 |
| **ACARA (School Profile & School Location 2025)** | All 9,755 Australian schools (4.17M FTE students): sector split, weighted mean ICSEA, public vs. non-government ICSEA gap, SEA quarters, student-to-teacher ratios, Indigenous & LBOTE shares | CC BY 4.0 |
| **Productivity Commission (RoGS 2026 Part B)** | State & national government recurrent school funding per student (Federal vs. State, public vs. non-government), Year 7/8–12 retention, preschool enrolment, and median 50-hour centre-based childcare fees | CC BY 4.0 |
| **Reserve Bank of Australia (RBA F5 & F6)** | Indicator and actual owner-occupier/investor housing lending rates | RBA Public Statistics |
| **Clean Energy Regulator (CER)** | Postcode rooftop solar & home battery installations (SRES); 2024–25 corporate emissions (NGER) | CC BY 4.0 |
| **AIHW & DoHDA (MyHospitals, Medicare PHC 19, MORT 2020–24, NHWDS 2025)** | Public hospital locations, ED & elective surgery wait times, SA3 Medicare GP & specialist gap fees, employed specialist GP Clinical FTE & workload, and age-standardised Potentially Avoidable Deaths | CC BY 4.0 |
| **Department of Social Services (DSS) & Services Australia** | Quarterly Rent Assistance, JobSeeker, DSP, pension & concession-card counts by electorate; Sept 2026 statutory payment & CRA rates | CC BY 2.5 AU / Commonwealth Public Record |
| **DEWR / Jobs and Skills Australia (SALM)** | Small Area Labour Markets (Jun 2026) SA2 unemployment & labour force mapped to all 150 divisions | CC BY 4.0 |
| **Fair Work Commission** | 2026 National Minimum Wage statutory rate | Commonwealth Public Record |
| **State Open Rental Bonds & Sales (NSW Fair Trading, VIC DFFH, SA CBS, Land Services SA)** | Live 2026 market rent medians (94 divisions direct + 56 ABS CPI-indexed) and SA Q3 2026 median house sales | CC BY 4.0 / Direct Public Registers |
| **DCCEEW** | EPBC Act environmental referrals & National Pollutant Inventory (NPI) facilities | CC BY 4.0 |
| **Workplace Gender Equality Agency (WGEA)** | 2024–25 employer gender pay gaps (matched by ABN to AusTender suppliers) | CC BY 3.0 AU |
| **AEC Transparency Register** | Annual political party receipts & donor disclosures | CC BY 4.0 |
| **AusTender (OCDS)** | Federal procurement contract notices & supplier totals | CC BY 4.0 |
| **ATO & OAIC** | FY 2023–24 individual taxation statistics (postcode taxable incomes, landlord interest deductions, negative gearing, HELP debt), Corporate Tax Transparency reports & federal FOI statistics | CC BY 3.0 AU |
| **Parliament of Australia (APH)** | Parliamentary Handbook profiles, portfolios, and Register of Interests links | Commonwealth of Australia / CC BY 4.0 |
| **OpenAustralia / ParlParse XML** | Verbatim House Hansard speeches & 2026 floor divisions | CC BY-NC-ND 3.0 AU / CC BY-SA 2.5 AU |
| **Direct State & Council DA Portals** | NSW OnlineDA (128 councils), VIC SPEAR (82 councils) & City of Melbourne, QLD Brisbane / Moreton Bay / Logan / Sunshine Coast / Townsville, SA PlanSA, WA DPLH SLIP, ACT ACTmapi, NT NTLIS, TAS Launceston & Clarence — queried directly (zero PlanningAlerts API calls). Scrapers for VIC SPEAR, Logan, Sunshine Coast, NT NTLIS, Launceston & Clarence are ported from OpenAustralia Foundation's open-source [`planningalerts-scrapers`](https://github.com/planningalerts-scrapers). | CC BY 4.0 / Direct Public Registers |
| **OpenStreetMap & Leaflet** | Optional street-context map tiles & vector rendering library | ODbL / BSD-2-Clause |
