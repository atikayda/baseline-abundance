# Baseline Abundance — Australian Civic & Policy Lens Explorer

An open-source, transparent, evidence-first explorer mapping all **150 Australian Federal Electoral Divisions** directly against primary parliamentary, financial disclosure, procurement, and local planning records.

## Design Principles

1. **Direct-from-Source & Local-First:** Core parliamentary metadata, Hansard full-text search (SQLite FTS5), AEC political finance disclosures, AusTender OCDS contract notices, ABS electoral boundaries, and direct council DA feeds are ingested directly from official public endpoints with zero proprietary vendor lock-in.
2. **Zero Proprietary Basemaps:** The map renders by default as **pure Vector SVG** from official ABS ASGS 2025 Commonwealth Electoral Division GeoJSON boundaries, with an optional **OpenStreetMap (ODbL)** tile layer toggle.
3. **Transparent, User-Editable Compass Presets (No Black-Box Scores):** Every preset in [`config/compass_presets.json`](config/compass_presets.json) and every policy pillar in [`config/policy_lenses.json`](config/policy_lenses.json) references verified, non-provisional They Vote For You policy IDs. Users can toggle, invert (`+1` / `-1`), inspect individual bills/divisions, and read balanced evidence summaries with primary citations.
4. **Strict Source Attribution & Non-Defamatory Presentation:** Every vote percentage, Hansard speech excerpt, Register of Interests link, AEC disclosure, AusTender contract notice, and council DA links directly back to its official public record.
5. **Zero Stored Secrets:** API keys for optional live/API-backed endpoints are injected strictly at runtime via `get_creds` and are never written to disk, committed to git, or exposed to browser JavaScript.

---

## Architecture

```text
baseline-abundance/
├── config/
│   ├── policy_lenses.json          # Verified non-provisional TVFY policy catalog across 5 pillars
│   └── compass_presets.json        # User-editable compass presets with evidence summaries & citations
├── pipeline/
│   ├── common.py                   # Shared HTTP retry, caching, norm_name(), atomic JSON writes
│   ├── fetch_all.py                # ABS ASGS 2025 + OpenAustralia Reps + TVFY voting records
│   ├── ingest_aph_handbook.py      # Keyless APH Parliamentary Handbook OData + OpenAustralia XML metadata
│   ├── ingest_openaustralia_xml.py # Keyless OpenAustralia Hansard XML -> local SQLite FTS5 index
│   ├── ingest_aec_donations.py     # Keyless AEC Transparency Register annual CSV ZIP ingestion
│   ├── ingest_austender.py         # Keyless AusTender OCDS federal contract notices + entity overlap
│   └── ingest_moreton_da.py        # Keyless direct City of Moreton Bay Council DA API scraper
├── data/
│   ├── cache/                      # Ignored by git: cached upstream responses & XML/ZIP downloads
│   └── processed/                  # Built datasets served by server/app.py
│       ├── electorates.geojson     # 150 ABS ASGS 2025 Commonwealth Electoral Divisions
│       ├── divisions_dataset.json  # Merged divisions, sitting MPs, and TVFY policy comparisons
│       ├── parliament_direct.json  # APH profiles, Register of Interests links, committees, ministries
│       ├── hansard_fts.sqlite      # Ignored by git: local SQLite FTS5 Hansard speech/division index
│       └── money_and_da.json       # AEC party disclosures, AusTender OCDS stats, Moreton Bay DAs
├── server/
│   └── app.py                      # Local Python HTTP server + SQLite FTS5 & live API proxy (port 8770)
└── web/
    ├── index.html
    ├── style.css
    └── app.js                      # Pure Vector SVG + OSM toggle map, Compass Presets, 5-tab drawer
```

---

## Running the Direct-from-Source Pipelines

All pipeline scripts use Python 3's standard library (no third-party pip dependencies required) and cache downloads under `data/cache/`.

### 1. Keyless Direct Public Data Pipelines (No API Keys Required)

```bash
# Official APH Parliamentary Handbook OData + OpenAustralia Register of Interests & Rep XML
python3 pipeline/ingest_aph_handbook.py

# Latest 20 sitting-day OpenAustralia Hansard XMLs -> local SQLite FTS5 (data/processed/hansard_fts.sqlite)
python3 pipeline/ingest_openaustralia_xml.py

# AEC Annual Transparency Register ZIP, AusTender OCDS API, and Direct Moreton Bay Council DA API
python3 pipeline/ingest_aec_donations.py
python3 pipeline/ingest_austender.py
python3 pipeline/ingest_moreton_da.py
```

### 2. Core Electorate & Voting Records Pipeline (via `get_creds`)

Fetches ABS ASGS 2025 boundaries, OpenAustralia Representatives, and They Vote For You policy voting records for all 150 divisions:

```bash
get_creds OPENAUST THEYVOTE PLANALERT -- python3 pipeline/fetch_all.py
```

Pass `--force` to bypass `data/cache/` and re-fetch fresh upstream data.

### 3. Launch the Interactive Web App (Default Port `8770`)

```bash
get_creds OPENAUST THEYVOTE PLANALERT -- python3 server/app.py
```

Open `http://127.0.0.1:8770` in your browser (override the port via `PORT=8770`).

### Environment Variables (`get_creds`)

Secrets are never stored in the repository. When invoked via `get_creds OPENAUST THEYVOTE PLANALERT -- <cmd>`, the following environment variables are injected only into the child process:

| Variable | Used By | Purpose |
| --- | --- | --- |
| `OPENAUST_KEY` | `pipeline/fetch_all.py`, `server/app.py` | OpenAustralia API (`getRepresentatives` and optional live Hansard fallback) |
| `THEYVOTE_KEY` | `pipeline/fetch_all.py`, `server/app.py` | They Vote For You API (policy catalog, per-MP policy votes, bill/division drill-down) |
| `PLANALERT_KEY` | `server/app.py` | Live PlanningAlerts local council Development Application lookup |

---

## Customizing Compass Presets & Policy Lenses

- **`config/policy_lenses.json`**: Maps verified non-provisional They Vote For You policy IDs into five pillars (`housing`, `energy`, `social_floor`, `infrastructure`, `transparency`), each with a default `direction` (`+1` or `-1`) and `weight`.
- **`config/compass_presets.json`**: Defines five transparent presets (`all_abundance`, `climate_energy`, `housing_supply`, `human_floor`, `anti_capture`) with `evidence_summary`, `counterarguments_note`, primary `citations`, and `pillar_ids`.

All presets are strictly analytical filters over recorded votes; users can toggle or invert any individual policy live in the UI.

---

## Data Citations & Licenses

### Code License
The source code and configuration in this repository are licensed under the **MIT License** (see [`LICENSE`](LICENSE)).

### Upstream Public Data Licenses
Third-party public datasets remain governed by their respective upstream licenses and attribution requirements. In particular, **OpenAustralia Hansard XML is licensed under `CC BY-NC-ND 3.0 AU` (NonCommercial-NoDerivatives)**, which applies independently of this repository's MIT code license.

| Source | Endpoint / URL | Data Used | License / Terms |
| --- | --- | --- | --- |
| **Parliament of Australia — Parliamentary Handbook API** | `https://handbookapi.aph.gov.au/api/individuals` | Current Members of the House of Representatives, PHIDs, ministries, committees, official APH profile links | Commonwealth of Australia (`CC BY 4.0` unless otherwise noted on aph.gov.au) |
| **OpenAustralia — Hansard Scraped XML** | `https://data.openaustralia.org/scrapedxml/representatives_debates/` | Verbatim House of Representatives speeches and divisions indexed into local SQLite FTS5 | **CC BY-NC-ND 3.0 AU** (Parliamentary copyright / OpenAustralia Foundation) |
| **OpenAustralia — Member Metadata & Register Links XML** | `https://data.openaustralia.org/members/` & `https://www.openaustralia.org.au/api/` | Representative metadata, `person_id` mapping, Register of Members' Interests links | **CC BY-SA 2.5 AU** (OpenAustralia Foundation) |
| **They Vote For You** | `https://theyvoteforyou.org.au/api/v1/` | Verified policy catalog, per-MP policy voting comparisons, division & bill details | **CC BY-SA 4.0** (OpenAustralia Foundation) |
| **PlanningAlerts** | `https://www.planningalerts.org.au/` | Live local council Development Application (DA) search by postcode/location | **CC BY 3.0 AU** (OpenAustralia Foundation) |
| **Right To Know** | `https://www.righttoknow.org.au/` | Outbound Freedom of Information (FOI) request links for councils and agencies | Public FOI portal (OpenAustralia Foundation) |
| **Australian Electoral Commission (AEC) Transparency Register** | `https://transparency.aec.gov.au/Download/AllAnnualData` | Annual political party returns, disclosed receipts, and donor returns | **CC BY 4.0** (Commonwealth of Australia / AEC) |
| **Department of Finance — AusTender OCDS API** | `https://api.tenders.gov.au/ocds/` & `https://www.tenders.gov.au/` | Commonwealth contract notices, procurement methods (`open` vs `limited`), values, agencies, suppliers | **CC BY 4.0** (Commonwealth of Australia / Dept. of Finance) |
| **Australian Bureau of Statistics (ABS) ASGS 2025** | `https://geo.abs.gov.au/arcgis/rest/services/ASGS2025/CED/MapServer` | Official Commonwealth Electoral Division (CED) boundary polygons | **CC BY 4.0** (Australian Bureau of Statistics) |
| **OpenStreetMap (Optional Map Toggle)** | `https://tile.openstreetmap.org/{z}/{x}/{y}.png` | Optional geographic reference tiles when toggled on by the user | **ODbL** (`© OpenStreetMap contributors`) |
| **City of Moreton Bay — Public DA API** | `https://api.moretonbay.qld.gov.au/mplu/da/search/advanced` | Direct-from-council Development Applications feed | Public council register (City of Moreton Bay) |
