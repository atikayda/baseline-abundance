# Livability Scale, Proven Real-World Solutions & Australian Vital Signs

**Reference architecture for `openabundance.au`**  
*Companion machine-readable file:* [`config/livability_benchmarks.json`](../config/livability_benchmarks.json)

This document defines how `openabundance.au` evaluates physical living standards across Australian electorates without relying on partisan scorecards or opaque editorial ratings. It synthesizes major international wellbeing indices, sets out a concrete 5-tier physical abundance scale with measurable thresholds, reviews empirically documented policy solutions (alongside their trade-offs), and maps free Australian vital-sign datasets and an auditable parliamentary speech bandwidth metric.

---

## 1. International Livability & Wellbeing Models

Global benchmarks increasingly measure physical living conditions, institutional quality, and ecological limits directly rather than treating Gross Domestic Product (GDP) as a sufficient proxy for human wellbeing.

| Framework | Scope & Structure | What It Captures Well | Known Blind Spots | Primary Source |
| :--- | :--- | :--- | :--- | :--- |
| **EIU Global Liveability Index** | 173 cities scored 0–100 across 5 weighted categories: **Stability (25%)**, **Culture & Environment (25%)**, **Healthcare (20%)**, **Infrastructure (20%)**, **Education (10%)**. | High-frequency city comparisons of physical utilities, transit, healthcare access, and civic stability. In 2025, **Copenhagen (98.0)** ranked #1, followed by **Vienna (97.1)** and **Zurich (97.1)** (tied #2). | Designed originally for expatriate relocation packages; underweights median-wage housing affordability, domestic inequality, and per-capita carbon footprint. | [EIU (2025)](https://www.eiu.com/n/campaigns/global-liveability-index-2025/) |
| **OECD Better Life Index** | 38 OECD countries across **11 dimensions**: Housing, Income & Wealth, Jobs, Community, Education, Environment, Civic Engagement, Health, Life Satisfaction, Safety, and Work-Life Balance. | Separates material living conditions from broader wellbeing and allows citizens to weight priorities transparently. | National averages conceal sharp electorate, regional, and tenure divides. | [OECD BLI](https://www.oecdbetterlifeindex.org/) |
| **UN HDI & SDGs** | 190+ nations via **HDI** (life expectancy, schooling, GNI per capita) plus **17 SDGs / 169 targets**; Planetary Pressures-Adjusted HDI (PHDI) discounts for emissions and material footprint. | Universal baseline for global comparison and explicit social/biosphere targets. | Standard HDI compresses near the ceiling among wealthy democracies, offering limited resolution for domestic policy trade-offs. | [UNDP HDR](https://hdr.undp.org/data-center/human-development-index) |
| **Social Progress Index (SPI)** | Strictly GDP-independent outcome index across **3 dimensions** (*Basic Human Needs*, *Foundations of Wellbeing*, *Opportunity*) and **12 components**. | Directly exposes gaps where high GDP per capita fails to produce safe shelter, low avoidable mortality, or inclusive rights. | Composite scores still require inspecting underlying physical indicators. | [Social Progress Imperative](https://www.socialprogress.org/) |
| **Doughnut Economics** | Dual boundary (Kate Raworth): **12 Social Foundation** baselines (water, food, health, housing, energy, education, voice, equity) inside **9 Planetary Boundaries** (climate, biodiversity, freshwater, air, ocean chemistry). | Connects baseline human sufficiency to ecological stability—preventing "livability" achieved by degrading life-support systems. | Downscaling global planetary ceilings to local jurisdictions requires explicit accounting rules. | [Doughnut Economics Action Lab](https://doughnuteconomics.org/) |
| **Wales Well-being of Future Generations Act (2015)** | **Hard statute** binding Welsh public bodies to **7 Well-being Goals** and **5 Ways of Working** (*long-term, prevention, integration, collaboration, involvement*), overseen by an independent **Future Generations Commissioner**. | Institutionalizes intergenerational KPIs in law rather than non-binding election rhetoric; shifted major infrastructure decisions (e.g. away from the M4 motorway expansion toward public transit). | Commissioner holds review/advisory powers rather than legislative veto; durability depends on departmental resourcing. | [Future Generations Wales](https://www.futuregenerations.wales/about-us/future-generations-act/) |
| **New Zealand Living Standards Framework (LSF)** | Treasury policy framework and public dashboard linking current wellbeing domains, governance, and **Four Capitals** (*Human, Social, Natural, Financial/Physical*). | Embeds multi-capital wealth stewardship directly inside central fiscal advice and budget trade-offs. | Policy-advisory rather than statutory; continuity fluctuates across budget cycles and governments. | [NZ Treasury LSF](https://www.treasury.govt.nz/information-and-services/nz-economy/higher-living-standards/our-living-standards-framework) |

**Design takeaway for `openabundance.au`:** Combine **GDP-independent physical outcomes** (SPI / Doughnut), **citizen-inspectable indicators** (OECD BLI), and **long-term multi-capital accountability** (Wales / NZ LSF) at the electorate level.

---

## 2. Best vs. Worst Livability: A 5-Tier Physical Abundance Scale

Comparing the top and bottom of international livability indices reveals a consistent physical divide rather than an ideological one:

- **What top-performing places consistently get right** (*Copenhagen, Vienna, Zurich, Helsinki, Tokyo, Singapore, Norway, Uruguay*): secure and affordable housing supply (either large limited-profit/public sectors or permissive by-right transit-oriented zoning), thermally efficient buildings, punctual frequent public transit and protected cycling networks, universal preventative healthcare, clean power and water, and high-trust transparent institutions that capture public value for the long term.
- **What fails in the least livable places globally** (bottom-decile EIU/SPI/UNDP outcomes): state capture diverting public budgets into patronage; collapsed water, sanitation, and power grids; chronic tenure insecurity and displacement; unmitigated exposure to extreme heat, cold, or hazardous PM2.5 air pollution; absent preventative healthcare; and violent civic instability.

### The 0–100 / 5-Tier Livability & Baseline Abundance Scale

| Tier | Score | Label | Physical Reality | Illustrative Benchmarks |
| :---: | :---: | :--- | :--- | :--- |
| **1** | **0–24** | **Survival Failure** | Unreliable water, sanitation, and electricity; acute food/shelter insecurity; high preventable mortality; hazardous environmental exposure; pervasive state capture or violent instability. | Conflict-affected or collapsed-state cities at the bottom of EIU/SPI rankings. |
| **2** | **25–49** | **Precarious** | Core utilities operate unevenly, but housing costs, leaky thermal stock, sparse transit, high underutilisation, and service deserts push large populations into chronic hardship. | Rapidly urbanizing metros with informal housing/air crises, or acutely under-serviced pockets within wealthy countries. |
| **3** | **50–69** | **Basic Stability** | Safe water, reliable grid, rule of law, and universal emergency care hold—yet structural bottlenecks (housing supply deficits, sub-18 °C winter indoor temperatures, car dependence, high medical out-of-pocket gaps, carbon-intensive grids) erode living standards for renters, younger families, disabled residents, and regional communities. | Much of contemporary suburban Australia and peer high-GDP anglophone cities: wealthy in aggregate, strained on physical fundamentals. |
| **4** | **70–84** | **Universal Baseline Abundance** | Secure, affordable, thermally safe housing; timely low-gap primary care; high-renewable firm power; frequent public/active transit; safe water and WHO-compliant air everywhere; competitive, open public institutions. | Sectoral benchmarks already achieved in Vienna (housing/transit), Finland (Housing First), Tokyo (supply elasticity), and South Australia/Denmark (renewable grids). |
| **5** | **85–100** | **High-Trust Thriving** | Universal physical abundance sustained within planetary boundaries, reinforced by high civic trust, statutory long-term stewardship of sovereign and ecological wealth, functional zero chronic homelessness, and constructive participatory governance. | Composite frontier across Copenhagen, Zurich, Vienna, Helsinki, and Norway (requiring ongoing defence against inflation and ecological overshoot). |

### Concrete Physical Thresholds: Moving Right vs. Moving Backwards

Full machine-readable bands live in [`config/livability_benchmarks.json`](../config/livability_benchmarks.json). Key physical thresholds for Australia:

| Pillar | KPI | Basic Stability (Tier 3) | Universal Abundance Target (Tier 4–5) | Australia Current Baseline (Primary Source) | Moving Backwards Signal |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Shelter & Thermal Safety** | Homelessness rate | 30–59 / 10,000 | < 30 (Tier 5: < 10 / functional zero chronic) | **48.0 / 10,000** (122,494 at 2021 Census; ABS/AIHW) | Rising SHS turnaways and working-family presentations |
| **Shelter & Thermal Safety** | Low-income rental stress (>30% income) | 25%–44% | < 25% (Tier 5: < 10%) | **42%+** of low-income private renters (RoGS / ABS CED) | Sub-1.5% vacancy rates; rents outpacing wages |
| **Shelter & Thermal Safety** | Social / limited-profit housing share | 4%–9.9% | 10%–24.9% (Tier 5: >= 25%) | **~3.8%–4.1%** of dwellings (ABS/AIHW; OECD avg ~7%) | Social stock shrinking as % of dwellings |
| **Shelter & Thermal Safety** | Indoor thermal safety (WHO >= 18 °C winter) | New builds 7-star; leaky legacy stock | Mandatory minimum rental thermal standards; 18–26 °C efficient homes | **~6.5%** of deaths cold-attributable vs **~0.45%** heat (*Lancet* 2015)—higher cold share than Sweden despite mild winters | Energy-bill rationing ("heat or eat") and winter cardiovascular/respiratory spikes |
| **Biological & Demographic Vitals** | Potentially avoidable mortality (<75 yrs) | 110–179 / 100k | < 110 / 100k (Tier 5: < 75, low gradient) | **~49%** of all deaths under 75 potentially avoidable; ~2.5x higher very remote, >3x First Nations (AIHW) | Falling GP bulk billing; widening regional/Indigenous gaps |
| **Biological & Demographic Vitals** | Total fertility rate & family affordability | 1.35–1.65 (cost-constrained gap) | 1.65–2.1 with affordable family housing & childcare | **1.48** births/woman in 2024 (292,318 births; ABS record low vs ~2.1 replacement) | Widening gap between desired and achieved family size due to rent/childcare costs |
| **Biological & Demographic Vitals** | Household food insecurity | 8%–17.9% | < 8% (Tier 5: < 2%) | **~13%** (ABS 2023); **~32%** experiencing any degree (Foodbank 2024) | Employed and disabled households increasingly reliant on food charity |
| **Biological & Demographic Vitals** | Labour underutilisation (unemp. + underemp.) | 9.5%–14.9% | < 9.5% (Tier 5: < 6%) | **~10.0%–10.6%** nationally (~4% unemp. + ~6% underemp.; ABS LF) | Rising involuntary part-time work and youth underutilisation > 20% |
| **Energy, Water & Mobility** | Clean electricity & distributed storage | 25%–54% renewables; transmission/storage lag | 55%–85%+ clean firm power; broad solar + battery access | NEM **~40%–46%** renewables; SA **70%–90%+** monthly wind/solar (AEMO/CER) | Curtailment without storage; renters locked out of electrification savings |
| **Energy, Water & Mobility** | Frequent transit (<=15-min all-day within 800m) | 25%–49% urban coverage | >= 50% (Tier 5: >= 75%, >= 50% public/active share) | Strong inner rail; sparse outer-suburban headways; QLD 50c flat fare lifting patronage | Car-dependent greenfield estates built without frequent bus/rail |
| **Energy, Water & Mobility** | Air (PM2.5) & safe drinking water | 6–14 ug/m3; remote water gaps | <= 5 ug/m3 (WHO); 100% safe drinking water everywhere | Urban ~5–8 ug/m3 outside bushfire smoke; documented remote boil-water gaps (BOM/SoE) | Persistent remote water failures; worsening biodiversity/smoke events |
| **Institutional Trust** | Open procurement, FOI & CPI | CPI 50–74; open tender 35%–59% | CPI >= 75; open tender >= 65%; real-time donation disclosure | TI CPI **77** (2024); recent AusTender sample **37.6%** open vs **62.3%** limited tender; annual-lagged federal AEC donations | Growing sole-source contracting; rising FOI refusals and delays |

---

## 3. Proven Real-World Solutions ("How Places Actually Moved the Needle")

No single policy solves every bottleneck, and every major success carries concrete fiscal or governance trade-offs. The ten cases below have multi-year empirical track records.

### Housing Supply & Affordability

1. **Vienna, Austria — Municipal & Limited-Profit Housing Scale**  
   - *Mechanism:* Multi-decade municipal land banking, ~220,000 city-owned flats (*Gemeindebauten*), and ~200,000 limited-profit housing association (GBV) dwellings regulated on cost-capped rents with broad income eligibility (~80% of residents qualify).  
   - *Measured outcome:* Over **60% of Vienna residents** live in regulated affordable housing, creating a social mix that avoids poverty concentration and anchors private rents across the city ([City of Vienna](https://socialhousing.wien/)).  
   - *Trade-offs:* Built over decades via dedicated public funding (~1% national housing payroll contribution) and residency waiting rules that favour longer-term residents over recent arrivals.

2. **Tokyo, Japan — National Streamlined By-Right Zoning**  
   - *Mechanism:* Central government defines 12 uniform, cumulative national land-use zones permitting apartments and mixed-use housing by-right near transit; local councils cannot arbitrarily veto code-compliant projects ([MLIT Japan](https://www.mlit.go.jp/en/toshi/city_plan/index.html)).  
   - *Measured outcome:* High, steady annual housing starts across Greater Tokyo have kept real rents remarkably flat over two decades despite ongoing population inflows.  
   - *Trade-offs:* Smaller average dwelling sizes, faster building turnover/depreciation, and minimal neighbourhood veto over adjacent density increases.

3. **Finland — National *Housing First* Strategy (ARA / Y-Foundation)**  
   - *Mechanism:* Provides permanent, unconditional tenancy paired with wrap-around mental health and addiction support—removing sobriety prerequisites and converting congregate shelters into self-contained apartments ([Y-Foundation](https://ysaatio.fi/en/housing-first-finland)).  
   - *Measured outcome:* Long-term/chronic homelessness fell by **~68%** from 2008 onward (tracked annually by ARA), generating downstream savings in emergency healthcare and justice costs.  
   - *Trade-offs:* Requires sustained capital funding for small affordable units and intact social-security floors; post-2023 inflation and housing-benefit cuts produced a partial uptick in homelessness, demonstrating that gains must be continuously maintained.

4. **Singapore — HDB Public Master-Planning & Land-Value Capture**  
   - *Mechanism:* Public land assembly under the Land Acquisition Act, transit-integrated HDB new towns, 99-year leases, and Central Provident Fund savings integration ([HDB](https://www.hdb.gov.sg/)).  
   - *Measured outcome:* Roughly **80% of Singapore's resident population** lives in HDB flats with near-90% resident homeownership and integrated local amenities.  
   - *Trade-offs:* Relies on unitary city-state governance and compulsory land acquisition powers that face different constitutional constraints in federal democracies; excludes most temporary migrant workers and creates 99-year lease-decay policy questions.

### Energy & Resource Wealth

5. **Norway — Sovereign Wealth Fund & Resource Rent Capture**  
   - *Mechanism:* A **78%** marginal petroleum profit tax (22% corporate + 56% special resource tax) invested offshore in the **Government Pension Fund Global** ([NBIM](https://www.nbim.no/en/)), governed by a fiscal rule capping annual budget transfers around the fund's ~3% expected real return.  
   - *Measured outcome:* Built the world's largest sovereign wealth fund (>USD 1.7 trillion), buffering Norway against commodity boom-bust cycles while financing long-term public services.  
   - *Trade-offs:* Depends on external fossil-fuel exports while decarbonising domestically, and demands durable cross-party discipline to avoid raiding the fund during political cycles.

6. **South Australia & Denmark — High-Renewable Grid Integration**  
   - *Mechanism:* Scaling wind and rooftop/utility solar backed by grid-scale batteries, synchronous condensers, smart inverter standards, and strong interconnectors ([AEMO ISP](https://aemo.com.au/energy-systems/major-publications/integrated-system-plan-isp)).  
   - *Measured outcome:* South Australia closed its last coal station in 2016 and regularly meets **70%–90%+** of monthly electricity demand from wind and solar (occasionally exceeding 100% of operational demand from solar alone), proving gigawatt-scale grids can operate safely at high variable renewable shares.  
   - *Trade-offs:* Demands upfront transmission build-out, grid-forming battery/inertia engineering, and reliable firming capacity for multi-day low-wind/low-sun periods.

7. **Uruguay — Cross-Party Clean Grid, Universal Services & Democratic Inclusion**  
   - *Mechanism:* A 2008 cross-party national energy pact pairing public utility auctions (UTE) with wind, hydro, biomass, and solar build-out ([MIEM Uruguay](https://www.gub.uy/ministerio-industria-energia-mineria/)); universal healthcare under the **SNIS** (integrating public provider ASSE and non-profit *mutualistas* through national fund FONASA); universal public school digital access through **Plan Ceibal** ([Ceibal](https://ceibal.edu.uy/)); high democratic transparency (leading Latin America in Transparency International's CPI); and statutory human-rights protections including **Law 19,684** (2018 Comprehensive Law for Trans Persons, [IMPO](https://www.impo.com.uy/bases/leyes/19684-2018)).  
   - *Measured outcome:* Lifted renewable electricity to **~98%** within a decade, transforming Uruguay from an oil importer facing blackouts into a net clean-electricity exporter while expanding universal health coverage and closing early student digital divides without relying on fossil-fuel sovereign wealth.  
   - *Trade-offs:* Faces high retail cost of living relative to local wages, persistent upper-secondary school completion gaps compared with OECD peers, rising organised-crime/homicide security pressures, and ongoing practical gaps in employment and healthcare implementation under Law 19,684.

### Transport & Cities

8. **Copenhagen & the Netherlands — Protected Active Mobility Networks**  
   - *Mechanism:* Continuous curb-separated cycleways, protected intersections, signal priority, and seamless bike-rail station integration.  
   - *Measured outcome:* Over 40%–50% of inner-Copenhagen commuter trips take place by bicycle with low fatality rates per kilometre and measurable public-health dividends.  
   - *Trade-offs:* Reallocating kerbside parking and traffic lanes from private cars requires sustained local political commitment; in hilly or hot Australian suburbs, pairing protected lanes with e-bike adoption significantly improves practicality.

9. **Queensland 50c Fares, Vienna €365 Pass & Luxembourg Free Transit**  
   - *Mechanism:* Simplified ultra-affordable pricing—Queensland's permanent **$0.50 flat fare** across Translink (introduced August 2024; [Translink](https://translink.com.au/tickets-and-fares/50-cent-fares)), Vienna's **€365/year** (~€1/day) annual pass, and Luxembourg's fare-free national network (2020).  
   - *Measured outcome:* Queensland saw double-digit patronage growth well above pre-pandemic baselines alongside immediate household cost-of-living savings; Vienna now counts more annual transit pass holders than registered private cars.  
   - *Trade-offs:* Reduces farebox recovery and increases reliance on general revenue; transport researchers caution that fare cuts deliver the greatest long-term mode shift when paired with higher service frequency rather than substituting for network expansion.

### Long-Term Governance & Anti-Distraction

10. **Wales — Future Generations Commissioner (2015 Act)**  
    - *Mechanism:* Statutory requirement for public bodies to publish long-term wellbeing objectives audited by an independent Commissioner.  
    - *Measured outcome:* Elevated preventative health, climate resilience, and public transit inside capital investment appraisals.  
    - *Trade-offs:* Advisory authority requires active ministerial and Treasury alignment to prevent box-ticking compliance.

11. **Taiwan — vTaiwan & Pol.is Bridging Consensus**  
    - *Mechanism:* Open-source deliberation platform ([vTaiwan](https://info.vtaiwan.tw/)) that maps participant viewpoints spatially and surfaces statements achieving cross-faction consensus instead of rewarding polarizing outrage.  
    - *Measured outcome:* Resolved stalled regulatory disputes (including ridesharing and digital commerce rules) with broad cross-stakeholder legitimacy.  
    - *Trade-offs:* Works best for clearly scoped regulatory questions and requires deliberate offline outreach so participation does not skew solely toward tech-fluent demographics.

---

## 4. Australian Vital Signs & Objective Parliamentary Attention Audit

### Free Australian Open Datasets for Vital Signs

| Vital Sign | Primary Dataset & Provider | Access / Endpoint | License | Join Keys | Key Empirical Signal |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Deaths & Excess Mortality** | ABS Deaths & Provisional Mortality | `data.api.abs.gov.au/rest/data/ABS,DEATHS_SUMMARY` | CC BY 4.0 (keyless) | State, SA4, SA3, LGA | All-cause mortality, life expectancy, provisional excess deaths |
| **Preventable Mortality** | AIHW Potentially Avoidable Deaths | [aihw.gov.au](https://www.aihw.gov.au/reports/life-expectancy-death/deaths-in-australia/data) | CC BY 4.0 (keyless) | PHN, SA3, Remoteness, SEIFA | ~49% of under-75 deaths potentially avoidable; remote & Indigenous disparities |
| **Births & Fertility** | ABS Births, Australia | `data.api.abs.gov.au/rest/data/ABS,BIRTHS_SUMMARY` | CC BY 4.0 (keyless) | State, SA4, SA2, LGA | Record-low 2024 TFR of **1.48** (292,318 births); median maternal age 32.1 |
| **Jobs & Underemployment** | ABS Labour Force | `data.api.abs.gov.au/rest/data/ABS,LF` | CC BY 4.0 (keyless) | State, SA4 | Monthly unemployment + underemployment (~10%+ combined underutilisation) |
| **Disability & Support Access** | ABS SDAC & NDIS Quarterly Data | [dataresearch.ndis.gov.au](https://dataresearch.ndis.gov.au/data-downloads) | CC BY 4.0 (keyless) | State, LGA, SA4, District | 21.4% disability prevalence; NDIS utilisation and regional thin-market gaps |
| **Food Insecurity** | ABS Food Security & Foodbank Report | [abs.gov.au](https://www.abs.gov.au/statistics/health/health-conditions-and-risks/food-security) / [foodbank.org.au](https://reports.foodbank.org.au/) | CC BY 4.0 / Public | State, Remoteness, Household | Meal skipping and food-relief reliance among renters, working families, and disabled households |
| **Indoor Thermal Safety** | CSIRO Australian Housing Data (NatHERS) + Peer-Reviewed Mortality Studies | [ahd.csiro.au](https://ahd.csiro.au/) / *Lancet* (2015) / WHO (2018) | CC BY 4.0 (CSIRO) | Postcode, Climate Zone | Legacy housing thermal ratings linked to Australia's high cold-attributable death share (~6.5% vs Sweden) |

### Why High-Emotion Debates Consume Bandwidth (Political-Communications Context)

Political science offers well-established, non-conspiratorial mechanisms explaining why parliamentary and media time often diverges from slow-moving physical bottlenecks:

- **Agenda-setting & limited carrying capacity** (McCombs & Shaw, 1972; Baumgartner & Jones, 1993): Legislatures and newsrooms have a fixed number of sitting hours and front-page slots. Acute, emotionally salient events crowd out slower, multi-decade structural problems (such as building codes, grid transmission, or land-use reform).
- **Episodic vs. thematic framing** (Iyengar, 1991): Broadcast and digital media disproportionately reward single-incident, person-centred conflict ("episodic framing") over systemic trend analysis ("thematic framing"), incentivizing rapid-response bills and censure motions.
- **Symbolic vs. material politics** (Edelman, 1964): Visible legislative gestures carry low immediate fiscal cost and clear partisan signalling, whereas physical infrastructure and housing supply reform require multi-term capital spending whose benefits often accrue after the next election cycle.

At the same time, fairness requires acknowledging **proponents' stated rationales**: supporters of online-safety laws, social-media age limits, or national-security and social-cohesion motions argue these address acute harms to children, public safety, and community trust that cannot wait for long-term economic reforms. Rather than guessing motives, `openabundance.au` measures **actual parliamentary floor bandwidth** directly from primary Hansard XML.

### Objective Metric: Parliamentary Speech Bandwidth Share (Live 2026 Audit)

Computed directly from our local `data/processed/hansard_fts.sqlite` and `data/processed/direct_votes.json` covering **40 House of Representatives sitting days (`2026-05-27` to `2026-11-26`)**: **10,965 speeches** (`10,650` named MP speeches; **4,432,182 total words**) and **199 recorded floor divisions**.

> **Important methodological safeguard:** Naive SQLite FTS5 searches using the `porter` stemmer falsely conflate `"the House"` (House of Representatives) with `"housing"` (both stem to `hous`), inflating `"housing"` speech share from **14.50%** to **35.01%**. All figures below use exact case-insensitive word-boundary regular expressions published verbatim in `config/livability_benchmarks.json`. Categories are non-exclusive because a single speech may address multiple domains.

| Parliamentary Domain | Matching Speeches (of 10,965) | % of Speeches | % of Spoken Words | Floor Divisions in Topic (of 199) |
| :--- | :---: | :---: | :---: | :---: |
| **Health, Medicare, Aged Care & NDIS** | 1,816 | **16.56%** | 33.78% | 48 |
| **Cost of Living, Wages & Childcare** | 1,686 | **15.38%** | 32.75% | 63 *(Economy / Tax / Cost of Living)* |
| **Housing, Rent, Mortgages & Homelessness** | 1,590 | **14.50%** | 24.27% | **0** *(housing-titled bills)* |
| **Water, Climate & Biosphere** | 643 | **5.86%** | 11.13% | 6 *(combined Energy & Climate)* |
| **Online Safety, Social Media & Cultural Debates** | 621 | **5.66%** | 12.02% | — *(included in Other / Motions)* |
| **Clean Energy, Renewables & Grid** | 616 | **5.62%** | 11.69% | 6 *(combined Energy & Climate)* |
| **Procedural, Standing Orders & Censure** | 584 | **5.33%** | 2.83% | — *(462 / 4.21% purely procedural, zero physical KPI mention)* |
| **Integrity, Anti-Corruption & Transparency** | 498 | **4.54%** | 13.02% | 18 |
| **Infrastructure, Public Transport & Broadband** | 357 | **3.26%** | 7.45% | — |
| **Union: Any Structural Physical KPI (6 physical domains)** | **4,535** | **41.36%** | **68.40%** | — |

**What this empirical baseline shows (strictly from the record):**
1. Substantive physical topics are **not absent**: **41.36% of speeches** and **68.40% of spoken words** mention at least one structural physical domain (because substantive bill debates are far longer than short points of order and procedural interjections).
2. **Bandwidth parity between structural bottlenecks and high-salience/procedural debates:** Infrastructure & public transport (**3.26%**), integrity & accountability (**4.54%**), clean energy & grid (**5.62%**), and water/biosphere (**5.86%**) each received roughly the same or less speech share than online-safety/social-media/cultural debates (**5.66%**) or procedural/censure disputes (**5.33%**).
3. **Speech-to-Legislation Gap:** Housing & shelter appeared in **1,590 House speeches (14.50%)**, yet **0 of 199** recorded floor divisions during that exact 40-sitting-day window were on housing-titled legislation—an auditable gap between floor rhetoric and legislative division throughput that citizens can verify directly in `hansard_fts.sqlite` and `direct_votes.json`.
