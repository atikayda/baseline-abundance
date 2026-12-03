# Wave 5 Discovery Report: National Fuel Prices, Wholesale Margins, Fuel Excise & Road Spending

**Verified Date:** 3 December 2026 (`2026-12-03`)  
**Machine-Readable Registry:** [`config/sources_wave5_fuel.json`](file:///Users/kaity/src/baseline-abundance/config/sources_wave5_fuel.json)  
**Total Verified Sources:** **24** (18 keyless `HTTP 200`, 4 official free-API-key state fuel schemes, 1 audited open-source reference, 1 transparently documented WAF-blocked page). Zero unofficial scraping or WAF workarounds.

---

## Executive Summary

1. **Can we build a national fuel price & electorate fuel-pressure engine cleanly?** **Yes — with a crisp 2-stage rollout:**
   - **Stage A (Keyless Today — Zero API Keys, `HTTP 200` Verified):**
     - **WA Live Today + Tomorrow:** WA FuelWatch exposes a **keyless official JSON API** (`https://www.fuelwatch.wa.gov.au/api/sites?fuelType=ULP` — **952 live WA ULP stations** on `2026-12-03`, exact `lat/lon`, `postCode`, `priceToday`) plus its official RSS/XML feed (`Product=1&Day=today` / `Day=tomorrow`).
     - **QLD + NSW + ACT Historical Benchmarks (Up to November 2026 — 2 days ago!):** Both `data.qld.gov.au` (`queensland-fuel-price-november-2026.csv`, 15.0 MB, `CC BY 4.0`, exact `lat/lon`) and `data.nsw.gov.au` (`fuelcheck_pricehistory_nov2026.xlsx`, 7.24 MB, `CC BY-SA`, `165,021` rows — **live-verified to include BOTH NSW and 4,291 ACT rows**) are keyless `HTTP 200` downloads. Together with WA, **Stage A keyless data already covers 4 jurisdictions (NSW, QLD, WA, ACT — ~98 of 150 federal electorates)**!
     - **National Wholesale Benchmark (All 8 States/Territories):** AIP's daily Terminal Gate Price workbook (`AIP_TGP_Data_27-Nov-2026.xlsx`, `HTTP 200`, **5,978 weekday rows up to 27 Nov 2026**) covers Sydney, Melbourne, Brisbane, Adelaide, Perth, Darwin, Hobart, and National Average. **Crucial verified fact:** AIP TGP **already includes federal excise and GST**, making gross retail margin exact: **`Gross Retail Margin = Retail Bowser Price - AIP TGP`**.
   - **Stage B (Full National Live Coverage via 4 Free Official Government API Keys):**
     - Registering 4 free, officially sanctioned developer keys unlocks live JSON across **7 of 8 states/territories (~99% of Australia's population)**:
       1. **NSW + ACT + TAS (1 key):** API.NSW FuelCheck v2 (`api.nsw.gov.au/Product/Index/22`) — covers 3 jurisdictions in one free OAuth2 key!
       2. **QLD (1 key):** Fuel Prices Queensland FPP Direct API (`fuelpricesqld.com.au`) — real-time 30-min reporting.
       3. **SA (1 key):** SA Fuel Pricing Information Scheme (`safuelpricinginformation.com.au`) — identical FPP schema to QLD!
       4. **VIC (1 key):** Service Victoria Servo Saver Public API (`service.vic.gov.au`) — JSON Open Data API (**24-hour commercial delay** per official policy).
     - **Only true live API gap:** **Northern Territory (`MyFuel NT`)** has no documented public developer REST API (only irregular monthly XLSX uploads on `data.nt.gov.au`, currently up to Nov 2024).

2. **Where does Fuel Excise actually go? (100% Keyless `HTTP 200` Verified Across ATO + Treasury + BITRE):**
   - **Statutory Rate (from 3 August 2026, ATO `HTTP 200`):** **`53.7 c/L`** on both petrol and diesel (CPI indexation factor `1.020`, up from the temporary `36.6 c/L` cut from 1 Jul–2 Aug 2026).
   - **Gross Excise vs. Fuel Tax Credits (ATO Tax Stats 2023–24 Tables 1 & 4 — actuals through FY 2024–25, `HTTP 200`):**
     - Gross petroleum excise collected in FY 2024–25: **`$25.88B`** (`$7.18B` petrol + `$17.00B` diesel + `$1.36B` other petroleum + `$0.34B` crude/condensate).
     - Fuel Tax Credits refunded in FY 2024–25: **`$9.805B`** (~38% of gross excise), of which **Mining received `$4.641B` (47.3%)**, **Transport `$1.803B` (18.4%)**, **Agriculture `$1.184B` (12.1%)**, and **Construction `$0.695B` (7.1%)**.
     - Net petroleum excise retained by the Commonwealth (FY 2024–25): **`~$16.07B`**.
   - **Consolidated Revenue vs. Total Road Spending (Budget 2026–27 BP1 Statement 5 CSV + BITRE Yearbook 2025 Chapter 3 XLSX, both `HTTP 200`):**
     - Fuel excise flows into the **Commonwealth Consolidated Revenue Fund** (general revenue — NOT legally hypothecated to roads).
     - In FY 2023–24 (latest reconciled BITRE Yearbook 2025): **Commonwealth net road-related fuel excise was `$15.38B`** vs. **Commonwealth road spending of `$9.71B`** (a `$5.67B` federal surplus into general revenue).
     - **HOWEVER, across all three tiers of government**, total public road spending was **`$43.81B`** (Commonwealth `$9.71B` + **States/Territories `$27.36B`** + **Local Councils `$6.73B`**) — **exceeding** total public road-related taxes (`$31.79B`: `$15.38B` net fuel excise + `$10.34B` state rego + `$4.65B` vehicle stamp duty + `$0.73B` licences + `$0.39B` customs + `$0.30B` parking) by **`$12.0B/yr`** (and still exceeding by **`$7.8B/yr`** even adding **`$4.25B`** in road tolls)!

---

## Pillar 1: 8-State Fuel Price Coverage Matrix (Live-Verified `2026-12-03`)

| State / Terr. | Official Live Feed | Live Auth & Status | Live Latency | Official Keyless Historical Archive (`HTTP 200`) | Geographic Grain | Notes / Honest Gaps |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **WA** | WA FuelWatch JSON API (`/api/sites?fuelType=ULP`) & RSS (`fuelWatchRSS`) | **Keyless (`HTTP 200`)** | 24h locked (today + tomorrow post-2:30 PM AWST) | `fuelwatch.wa.gov.au/retail/historic` & TGP portal (monthly CSVs back to 2001) | Exact `lat/lon`, `postCode`, station ID (`952` ULP sites) | **Gold standard** — works immediately with zero credentials! |
| **NSW** | API.NSW FuelCheck v2 (`api.onegov.nsw.gov.au/FuelPriceCheck/v2/fuel/prices`) | Free API key (`HTTP 401` without token) | Real-time (mandatory immediate) | `data.nsw.gov.au` `fuel-check` (**128 monthly XLSXs to Nov 2026**, `7.24 MB`, `CC BY-SA`) | Station name, address, `Postcode` (live API adds `lat/lon`) | Historical Nov 2026 XLSX verified live (`165,021` rows). |
| **ACT** | Included in **NSW FuelCheck v2** (`api.nsw.gov.au`) | Free API key (`HTTP 401` without token) | Real-time (via FuelCheck agreement) | **Included inside NSW FuelCheck Nov 2026 XLSX (`4,291` ACT rows verified!)** | Station name, address, `Postcode` (`26xx`/`29xx`) | Confirmed directly by parsing Nov 2026 XLSX (`data.act.gov.au` has 0 standalone fuel price datasets). |
| **TAS** | Included in **NSW FuelCheck v2** (`api.onegov.nsw.gov.au/FuelPriceCheck/v2/...` & `fuelcheck.tas.gov.au`) | Free API key (`HTTP 401` without token) | Real-time (via FuelCheck v2) | None found (`0` TAS rows in NSW Nov 2026 XLSX; `data.tas.gov.au` NXDOMAIN) | Station `lat/lon`, `Postcode` via FuelCheck v2 live API | Live API works via same single free API.NSW key; accumulate history in local SQLite. |
| **QLD** | QLD FPP Direct API (`fppdirectapi-prod.fuelpricesqld.com.au`) | Free publisher token (`HTTP 401` without token) | Real-time (mandatory 30-min reporting) | `data.qld.gov.au` `fuel-price-reporting-2026` (**Nov 2026 CSV**, `15.0 MB`, `CC BY 4.0`, archives back to 2019) | Exact `Site_Latitude`, `Site_Longitude`, `Site_Post_Code`, `SiteId` | Note: `Price` column in CSV is tenths of a cent (`2699` = `269.9 c/L`). |
| **SA** | SA FPP Direct API (`fppdirectapi-prod.safuelpricinginformation.com.au`) | Free publisher token (`HTTP 401` without token) | Real-time (mandatory 30-min reporting) | **None** (`data.sa.gov.au` returns `0` fuel price datasets) | Exact `lat/lon`, `Postcode`, `SiteId` via FPP API | Identical Informed Sources/FPP API schema to QLD — one shared client! Build history via SQLite poll. |
| **VIC** | Service Victoria **Servo Saver Public API** (`discover.data.vic.gov.au` / `service.vic.gov.au`) | Free API Consumer ID (`HTTP 200` application portal) | **24-hour delay** (official commercial-sensitivity policy) | None (JSON API only; no CSV/XLSX dump) | Station `lat/lon`, `Postcode`, fuel prices (JSON) | Great for 30/90/365-day electorate heat-maps & price cycles; cannot show live <24h bowser changes. |
| **NT** | `myfuelnt.nt.gov.au` (`HTTP 200` web portal — **no official public REST API**) | No public developer API | Web portal only | `data.nt.gov.au` `myfuel-nt-*` (**29 monthly XLSXs, latest Nov 2024**, `695 KB`, `CC BY`) | Station, suburb, fuel type | Honest coverage gap for live NT prices; use AIP Darwin TGP + historical NT archive until NT opens a REST API. |

### Open-Source Audit (`pantherale0/pyfuelprices`)
We inspected `pyfuelprices/sources/australia/` directly on GitHub (`HTTP 200`):
- **Use:** `fuelwatch.wa.gov.au/api/sites?fuelType={ULP|PUP|DSL|...}` and `/api/products` — official WA Government keyless JSON API (clean, fast, sanctioned).
- **Do NOT use:** `petrolspy.com.au/webservice-1/`, `fuelsnoop.com.au` (hardcoded Supabase anon JWT), and `petrolmate.com.au` — these are private commercial/crowdsourced backends without open data licences. `openabundance.au` should rely **exclusively on official government feeds + AIP TGP**.

---

## Wholesale Benchmark & Exact Bowser Price Breakdown (AIP TGP)

**Live Verified Keyless Source:** `https://aip.com.au/wp-content/uploads/2026/11/AIP_TGP_Data_27-Nov-2026.xlsx` (`HTTP 200`, `640 KB`, 5,978 daily weekday rows up to **27 Nov 2026**) + `AIP_Annual_TGP_Data.xlsx` (`HTTP 200`, `62 KB`, 2004–2026).

### Live Snapshot — Terminal Gate Prices on 27 November 2026 (c/L, inclusive of excise & GST)

| Terminal City | ULP TGP (c/L) | Diesel TGP (c/L) | Implied Wholesale ex-Tax ULP* | Federal Excise (c/L) | GST on TGP (c/L) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Sydney** | 185.5 | 233.2 | 114.9 | 53.7 | 16.9 |
| **Melbourne** | 183.4 | 231.7 | 113.0 | 53.7 | 16.7 |
| **Brisbane** | 183.9 | 232.8 | 113.5 | 53.7 | 16.7 |
| **Adelaide** | 182.3 | 230.4 | 112.0 | 53.7 | 16.6 |
| **Perth** | 181.7 | 224.2 | 111.5 | 53.7 | 16.5 |
| **Darwin** | 191.3 | 241.3 | 120.2 | 53.7 | 17.4 |
| **Hobart** | 187.6 | 232.6 | 116.8 | 53.7 | 17.1 |
| **National Average** | **183.8** | **230.9** | **113.4** | **53.7** | **16.7** |

*\*Exact decomposition formula (verified from AIP `NOTES` sheet confirming TGP is inclusive of GST and excise):*
- `GST (total on retail pump price) = Retail_c_L / 11`
- `Federal Excise = 53.7 c/L` (from 3 Aug 2026; ATO Tariff 10.5 / 10.10)
- `Wholesale Landed Cost (ex-excise, ex-GST) = (AIP_TGP / 1.1) - 53.7`
- `Gross Retail Margin (incl. GST) = Retail_c_L - AIP_TGP` (and ex-GST retail margin = `(Retail_c_L - AIP_TGP) / 1.1`)

*(Note: WA's cheapest Perth ULP on `2026-12-03` was `170.3 c/L` — `11.4 c/L` **below** Perth's 27 Nov TGP of `181.7 c/L` during the trough of Perth's fortnightly price cycle, while remote WA peaked at `450.0 c/L`!)*

---

## Pillar 2: Fuel Excise, Fuel Tax Credits & Where the Money Goes

### 1. Statutory 2026–27 Rates (ATO Live Verified `HTTP 200`)

| Statutory Measure | Rate from 1 Jul–2 Aug 2026 | Current Rate from 3 Aug 2026 | Effective Net Excise Paid |
| :--- | ---: | ---: | ---: |
| **Petrol (`10.5`) & Diesel (`10.10`) Excise** | `36.6 c/L` (temporary cut) | **`53.7 c/L`** (CPI factor `1.020`) | **`53.7 c/L`** paid by everyday motorists |
| **Heavy Vehicles (>4.5t GVM) on Public Roads** | `4.2 c/L` FTC | **`21.3 c/L` FTC** | **`32.4 c/L`** (Road User Charge) |
| **Off-Road Business Uses (Mining, Ag, Off-Road Machinery)** | `36.6 c/L` FTC | **`53.7 c/L` FTC** | **`0.0 c/L`** (100% rebated) |

### 2. Gross Petroleum Excise Collected vs. Fuel Tax Credits Refunded (ATO Tax Stats Tables 1 & 4, `HTTP 200`)

- **FY 2024–25 Gross Petroleum Excise (Table 1 — ATO + Home Affairs customs equivalent):**
  - **Petrol:** `14,186 ML` → **`$7,179M`** (`$7.18B`)
  - **Diesel:** `33,587 ML` → **`$16,996M`** (`$17.00B`)
  - **Other Petroleum Products:** **`$1,361M`** (`$1.36B`)
  - **Crude & Condensate:** **`$340M`**
  - **Total Gross Petroleum Excise (FY 2024–25):** **`$25,876M` (`$25.88B`)**
- **FY 2024–25 Fuel Tax Credits Refunded by Industry (Table 4 — 3,988 ANZSIC rows):**

| Rank | ANZSIC Broad Industry | FY 2023–24 ($B) | FY 2024–25 ($B) | FY 2024–25 Share |
| ---: | :--- | ---: | ---: | ---: |
| 1 | **B. Mining** | `$4.503B` | **`$4.641B`** | **47.3%** |
| 2 | **I. Transport, Postal & Warehousing** | `$1.786B` | **`$1.803B`** | **18.4%** |
| 3 | **A. Agriculture, Forestry & Fishing** | `$1.101B` | **`$1.184B`** | **12.1%** |
| 4 | **E. Construction** | `$0.694B` | **`$0.695B`** | **7.1%** |
| 5 | **C. Manufacturing** | `$0.379B` | **`$0.344B`** | **3.5%** |
| 6 | **D. Electricity, Gas, Water & Waste** | `$0.243B` | **`$0.262B`** | **2.7%** |
| 7 | **M. Professional, Scientific & Technical** | `$0.223B` | **`$0.169B`** | **1.7%** |
| 8 | **F. Wholesale Trade** | `$0.158B` | **`$0.155B`** | **1.6%** |
| — | **All Other Industries** | `$0.515B` | **`$0.552B`** | **5.6%** |
| — | **TOTAL FUEL TAX CREDITS PAID** | **`$9.602B`** | **`$9.805B`** | **100.0%** |

- **Budget 2026–27 Forward Estimates (Treasury BP1 Statement 5 `bp1_s5-online_t1.csv`, `HTTP 200`):**
  - Cash fuel excise receipts: `2023–24 = $24.89B`, `2024–25 = $26.16B`, **`2025–26 (est) = $22.94B`** (reflecting the temporary 2026 excise cut), **`2026–27 (est) = $27.80B`**, `2027–28 = $29.02B`, `2028–29 = $30.12B`, `2029–30 = $31.17B`.

### 3. The Road Funding Reconciliation (BITRE Yearbook 2025 Chapter 3 XLSX, `HTTP 200`)

*All figures FY 2023–24 in constant 2023–24 prices (`bitre-yearbook-2025-03-road-related-expenditure-and-revenue.xlsx`, Tables 3.1a–d & 3.2a–j):*

| Ledger Side / Tier of Government | FY 2023–24 ($M) | Share / Note |
| :--- | ---: | :--- |
| **PUBLIC ROAD EXPENDITURE (Table 3.1a–d)** | | |
| Commonwealth road-related expenditure | `$9,709M` | 22.2% (NSW `$2.69B`, QLD `$2.24B`, VIC `$1.59B`, WA `$1.35B`, SA `$0.91B`, TAS `$0.47B`, NT `$0.34B`, ACT `$0.12B`) |
| State & Territory road-related expenditure | `$27,363M` | 62.5% (VIC `$9.42B`, NSW `$7.73B`, QLD `$5.65B`, WA `$2.64B`, SA `$1.07B`, NT `$0.38B`, TAS `$0.27B`, ACT `$0.20B`) |
| Local Government road-related expenditure | `$6,734M` | 15.4% (VIC `$1.99B`, QLD `$1.81B`, NSW `$1.14B`, WA `$0.97B`, SA `$0.59B`, TAS `$0.24B`) |
| **TOTAL PUBLIC ROAD EXPENDITURE** | **`$43,806M` (`$43.81B`)** | **100.0%** |
| **SELECTED ROAD-RELATED TAXES & CHARGES (Table 3.2a)** | | |
| Commonwealth net road-related petroleum excise | `$15,376M` | Gross `$25.02B` − `$9.60B` FTC − non-FTC off-road adjustment (goes to Consolidated Revenue) |
| Commonwealth passenger motor vehicle customs duty | `$391M` | Consolidated Revenue |
| State/Territory vehicle registration fees | `$10,340M` | NSW `$3.59B`, QLD `$2.38B`, VIC `$2.09B`, WA `$1.29B`, SA `$0.51B` |
| State/Territory vehicle stamp duty | `$4,655M` | VIC `$1.38B`, NSW `$1.20B`, QLD `$0.89B`, WA `$0.76B`, SA `$0.28B` |
| State/Territory driver's licence fees + parking levies | `$1,024M` | Licences `$727M` + Parking levies `$297M` |
| **SUBTOTAL PUBLIC ROAD-RELATED TAXES** | **`$31,786M` (`$31.79B`)** | **`$12.02B` LESS than total public road spend!** |
| Private & public road tolls | `$4,250M` | NSW `$2.41B`, VIC `$1.22B`, QLD `$0.61B` |
| **TOTAL TAXES + TOLLS** | **`$36,036M` (`$36.04B`)** | **Still `$7.77B` LESS than total public road spend** |

**Local / Electorate Road Grants (LGA-Level):**
- **Roads to Recovery (RTR) 2024–29 (`HTTP 200` PDF):** Every Australian council's 5-year federal road grant (`rtr-program-nominal-annual-funding-allocations-2024-29_v2.0.pdf`, `1.03 MB`), mappable to the 150 divisions via ABS LGA-to-CED spatial weights.
- **LRCI (`HTTP 200` PDF)** & **Black Spot Program (`HTTP 200` state project PDFs 2024–27)** provide complementary local road capital grants.

---

## Recommended Architecture for `openabundance.au`

### Phase 1 — Ship Immediately (100% Keyless, Zero API Keys Needed)
1. **Static/Scheduled Pipeline (`pipeline/fetch_fuel_and_excise.py` → `data/processed/fuel_excise.json`):**
   - **Live WA Snapshot + Historical 12-Month Electorate Fuel Pressure (QLD, NSW, ACT, WA):**
     - Pull **WA FuelWatch JSON** (`/api/sites?fuelType=ULP` & `DSL`), **QLD monthly CSVs** (`fuel-price-reporting-2026`), and **NSW+ACT monthly XLSXs** (`fuel-check`).
     - Spatially assign stations via `lat/lon` (or `postcode → ASGS 2025 CED` weights) to compute **electorate median ULP/Diesel**, **cheapest-vs-most-expensive spread within each electorate**, **30/90/365-day price-cycle curves**, and **gross retail margin (`Retail - AIP TGP`)**.
   - **National Wholesale Benchmark & Bowser Dollar Breakdown:**
     - Pull **AIP Daily TGP XLSX** (auto-discover latest link from `aip.com.au/resources/historical-ulp-and-diesel-tgp-data`) + statutory ATO excise (`53.7 c/L`).
     - Render interactive **"Where does a $2.00 litre go?"** stacked bar: Wholesale ex-tax (~`$1.13`) + Federal Excise (`$0.537`) + GST (`$0.182`) + Gross Retail Margin (~`$0.15`).
   - **National Fuel Excise, FTC & Road Spend Ledger:**
     - Pull **ATO Tax Stats Excise Tables 1 & 4**, **Budget 2026–27 BP1 Statement 5 CSVs**, and **BITRE Yearbook 2025 Chapter 3 XLSX** directly (all keyless `HTTP 200`).
     - Pair with existing `car_locked_pct` and `median_household_income` in `divisions_dataset.json` to score **Electorate Fuel Stress** (estimated annual household fuel spend & excise paid as % of median income!).

### Phase 2 — Full National Live "Cheapest Servo Near Me" (Background Poller + SQLite)
- Add 4 free official environment variables in `server/` (zero client-side keys exposed!):
  - `NSW_FUELCHECK_API_KEY` + `NSW_FUELCHECK_API_SECRET` → unlocks **NSW + ACT + TAS** live every 15 min
  - `QLD_FPP_SUBSCRIBER_TOKEN` → unlocks **QLD** live every 15 min
  - `SA_FPP_SUBSCRIBER_TOKEN` → unlocks **SA** live every 15 min (shared FPP adapter with QLD!)
  - `VIC_SERVO_SAVER_CONSUMER_ID` → unlocks **VIC** daily (24h delayed)
  - *(WA FuelWatch JSON runs keyless every 30 min — plus grabs `Day=tomorrow` after 2:30 PM AWST!)*
- Store normalized observations in a lightweight local **SQLite** database (`data/cache/fuel_prices.sqlite`: `stations(station_id, state, ced, name, brand, lat, lon, postcode)` + `price_history(station_id, fuel_type, price_cpl, observed_at)`), with a rolling 365-day retention index.
- Expose two fast cached read-only endpoints in `server/`:
  - `GET /api/fuel/cheapest?lat=...&lon=...&radius_km=10&fuel=U91` (nearest/cheapest verified servos + distance + margin vs. state AIP TGP)
  - `GET /api/fuel/division/:div_key` (electorate median price, cheapest servo, 30/90/365-day cycle chart vs. AIP TGP, and state road-spend vs. excise card).
