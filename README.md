# openabundance.au (`baseline-abundance`)

An open-source Australian civic explainer and interactive public-record map covering all **150 federal electorates** ([openabundance.au](https://openabundance.au)).

The project pairs a plain-English guide to physical survival basics and bottlenecks (`/`) with a 15-layer live electorate map (`/map`) built directly from official Australian datasets, with every metric, vote, speech, contract, and planning application linked back to its primary public source.

---

## Features

- **Explainer Homepage (`/`):** Plain-English overview of five core physical essentials (housing, food, clean power & water, healthcare, open tools), practical bottlenecks, short-term vs. multi-decade time horizons, international benchmarks with honest trade-offs, and non-partisan FAQs.
- **15-Layer Live Australia Map (`/map`):**
  - Opens to an overall **"How Are We Doing?" Physical Baseline Index (0–100)** across all 150 electorates (combining Housing, Clean Energy, Health, Economic/Social Floor, and Mobility/Environment with live user-adjustable weights).
  - Backed by **14 individual underlying KPI layers** across **15 official datasets** (ABS, CER, AIHW, DSS, DCCEEW, WGEA, ATO, OAIC, AEC, AusTender, APH, OpenAustralia, and state/council DA portals).
  - **Pure Vector SVG default** (ABS ASGS 2025 boundaries with inter-state borders and capital/major city labels) plus an optional **OpenStreetMap (ODbL)** toggle — zero proprietary basemaps.
  - **5-Tab Electorate Drawer:** Physical Reality (with 5-pillar scorecard & DA wait times), 2026 House Votes (with speech-vs-bills attention audit), local SQLite FTS5 Hansard search, Money & Integrity (AEC, AusTender, ATO, WGEA, NGER, OAIC), and Council DAs.
- **Accessible & Shareable:** Interactive hover/tap `i` glossary icons for 36 civic/agency abbreviations, plus individual `# Link` / `Copy Link` deep links across every section, benchmark, FAQ, map layer, electorate, drawer tab, and card.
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

Everything works out of the box using the prebuilt datasets. If you also want live upstream API fallbacks, set any of these optional environment variables (or place them in a local `.env` file, which is git-ignored):

| Variable | Purpose |
| --- | --- |
| `OPENAUST_KEY` | Optional live OpenAustralia API fallback for Hansard search (`server/app.py`) and representative sync (`pipeline/fetch_all.py`) |
| `THEYVOTE_KEY` | Optional They Vote For You bill/division drill-down (`server/app.py`, `pipeline/fetch_all.py`) |
| `PLANALERT_KEY` | Optional live PlanningAlerts council DA lookup by postcode (`server/app.py`) |

---

## Rebuilding Datasets (`pipeline/`)

All ingestion scripts use the Python 3 standard library and cache upstream downloads under `data/cache/` (git-ignored).

```bash
# Core keyless official datasets (ABS, CER, AIHW, DCCEEW, DSS, WGEA, ATO, OAIC, AEC, AusTender, APH, State DAs)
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
│   └── processed/                  # 14 processed JSON/GeoJSON datasets (+ local hansard_fts.sqlite)
├── docs/                           # Source discovery notes & benchmark references
├── pipeline/                       # Pure-stdlib ingestion & aggregation scripts
├── server/
│   └── app.py                      # Threading HTTP server, static routes & local FTS5 / API proxy
└── web/
    ├── guide.html, guide.css, guide-links.js  # Explainer homepage (/)
    ├── index.html, style.css, app.js          # 15-layer Live Australia Map (/map)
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
| **ABS (ASGS 2025, Census 2021, BA_SA2, SEIFA 2021)** | Electorate polygons, housing stress/tenure, building approvals, commute modes, disability need, SEIFA IRSAD | CC BY 4.0 |
| **Clean Energy Regulator (CER)** | Postcode rooftop solar & home battery installations (SRES); 2024–25 corporate emissions (NGER) | CC BY 4.0 |
| **AIHW MyHospitals** | Public hospital locations, ED 4-hour performance, elective surgery wait times | CC BY 4.0 |
| **Department of Social Services (DSS)** | Quarterly Rent Assistance, JobSeeker, DSP, and pension counts by electorate | CC BY 2.5 AU |
| **DCCEEW** | EPBC Act environmental referrals & National Pollutant Inventory (NPI) facilities | CC BY 4.0 |
| **Workplace Gender Equality Agency (WGEA)** | 2024–25 employer gender pay gaps (matched by ABN to AusTender suppliers) | CC BY 3.0 AU |
| **AEC Transparency Register** | Annual political party receipts & donor disclosures | CC BY 4.0 |
| **AusTender (OCDS)** | Federal procurement contract notices & supplier totals | CC BY 4.0 |
| **ATO & OAIC** | Corporate Tax Transparency reports & federal FOI statistics | CC BY 3.0 AU |
| **Parliament of Australia (APH)** | Parliamentary Handbook profiles, portfolios, and Register of Interests links | Commonwealth of Australia / CC BY 4.0 |
| **OpenAustralia / ParlParse XML** | Verbatim House Hansard speeches & 2026 floor divisions | CC BY-NC-ND 3.0 AU / CC BY-SA 2.5 AU |
| **State & Council DA Portals + PlanningAlerts** | NSW OnlineDA, Brisbane, Moreton Bay, ACT, WA, SA planning applications & approval wait times | CC BY 4.0 / CC BY 3.0 AU |
| **OpenStreetMap & Leaflet** | Optional street-context map tiles & vector rendering library | ODbL / BSD-2-Clause |
