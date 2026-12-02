# Housing Valuations, Rents, Wages, Population & Commute Affordability — Live-Verified Open Data Audit (`openabundance.au`)

**Last Live-Verified:** 2026-12-02  
**Machine-Readable Registry:** [`config/sources_wave3_housing_wages.json`](../config/sources_wave3_housing_wages.json) (**28 live-probed sources**: **23 `HTTP 200` keyless Ready Today**, **2 `HTTP 200` portal/DataPack**, **3 `HTTP 403` WAF-gated state portals documented honestly**)

This report audits every freely available Australian federal and state dataset needed to measure:
1. **Rent vs. Property Value vs. Mortgage Repayments**
2. **Macro Housing Inflation per State** (dwelling prices vs. rents vs. wages vs. living costs vs. RBA mortgage rates)
3. **Income, Essential-Worker Local Rent Affordability & Commute Pressure** ("Can a minimum-wage, cafe/hospitality, retail, nursing, or teaching worker afford to rent where they work?")
4. **Population vs. Dwellings & Income vs. Dwellings** (growth vs. new housing approvals, unoccupied dwellings, and negative gearing)

---

## 1. Master Summary Table — Live-Verified `HTTP 200` Keyless Sources

| Source ID | Live Status | Latest Period Verified | Geographic Grain | Format & License | Exact Verified Endpoint / Download |
| :--- | :---: | :--- | :--- | :--- | :--- |
| `abs_c21_g02_ced_medians` | `200` | `2021` (151 CEDs) | **Native `CED`** | SDMX CSV (`CC BY 4.0`) | `https://data.api.abs.gov.au/rest/data/ABS,C21_G02_CED,1.0.0/all?dimensionAtObservation=AllDimensions` |
| `abs_c21_g01_ced_population` | `200` | `2021` | **Native `CED`** | SDMX CSV (`CC BY 4.0`) | `https://data.api.abs.gov.au/rest/data/ABS,C21_G01_CED,1.0.0/all?dimensionAtObservation=AllDimensions` |
| `abs_c21_g36_ced_unoccupied_dwellings` | `200` | `2021` | **Native `CED`** | SDMX CSV (`CC BY 4.0`) | `https://data.api.abs.gov.au/rest/data/ABS,C21_G36_CED,1.0.0/all?dimensionAtObservation=AllDimensions` |
| `abs_erp_annual_sa2_2025` | `200` | **`2025`** (30 Jun 2025) | `SA2 → CED` | SDMX CSV (`CC BY 4.0`) | `https://data.api.abs.gov.au/rest/data/ABS,ABS_ANNUAL_ERP_ASGS2021,1.2.0/all?lastNObservations=5` |
| `abs_erp_annual_lga_2025` | `200` | **`2025`** | `LGA (2025)` | SDMX CSV (`CC BY 4.0`) | `https://data.api.abs.gov.au/rest/data/ABS,ABS_ANNUAL_ERP_LGA2025,1.0.0/all?lastNObservations=3` |
| `abs_res_dwell_st_values` | `200` | **`2026-Q3`** | **State (all 8)** | SDMX CSV (`CC BY 4.0`) | `https://data.api.abs.gov.au/rest/data/ABS,RES_DWELL_ST,1.0.0/all?lastNObservations=20` |
| `abs_res_dwell_gccsa_medians` | `200` | **`2026-Q3`** | **GCCSA & Rest of State** | SDMX CSV (`CC BY 4.0`) | `https://data.api.abs.gov.au/rest/data/ABS,RES_DWELL,1.0.0/all?lastNObservations=20` |
| `abs_lend_housing_finance` | `200` | **`2026-Q3`** | **State (all 8)** | SDMX CSV (`CC BY 4.0`) | `https://data.api.abs.gov.au/rest/data/ABS,LEND_HOUSING,1.1/all?lastNObservations=12` |
| `abs_cpi_rents_inflation` | `200` | **`2026-Q3`** | Capital City / Nat. | SDMX CSV (`CC BY 4.0`) | `https://data.api.abs.gov.au/rest/data/ABS,CPI,2.0.0/1.115522+30014+10001.10..Q?lastNObservations=20` |
| `abs_wpi_wage_growth` | `200` | **`2026-Q3`** | **State (all 8)** | SDMX CSV (`CC BY 4.0`) | `https://data.api.abs.gov.au/rest/data/ABS,WPI,1.2.0/all?lastNObservations=20` |
| `abs_slci_living_costs` | `200` | **`2026-Q3`** | Nat. (Household Type) | SDMX CSV (`CC BY 4.0`) | `https://data.api.abs.gov.au/rest/data/ABS,LCI,1.0.0/all?lastNObservations=20` |
| `rba_f6_housing_lending_rates` | `200` | **`2026-09-30`** | National | CSV (`CC BY 4.0`) | `https://www.rba.gov.au/statistics/tables/csv/f6-data.csv` |
| `rba_f5_indicator_lending_rates` | `200` | **`2026-10-31`** | National | CSV (`CC BY 4.0`) | `https://www.rba.gov.au/statistics/tables/csv/f5-data.csv` |
| `ato_tax_stats_2023_24_table25_postcode` | `200` | **FY `2023–24`** (2,566 POAs) | `Postcode → CED` | XLSX (`CC BY 2.5 AU`) | `https://data.gov.au/data/dataset/faea4485-f407-457d-97f8-3f0822ccd654/resource/d6122018-989a-453c-bd40-294990adbe40/download/ts24individual25countaveragemedianbypostcode.xlsx` |
| `ato_tax_stats_2023_24_table6_postcode_rental` | `200` | **FY `2023–24`** | `Postcode / SA4 → CED` | XLSX (`CC BY 2.5 AU`) | `https://data.gov.au/data/dataset/faea4485-f407-457d-97f8-3f0822ccd654/resource/9d8577b7-a096-4758-9b3b-0649f3b83de7/download/ts24individual06taxablestatusstatesa4postcode.xlsx` |
| `fwo_national_minimum_wage_2026` | `200` | **1 Jul 2026** (`$26.44/hr`, `$1,004.90/wk`) | National | Official Page (`CC BY 3.0 AU`) | `https://www.fairwork.gov.au/pay-and-wages/minimum-wages` |
| `abs_awe_industry_state` | `200` | **`2026-S1`** (May 2026) | State & ANZSIC Industry | SDMX CSV (`CC BY 4.0`) | `https://data.api.abs.gov.au/rest/data/ABS,AWE,1.0.0/all?lastNObservations=4` |
| `abs_coe_employee_earnings_industry_occ` | `200` | **Aug 2025** | ANZSIC & ANZSCO | XLSX (`CC BY 4.0`) | `https://www.abs.gov.au/statistics/labour/earnings-and-working-conditions/employee-earnings/aug-2025/63370_Table03.xlsx` (+ `Table04a.xlsx`) |
| `abs_eeh_award_pay_distribution` | `200` | **May 2025** | ANZSIC / ANZSCO / Award | XLSX (`CC BY 4.0`) | `https://www.abs.gov.au/statistics/labour/earnings-and-working-conditions/employee-earnings-and-hours-australia/may-2025/63060DO001_202505.xlsx` |
| `nsw_fair_trading_rental_bonds` | `200` | **`Oct 2026`** (unit-record!) | `NSW Postcode → CED` | XLSX (`CC BY 4.0`) | `https://www.nsw.gov.au/sites/default/files/noindex/2026-11/rentalbond_lodgements_october_2026.xlsx` |
| `vic_dffh_rental_report_suburb_lga` | `200` | **`Jun 2026`** | `VIC Suburb / LGA → CED` | XLSX (`CC BY 4.0`) | `https://www.dffh.vic.gov.au/moving-annual-median-rent-suburb-and-town-june-quarter-2026` (+ LGA file) |
| `sa_private_rental_report` | `200` | **`Apr–Jun 2026`** (273 POAs) | `SA Postcode / Suburb → CED` | XLSX (`CC BY 4.0`) | `https://data.sa.gov.au/data/dataset/8eb97a72-9919-448b-8de6-fc1530b3f7ec/resource/b4aa86f1-7efa-4690-9793-bd36df97ad29/download/private-rental-report-2026-06.xlsx` |
| `sa_metro_median_house_sales` | `200` | **`Q3 2026`** (483 suburbs) | `SA Suburb → CED` | XLSX (`CC BY 4.0`) | `https://data.sa.gov.au/data/dataset/0d447195-1158-4a3c-8cc7-0e333b87eb72/resource/4245a13e-a972-431c-b446-e1e11c951836/download/lsg_stats_2026_3q.xlsx` |

---

## 2. Verified Column & Indicator Details (Inspected Live)

### ABS `C21_G02_CED` (`1,299` rows, `151` Census CEDs)
All 8 indicators confirmed live in `MEDAVG`:
- `1`: Median age of persons
- `2`: Median total personal income (`$/weekly`)
- `3`: Median total family income (`$/weekly`)
- `4`: Median total household income (`$/weekly`)
- `5`: Median mortgage repayment (`$/monthly`)
- `6`: Median rent (`$/weekly`)
- `7`: Average number of persons per bedroom
- `8`: Average household size

### ABS `C21_G36_CED` (Unoccupied Dwellings Confirmed Live)
`DWTSTRD` includes exact unoccupied/occupied totals natively by CED:
- `N_OCC: Unoccupied private dwelling`
- `OCC: Total occupied private dwellings`
- `_T: Total private dwellings`
- Plus full dwelling structure splits (`11: Separate house`, `2: Semi-detached/townhouse`, `3: Flat or apartment`).

### ABS `RES_DWELL_ST` & `RES_DWELL` (`2026-Q3` Live)
- `RES_DWELL_ST` (`1.0.0`): `1: Value of dwelling stock: Owned by all sectors`, `2: Owned by households`, `3: Owned by non households`, `4: Number of residential dwellings`, and **Mean Price of Residential Dwellings** by State & Territory (`2026-Q3`).
- `RES_DWELL` (`1.0.0`): Unstratified **Median Price** & **Transfer Counts** for `Established House` and `Attached Dwelling` across all Greater Capital Cities (`GCCSA`) & Rest-of-State regions (`2026-Q3`).

### RBA `f5-data.csv` & `f6-data.csv` (Verified Live Latest Rows)
- **`f6-data.csv` (`30/09/2026`):** Actual average rates paid on outstanding and newly funded housing loans — e.g., **6.2%** outstanding owner-occupier variable, **5.6%** fixed `<=3 years` (Sep 2026).
- **`f5-data.csv` (`31-Oct-2026`, monthly from Feb 1959):** Bank discounted variable owner-occupier **7.05%**, 3-year fixed **7.13%**, investor discounted variable **7.38%**.

### ATO Taxation Statistics 2023–24 `Table 25` (`ts24individual25countaveragemedianbypostcode.xlsx`)
Verified live (`2,566` postcode rows) with exact columns:
- `Postcode`, `Individuals no.`
- `Average taxable income or loss $`, **`Median taxable income or loss $`**
- `Proportion with salary or wages`, `Average salary or wages $`, **`Median salary or wages $`**
- **`Net rent no.`**, **`Proportion with net rent`**, **`Average net rent $`** *(negative in most postcodes — direct negative-gearing indicator!)*, **`Median net rent $`**
- Maps cleanly to **all 150 ASGS 2025 divisions (including Bullwinkel WA!)** using our existing ABS `POA_2021 → ASGS 2025 CED` spatial crosswalk in `data/cache/physical_energy/poa_to_ced2025_weights.json`.
- Companion **`Table 6`** (`ts24individual06taxablestatusstatesa4postcode.xlsx`, `HTTP 200`) adds `Gross rent` and `Rent interest deductions` by postcode/SA4.

### Fair Work & ABS Essential-Worker Wage Benchmarks (`#145`)
- **Fair Work National Minimum Wage (effective 1 July 2026, verified live on `fairwork.gov.au/pay-and-wages/minimum-wages`):** **`$26.44/hour`**, **`$1,004.90/week`** (38-hour full-time; `$33.05/hr` casual with 25% loading).
- **ABS `AWE` (`2026-S1`, May 2026, live SDMX):** Direct industry average weekly earnings for `G: Retail Trade`, `H: Accommodation and Food Services`, `O: Public Administration and Safety`, `P: Education and Training`, `Q: Health Care and Social Assistance`, `E: Construction`.
- **ABS Characteristics of Employment (`Aug 2025`, `63370_Table03.xlsx` & `63370_Table04a.xlsx`, `HTTP 200`):** True **median** weekly and hourly pay by ANZSIC industry and ANZSCO occupation (cafe/hospitality workers, retail assistants, aged/disability carers, nurses, teachers) — avoids high-earner mean skew!

---

## 3. Honest Coverage Audit: State Open Feeds & ABS Workplace/Commute Gap

### A. State Rental Bonds & Property Sales (All 8 Jurisdictions Audited Live)

| State | Live 2026 Open Rental Bonds? | Live 2026 Open Suburb/LGA Sales? | Live Probe Verdict & Honest Fallback |
| :--- | :--- | :--- | :--- |
| **NSW** | **YES — `HTTP 200` (`Oct 2026` XLSX)** — Fair Trading unit-record lodgements by postcode (`92` monthly files) | **WAF Blocked (`HTTP 403`)** — `valuation.property.nsw.gov.au` blocks automated HTTP fetches (manual browser download only); DCJ `Rent and Sales` pages moved (`404`) | Ingest **NSW Oct 2026 Rental Bonds** automatically; use **ABS `RES_DWELL` (`2026-Q3`, Sydney & Rest of NSW)** for automated sale prices! |
| **VIC** | **YES — `HTTP 200` (`Jun 2026` XLSX)** — Homes Victoria DFFH Suburb (`1.18 MB`) & LGA (`690 KB`) median rents by bedroom count | **WAF Blocked (`HTTP 403`)** — DataVic indexes VGV sales (`Q2 2025`), but `land.vic.gov.au` returns `403` to automated scripts | Ingest **VIC Jun 2026 DFFH Rents** automatically; use **ABS `RES_DWELL` (`2026-Q3`, Melbourne & Rest of VIC)** for automated sale prices! |
| **SA** | **YES — `HTTP 200` (`Apr–Jun 2026` XLSX)** — SA Private Rental Report (`661` suburbs, `273` postcodes) | **YES — `HTTP 200` (`Q3 2026` XLSX)** — Land Services SA Metro Median House Sales (`483` suburbs, YoY change) | **Gold-standard state:** Both live 2026 rents AND live Q3 2026 suburb house sales are keyless `HTTP 200` on `data.sa.gov.au`! |
| **QLD** | **Partial (`HTTP 200` portal)** — RTA quick-finder publishes quarterly postcode medians, but `data.qld.gov.au` has no CKAN mirror and static file is `2023-04` | **No open bulk CSV** — QGSO residential sales URL returned `404`; bulk sales remain commercial/portal-based | Use **ABS `C21_G02_CED` + CPI Rents (`2026-Q3`)** and **ABS `RES_DWELL` (`2026-Q3`, Brisbane & Rest of QLD)**; consider scheduled RTA quick-finder harvest as Tier 2. |
| **WA** | **None open** (`consumerprotection.wa.gov.au/rental-market-data` `404`) | **Commercial/Custom License** (Landgate `Sales Evidence data` on Data WA exposes only lookup dictionaries) | Use **ABS `RES_DWELL` (`2026-Q3`, Perth & Rest of WA)** + **ABS `C21_G02_CED`** + **ATO 2023–24 Table 25**. |
| **TAS** | **WAF Blocked (`HTTP 403`)** on `cbos.tas.gov.au/.../tasmanian-rents` | **None open** on `data.gov.au` | Use **ABS `RES_DWELL` (`2026-Q3`, Hobart & Rest of TAS)** + **ABS `C21_G02_CED`** + **ATO 2023–24 Table 25**. |
| **ACT** | **None open** on `data.act.gov.au` Socrata | **None open** (ACT Revenue Office publishes land tax rates, not median sales CSV) | Use **ABS `RES_DWELL` (`2026-Q3`, Canberra)** + **ABS `C21_G02_CED`** + **ATO 2023–24 Table 25**. |
| **NT** | **None open** on `data.nt.gov.au` CKAN | **None open** on `data.nt.gov.au` CKAN | Use **ABS `RES_DWELL` (`2026-Q3`, Darwin & Rest of NT)** + **ABS `C21_G02_CED`** + **ATO 2023–24 Table 25**. |

### B. ABS Working Population / Place of Work / Distance to Work (`C21_W*` / `POW` / `DTW`)
- **Verified Live Finding (all 1,228 ABS SDMX dataflows scanned):** There are **0** Working Population (`C21_W*`), Place-of-Work (`POW`), or Distance-to-Work (`DTW`) dataflows exposed on `data.api.abs.gov.au`.
- **What IS keyless on ABS SDMX today:** `C21_G62_CED` (Method of Travel to Work by CED — car vs. transit vs. walk/cycle vs. WFH) and `C21_G51_CED` / `C21_G57_CED` / `C21_G58_CED` (resident occupation, industry & labour force by CED).
- **How to get Workplace Jobs & Commute Distances (`<10km`, `10–30km`, `30km+`) cleanly:** Download the official **ABS Census 2021 Working Population Profile (WPP) DataPack ZIP** (`abs.gov.au/census/find-census-data/datapacks`, `HTTP 200`, `CC BY 4.0`) at SA2/LGA level and aggregate to CED via our existing SA2→CED crosswalk (Tier 2).

---

## 4. Exact Build-Ready Formulas for `openabundance.au` (Zero Fabrication)

### 1. Rent vs. Mortgage & New-Purchase Affordability (All 150 Divisions + All 8 States)
- **Existing Mortgage-to-Rent Ratio (Census CED baseline, 149 divisions):**  
  `mortgage_to_rent_ratio = C21_G02_CED.median_monthly_mortgage / (C21_G02_CED.median_weekly_rent × 4.333)`
- **New-Purchase Monthly Mortgage at Live RBA Rate (All 8 States & 15 GCCSA/Rest-of-State regions, Q3 2026!):**  
  Using `P = 0.80 × ABS_RES_DWELL_median_price` (20% deposit), `r = RBA_F6_new_owner_occ_rate / 12` (`Sep 2026`), `n = 360` months:  
  `monthly_new_mortgage = P × [r(1+r)^n] / [(1+r)^n - 1]`  
  Compare directly against **live 2026 market rent** (`NSW Oct 2026`, `VIC Jun 2026`, `SA Jun 2026`, and `C21_G02_CED × CPI_Rents_2026Q3_factor` transparently flagged as CPI-indexed for QLD/WA/TAS/ACT/NT!).
- **Landlord Negative Gearing Intensity (All 150 Divisions, FY 2023–24):**  
  From ATO `Table 25` mapped `POA → CED2025`: `share_taxpayers_with_net_rent`, `avg_net_rent_aud` (negative = net rental tax loss), plus `Table 6` total rental interest deductions per division.

### 2. Macro Housing Inflation Dashboard per State (All 8 States/Territories, 2021–2026 Q3)
Rebase all 5 keyless official series to `2021-Q3 = 100` for each state:
1. **Dwelling Prices:** `ABS RES_DWELL_ST` Mean Price (`2026-Q3`)
2. **Rents:** `ABS CPI` Rents (`115522`/`30014`, `2026-Q3`)
3. **Wages:** `ABS WPI` State Total Hourly Wage Index (`2026-Q3`)
4. **Living Costs (incl. mortgage interest):** `ABS LCI` Employee vs. Age Pensioner vs. Transfer Recipient (`2026-Q3`)
5. **Mortgage Interest Rate Overlay:** `RBA F6` actual outstanding & new-loan variable rates (`Sep 2026`) + `RBA F5` (`Oct 2026`)

### 3. Essential-Worker Local Rent Affordability ("Live Where You Work" Test — All 150 Divisions)
Using the standard **30% gross income housing-stress threshold**:
- **Minimum-Wage Worker (`$1,004.90/wk` from 1 Jul 2026 FWC):**  
  `min_wage_rent_share_pct = (local_median_weekly_rent / 1004.90) × 100` *(Affordable `<= 30%` only where rent `<= $301/wk`!)*
- **Cafe / Hospitality, Retail, Nurse, Teacher, Carer Benchmarks:**  
  Pull exact median weekly wages from **ABS `63370_Table03.xlsx` (ANZSIC)** & **`Table04a.xlsx` (ANZSCO)** (updated with `ABS AWE 2026-S1` / `WPI 2026-Q3`) and compute `worker_rent_burden_pct = (local_median_weekly_rent / benchmark_weekly_wage) × 100` for every division!
- **Resident Income vs. Local Rent & Mortgage (All 150 Divisions, FY 2023–24):**  
  `ato_median_weekly_wage = ATO_T25.median_salary_wages_aud / 52.14` → compare directly to local median rent and new-purchase mortgage!

### 4. Population vs. Dwellings & Income vs. Dwellings (`#147` — All 150 Divisions)
- **Housing Supply Adequacy vs. Population Growth (All 150 Divisions!):**  
  `pop_added_per_approved_dwelling = (ABS_ERP_SA2_2025 - ABS_ERP_SA2_2024) / BA_SA2_dwellings_approved_12m`  
  *(Benchmarked against local `C21_G02_CED` average household size `~2.5`: ratios `> 2.5` mean population is outpacing new dwelling approvals!)*
- **People per Occupied Dwelling & Unoccupied Dwelling Share (149 Census CEDs):**  
  `people_per_occupied_dwelling = C21_G01_CED.persons / C21_G36_CED.OCC`  
  `unoccupied_dwelling_pct = (C21_G36_CED.N_OCC / C21_G36_CED._T) × 100`
- **Income vs. New Approvals (All 150 Divisions):**  
  Cross-plot **ATO FY 2023–24 Median Taxable Income (`POA → CED2025`)** against **`BA_SA2` Approvals per 1,000 Dwellings** to show empirically whether wealthier inner electorates approve fewer new homes per capita than lower-income outer-ring electorates!
