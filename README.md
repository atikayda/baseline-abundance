# openabundance.au (`baseline-abundance`)

An open-source Australian civic explainer and interactive public-record map covering all **150 federal electorates** ([openabundance.au](https://openabundance.au)).

The project pairs a plain-English guide to physical survival basics and bottlenecks (`/`) with a live interactive electorate map (`/map`) built directly from **17 keyless official Australian datasets**, with every metric, vote, speech, contract, and planning application linked back to its primary public source.

**Open-Data Policy:** Every pipeline script pulls strictly from direct, keyless official government and public-register feeds (**zero WAF-blocked scraping, zero private paywalls, 100% reproducible** on the Python 3 standard library).

---

## Features

- **Explainer Homepage (`/`):** Plain-English overview of universal baseline abundance, five core physical essentials (housing, food, clean power & water, healthcare, open tools), practical bottlenecks, short-term vs. multi-decade time horizons, international benchmarks with honest trade-offs, live Australian worker rent affordability & vital-signs snapshot, and non-partisan FAQs.
- **Live Australia Map (`/map`):**
  - Opens to an overall **"How Are We Doing?" Physical Baseline Index (0–100)** across all 150 electorates (combining Housing, Clean Energy, Health, Economic/Social Floor, and Mobility/Environment with live user-adjustable weights).
  - Backed by **17 direct-from-source keyless datasets** (ABS, RBA, ATO, CER, AIHW, DSS, DEWR/JSA SALM, Fair Work Commission, Services Australia, DCCEEW, WGEA, OAIC, AEC, AusTender, APH, OpenAustralia, and open state/council rental-bond & DA portals) covering housing approvals, 9-rung worker rent affordability, 2021–2026 state housing inflation vs. wages, taxable incomes & landlord negative gearing, unemployment vs. JobSeeker, concession-card reliance, solar/batteries, hospitals, commute modes, emissions, and parliamentary records.
  - **Pure Vector SVG default** (ABS ASGS 2025 boundaries with inter-state borders and capital/major city labels) plus an optional **OpenStreetMap (ODbL)** toggle — zero proprietary basemaps.
  - **5-Tab Electorate Drawer:** Physical Reality (5-pillar scorecard, 9-rung worker affordability ladder, state housing inflation, population vs. approvals & DA wait times), 2026 House Votes (with speech-vs-bills attention audit), local SQLite FTS5 Hansard search, Money & Integrity (AEC, AusTender, ATO personal & corporate tax, negative gearing, WGEA, NGER, OAIC), and Council DAs.
- **Accessible & Shareable:** Interactive hover/tap `i` glossary icons for civic/agency abbreviations, plus individual `# Link` / `Copy Link` deep links across every section, benchmark, FAQ, map layer, electorate, drawer tab, and card.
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

The web server and all 16 direct ingestion scripts run completely keyless (zero WAF scraping, zero private paywalls). Only one optional environment variable is used at runtime (and `THEYVOTE_KEY` is only needed if re-running the legacy `pipeline/fetch_all.py` sync):

| Variable | Purpose |
| --- | --- |
| `OPENAUST_KEY` | Optional live OpenAustralia API fallback for the secondary Hansard search button (`server/app.py`; primary search uses local SQLite FTS5 with zero API key) |

---

## Rebuilding Datasets (`pipeline/`)

All ingestion scripts use the Python 3 standard library, query keyless official public endpoints directly (no WAF bypassing or commercial scraping), and cache upstream downloads under `data/cache/` (git-ignored).

```bash
# Core keyless official datasets (ABS, RBA, ATO, CER, AIHW, DCCEEW, DSS, JSA SALM, WGEA, OAIC, AEC, AusTender, APH, State Bonds & DAs)
python3 pipeline/ingest_aph_handbook.py
python3 pipeline/ingest_physical_housing.py
python3 pipeline/ingest_physical_energy.py
python3 pipeline/ingest_building_approvals.py
python3 pipeline/ingest_national_das.py
python3 pipeline/ingest_moreton_da.py
python3 pipeline/ingest_health_env_integrity.py
python3 pipeline/ingest_aec_donations.py
python3 pipeline/ingest_austender.py
python3 pipeline/ingest_wave3_equity_survival.py
python3 pipeline/ingest_wave3_mobility_waits.py
python3 pipeline/fetch_housing_living_floor.py   # -> data/processed/housing_living_floor.json (9-rung worker affordability, state housing inflation vs wages, RBA F5/F6, ERP, state rental bonds)
python3 pipeline/fetch_income_labour.py          # -> data/processed/income_and_labour.json (ATO FY 2023-24 incomes & negative gearing, JSA SALM Jun-26 unemployment, DSS JobSeeker & concession ratios)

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
│   └── processed/                  # 16 processed JSON/GeoJSON datasets (+ local hansard_fts.sqlite = 17 health-checked datasets)
├── docs/                           # Source discovery notes & benchmark references
├── pipeline/                       # Pure-stdlib keyless ingestion & aggregation scripts
├── server/
│   └── app.py                      # Threading HTTP server, static routes & local FTS5 / API proxy
└── web/
    ├── guide.html, guide.css, guide-links.js  # Explainer homepage (/)
    ├── index.html, style.css, app.js          # Live Australia Map (/map)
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
| **ABS (ASGS 2025, Census 2021 G01/G02/G18/G36/G38/G40/G62, BA_SA2, SEIFA 2021, ERP, RES_DWELL, CPI, WPI, LCI, AWE, Employee Earnings)** | Electorate polygons, housing stress/tenure, rent/mortgage medians, dwelling counts, population growth, building approvals, state dwelling prices vs. rents & wages, living-cost indexes, earnings benchmarks, commute modes, disability need, SEIFA IRSAD/IEO/IER | CC BY 4.0 |
| **Reserve Bank of Australia (RBA F5 & F6)** | Indicator and actual owner-occupier/investor housing lending rates | RBA Public Statistics |
| **Clean Energy Regulator (CER)** | Postcode rooftop solar & home battery installations (SRES); 2024–25 corporate emissions (NGER) | CC BY 4.0 |
| **AIHW MyHospitals** | Public hospital locations, ED 4-hour & on-time performance, elective surgery wait times | CC BY 4.0 |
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
