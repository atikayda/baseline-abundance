# openabundance.au (`baseline-abundance`)

An open-source Australian civic explainer and interactive public-record map covering all **150 federal electorates** ([openabundance.au](https://openabundance.au)).

The project pairs an impartial Australian guide to universal baseline abundance (`/`), a **58-layer** interactive electorate map (`/map`), and an independent **Save on Bills** household calculator (`/save`), built directly from **28 official Australian public datasets** with every figure, vote, speech, contract, school, fuel station, tariff, and planning application linked back to its primary source.

**Open-Data Policy:** Every pipeline script downloads directly from public Australian government and statutory data releases (no commercial real-estate scraping, no private paywalls, reproducible on the Python 3 standard library).

---

## Features

- **Explainer Homepage (`/`) & 10 Stand-Alone Topic Reports (`/topics/*`):**
  - `/` serves a fast-reading impartial overview of universal baseline abundance with a clickable whole-Australia baseline map card (`overall_index`), a 10-card Topic Reports directory, observed bottlenecks, short-term cycles vs. multi-decade horizons, international reference baselines, a 2026 Parliamentary teaser, and calm FAQs.
  - **10 Dedicated Topic Pages (`/topics/housing`, `/topics/medical`, `/topics/education`, `/topics/employment`, `/topics/energy`, `/topics/fuel-transport`, `/topics/food`, `/topics/insurance`, `/topics/water-environment`, `/topics/parliament`):** Each page pairs a concise **Executive Summary** (3–4 KPI cards + Whole-Australia clickable static SVG map card) with **Detailed Analysis, Infographics & Local Spotlight** (migrated & expanded charts/tables, 1–2 zoomed-division static map cards including sub-division views, 1 July 2026 opt-in Solar Sharer Offer, 2-part running-total Fuel Excise & Road Spend ledger, 10-bill 2026 Parliamentary Bills Spotlight, and live-hydrated Up Next in Parliament tracker).
- **Hierarchical 58-Layer Live Australia Map (`/map`):**
  - Opens to an overall **"How Are We Doing?" Abundance Index (0–100)** across all 150 electorates with breadcrumb drill-down (`Abundance › Category › Sub-Report`) across **6 graded categories** (`housing`, `income`, `medical`, `education`, `living_costs`, `parliament`) and live cascading scoring weight sliders at both category and sub-report levels.
  - Backed by **28 official Australian datasets** (ABS, ACARA, Productivity Commission RoGS, DoHDA NHWDS, AIHW, RBA, ATO, CER, DSS, DEWR/JSA SALM, Fair Work Commission, Services Australia, DCCEEW, WGEA, OAIC, AEC, AusTender, APH Handbook / Sitting Calendar / Bills before Parliament / Senate Inquiries, OpenAustralia / 2026 Bills Spotlight, WA FuelWatch / QLD FPP / NSW FuelCheck, AIP TGP, BITRE, ABARES, APRA / PrivateHealth.gov.au, AER CDR Energy, AEMO NEMWeb, CDR Open Banking, ACCC MBA, and open state/council rental-bond & DA portals).
  - **2026 Bills Spotlight & Per-Bill 5-Category Map Mode:** Switch to `spotlight_bills_aye_pct` or deep-link to any single verified bill (`/map?layer=spotlight_bills_aye_pct&bill=<id>`) to colour all 150 electorates by how each MP voted (`Aye`, `No`, `Sat out*`, `Absent`, or `Speaker — Section 40`).
  - **Clipped Sub-Division Local Heat-Map:** Selecting any electorate overlays a smooth Inverse-Distance-Weighted (IDW) local gradient clipped strictly inside the electorate border across **2,454 SA2s, 2,635 postcodes, 331 SA3s, 9,755 schools, and 4,739 fuel stations**, paired with a **Local Spread** card in the drawer so internal pockets of disadvantage are not masked by a seat average.
  - **Pure Vector SVG default** (ABS ASGS 2025 boundaries with inter-state borders and capital/major city labels) plus an optional **OpenStreetMap (ODbL)** toggle — no proprietary map vendors.
  - **Responsive Desktop & Mobile Slide-Over UX:** Full-screen map on mobile with slide-over layer controls and bottom-peek electorate drawer.
  - **5-Tab Electorate Drawer:** Physical Reality (5-pillar scorecard, Local Spread, 9-group rent affordability, state housing inflation, Education & Schools, Health/GP access, Fuel/Food/Insurance pressure, population vs. approvals & DA wait times), 2026 House Votes (MP 10-bill spotlight scorecard + `Aye / No / Sat out* / Absent / Speaker` + speech-vs-bills attention audit), local SQLite FTS5 Hansard search, Money & Integrity (AEC, AusTender, ATO personal & corporate tax, negative gearing, WGEA, NGER, OAIC), and Council DAs.
- **Independent Bill Calculators (`/save`):**
  - Built solely from publicly available government data with no provider promotion, no commissions, and no tracking: **Electricity Time-of-Use & Solar Sharer Offer Planner** (AER CDR Energy + AEMO 24h wholesale curve), **Mortgage Loyalty Tax & Savings Checker** (CDR Open Banking), **Cheapest Local Fuel, Wholesale Margin & Excise Reconciliation** (4,739 WA/QLD/NSW/ACT stations + AIP TGP + ATO/BITRE), **NBN Speed-for-Dollar ISP Checker** (ACCC Measuring Broadband Australia Report 33), **Insurance Payout Ratio & CPI Check** (APRA + ABS), and **Grocery Inflation, State Rebates & PBS 60-Day Checklist**.
- **Accessible & Shareable:** Interactive hover/tap `i` glossary icons for civic/agency abbreviations, automatic electorate linking across `/` and `/map`, plus `# Link` / `Copy Link` deep links across every section, benchmark, FAQ, map layer, electorate, drawer tab, and card.
- **Zero Python Dependencies:** Both the web server (`server/app.py`) and all ingestion pipelines (`pipeline/*.py`) run strictly on the Python 3 standard library.

---

## Quick Start

Prebuilt processed JSON datasets are included in `data/processed/`, so the site runs immediately with **no API keys and no `pip install`**.

### Run locally with Python 3

```bash
python3 server/app.py
```

Then open [http://127.0.0.1:8770](http://127.0.0.1:8770) (`/` is the explainer; `/map` is the 58-layer live map; `/save` is the independent bill-saving utility). Override host/port with `HOST=0.0.0.0 PORT=8770`.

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
python3 pipeline/fetch_fuel_and_excise.py          # -> data/processed/fuel_and_excise.json (4,739 WA/QLD/NSW/ACT stations, AIP TGP, ATO Excise/FTC, BITRE road spend)
python3 pipeline/fetch_food_prices.py              # -> data/processed/food_prices.json (ABS Food CPI sub-groups, ABARES farm-gate vs retail, NT remote healthy basket)
python3 pipeline/fetch_insurance.py                # -> data/processed/insurance.json (ABS Insurance CPI vs WPI, APRA Private Health / General / Life payout ratios)
python3 pipeline/fetch_insurance_providers.py      # -> data/processed/insurance_providers.json (PrivateHealth.gov.au Dec 2026 open product XML & APRA Health/Life insurer tables)
python3 pipeline/fetch_bill_savers.py              # -> data/processed/bill_savers.json (AER CDR Energy ToU plans, AEMO 24h wholesale curve, CDR Open Banking, ACCC MBA NBN)
python3 pipeline/build_subdivision_index.py        # -> data/processed/subdivision_index.json (2,454 SA2s, 2,635 postcodes, 331 SA3s, 9,755 schools, 4,739 fuel stations)

# Local Hansard XML -> SQLite FTS5 index (data/processed/hansard_fts.sqlite, git-ignored) + 2026 votes, attention audit & Bills Spotlight
python3 pipeline/ingest_openaustralia_xml.py
python3 pipeline/build_direct_votes.py
python3 pipeline/build_attention_audit.py
python3 pipeline/build_bills_spotlight.py           # -> data/processed/bills_spotlight.json (10 verbatim-verified 2026 House divisions + 150-MP vote matrix)
python3 pipeline/fetch_upcoming_parliament.py       # -> data/processed/upcoming_parliament.json (APH 2027 sitting .ics, 121 active bills, 29 Senate inquiries)
```

---

## Repository Structure

```text
baseline-abundance/
├── Dockerfile & compose.yaml       # Non-root python:3.12-slim container setup
├── config/                         # Benchmark definitions & open-data source registries
├── data/
│   ├── cache/                      # Git-ignored raw upstream caches
│   └── processed/                  # 27 processed JSON/GeoJSON datasets (+ local hansard_fts.sqlite = 28 health-checked datasets)
├── docs/                           # Source discovery notes & benchmark references
├── pipeline/                       # Pure-stdlib ingestion & aggregation scripts
├── server/
│   └── app.py                      # Threading HTTP server, static routes & local FTS5 / API proxy
└── web/
    ├── guide.html, guide.css, guide-links.js  # Explainer overview homepage (/)
    ├── topics/*.html                          # 10 stand-alone illustrated topic reports (/topics/<slug>)
    ├── static-map.js, static-map.css          # Pure-SVG non-zoomable clickable static map cards
    ├── index.html, style.css, app.js          # 58-layer hierarchical Live Australia Map (/map)
    ├── save.html, save.css, save.js           # Independent Save on Bills household calculators (/save)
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
| **WA FuelWatch, QLD FPP, NSW FuelCheck, AIP TGP & BITRE Yearbook** | Live & monthly retail fuel prices across 4,739 stations (WA, QLD, NSW, ACT), wholesale Terminal Gate Prices, and public road expenditure vs. road taxes | CC BY 4.0 / Direct Public Registers |
| **ABARES & NT Health Market Basket Survey** | Agricultural farm-gate commodity price indexes (wheat, cattle, milk, fruit/veg) and remote vs. urban healthy food basket cost benchmarks | CC BY 4.0 |
| **APRA (Private Health, General & Life Insurance Statistics)** | Quarterly industry revenue, claims payout ratios, in-hospital medical gaps, and life insurance claims-paid ratios by product group | CC BY 4.0 / APRA Public Statistics |
| **AER CDR Energy, AEMO NEMWeb, CDR Open Banking & ACCC MBA Report 33** | Live residential Time-of-Use / solar-sponge electricity plans, 24-hour wholesale price curves, live bank mortgage & savings rates, and measured NBN ISP speed/underperformance tables | Statutory CDR Open Data / CC BY 4.0 |
| **OpenStreetMap & Leaflet** | Optional street-context map tiles & vector rendering library | ODbL / BSD-2-Clause |
