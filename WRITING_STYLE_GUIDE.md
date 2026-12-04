# Writing Style Guide

Every public page on `openabundance.au` uses plain Australian English modelled on ABC News, Grattan Institute, and ABS reporting. Readers come here for primary records and local numbers, not commentary or rhetoric.

## Protected Site Theme (Never Strip)

The project's core editorial framing was requested explicitly by the site owner and must never be stripped or watered down during copy edits:

- **Cut through the noise to get to the facts:** do not let manufactured or fake outrage news cycles distract from measurable long-term outcomes.
- **Hold elected leaders accountable via real KPIs:** treat official public records as plain, observable performance indicators.
- **Test long-term capability and custodianship:** judge how capable leaders are of running the country not just this week, month, year, or election cycle, but as custodians of Australia's natural resources, public finances, national debt, ecology, broad prosperity, and independence from corporate pressure.

## Perspective: Pro-Abundance & People-First

Every headline, summary, explainer box, and "Why it is contested" note must be written from a **pro-abundance, ordinary-person perspective**:

- **Centre people with the least leverage.** Write from the lived reality of ordinary Australians, especially those most exposed to bottlenecks and cost shocks: renters, low-wage and casual workers, JobSeeker and pension recipients, remote First Nations communities, humanitarian and recent migrant arrivals, outer-suburb car-dependent commuters, and families priced out of GPs, childcare, or insurance.
- **Never adopt lobbyist, corporate, or political-PR framing as the baseline voice.** If a paragraph sounds like it is advocating for property developers, landlords, insurers, supermarkets, energy retailers, mining corporations, private clinics, or politicians (for example, framing housing rules around developers' holding interest, tax concessions around investor comfort, medical gap fees around clinic overheads, or corporate subsidies from a margin-defence angle), rewrite it from the public-interest and household perspective.
- **Keep both sides of real bottlenecks honest.** When planning rules, approval waits, or regulations are discussed, acknowledge why good protections exist (flood safety, tree canopy, build quality, infrastructure) alongside restrictive zoning AND private delivery stalls (staged releases, unbuilt approvals, thin public housing supply).
- **Stay strictly factual and non-ideological.** Zero ideology labels (`socialism`, `communism`, `capitalism`, `left-wing`, `right-wing`) and zero preaching: let primary official records speak plainly from the everyday reality of ordinary households.

## Write for Everyday Readers: Fewer Words, No Degree Needed

Not every reader has a university degree or works in policy. Keep copy simple, concrete, and short: **use fewer words when fewer words will do**.

- **Target Year 9/10 plain English and `< 18` words per sentence.** Split dense multi-clause sentences into two short ones. Cut throat-clearing and redundant modifiers.
- **Translate policy and academic jargon on sight.** If an official agency term is needed for accuracy, put the plain-English meaning first and the technical name in parentheses (once).

| Policy / academic jargon | Plain everyday Australian English |
| --- | --- |
| `age-standardised avoidable mortality` | `preventable deaths under 75 (adjusted for age)` |
| `pre-lodgement validation loops` | `extra council paperwork before the approval clock starts` |
| `statutory assessment clock` | `official council deadline` |
| `quarantined` (negative gearing losses) | `blocked from offsetting wage tax` |
| `cost base indexation` | `adjusting the purchase price for inflation` |
| `underutilisation` | `people unemployed or wanting more hours` |
| `enrolment-weighted mean ICSEA` | `average school family-background score (ICSEA)` |
| `SEIFA IRSAD` | `area advantage score (SEIFA)` |
| `income Gini coefficient` | `income inequality score (Gini)` |
| `recurrent funding` | `ongoing school funding` |

## 1. Voice and Tone

- **Numbers first, short plain sentences.** Put the verified figure, place, and source up front. Aim for under 18 words per sentence and vary sentence length naturally.
- **No corporate-poster slogans in headings.** Avoid motivational or PR-poster phrasing like *"Judge leadership on the facts"* or *"Empowering informed citizens"*. State plainly what the reader can check or do (e.g. *"Check how Australia is actually being run"*).
- **Measure against our own defined abundance framework — never pass absolute moral or legal judgements.** `"Abundance"`, `"pro-abundance"`, and `"anti-abundance"` are our own openly defined criteria (measuring whether policies expand access to essentials and lower household costs, or restrict them). Always frame ratings strictly against our published abundance definition (`pro-abundance`, `anti-abundance`, `mixed trade-off`, `pro-abundance outcome`, `anti-abundance outcome`). Never use absolute judgemental or defamatory shorthand (`"good"`, `"bad"`, `"hurts people"`, `"corrupt"`, `"dishonest"`, `"gouging"`, `"ripping off"`), and never tell readers how to feel or how to vote.
- **Australian English.** Use `-ise` / `-yse` (`normalised`, `standardised`, `subsidised`, `analysed`, `prioritised`, `organisations`), `labour`, `centre`, `programme` (or `program` for software/statutory titles), `public transport`, and `fuel` or `petrol`.
- **No political labels or ideology debates.** Never discuss or defend against political varieties (`socialism`, `communism`, `capitalism`, `ideology`, `left-wing`, `right-wing`, `party platform`). Judge measurable public outcomes equally across all governments.
- **No internal engineering jargon, process diaries, or changelogs.** Never mention `keyless`, `WAF`, `paywall`, `API`, scraping mechanics, internal keyword bugs, audit steps, or how earlier copy was corrected (e.g. *"We read every bill instead of trusting keyword filters..."*, *"Reading all voted bills confirmed..."*). State the current verified public record directly, backed by official agency citations.
- **Evergreen rolling time windows.** Never hardcode a single calendar year (like *"Every 2026 bill"*, *"2026 Votes"*) into recurring headings, tabs, or UI labels that will go stale when the next parliamentary year starts. Use rolling windows (*"last 12 months"*, *"last 40 sitting days"*, *"recent House votes"*) and reserve exact years for official Act titles, financial years, and release dates.

## 2. Banned AI Clichés and Filler

Avoid phrases and sentence templates that read like generated copy. All hard-banned terms below are blocked automatically by `scripts/check_writing_style.py`.

| Avoid | Write instead |
| --- | --- |
| `scoreboard` / `honest baseline` | check the public record, compare official figures |
| `ledger` (repeated across headings) | budget, accounts, total spending, tax revenue |
| `blind spot` / `affordability cliff` / `postcode lottery` / `double whammy` | name the exact gap or threshold (e.g. "146 of 150 electorates", "$550+ a week") |
| `rather than X, Y` (as a repeated crutch) | state the fact directly in one plain clause |
| `Meanwhile,` / `Crucially,` / `Notably,` / `Ultimately,` | delete the filler opener and start with the subject |
| `reveals` / `highlights` / `underscores` / `stands out` | shows, records, puts, sits at |
| `widens the divide` / `deepens the divide` / `stark` / `hit harder` | give the actual ratio or dollar gap (e.g. "5.4 times higher", "$20.0 c/L more") |
| `Plain-English` / `Zoomed view:` / `Zoomed:` / `Local spotlight:` | name the place or topic directly (e.g. `Longman, QLD` or `How fuel excise works`) |
| Em-dashes (`—` or `&mdash;`) | use a full stop, comma, colon, or parentheses |
| US `-ize` spellings (`standardize`, `normalize`, `analyze`, etc.) | Australian `-ise` / `-yse` (`standardise`, `normalise`, `analyse`) |

## 3. Structural Rules

1. **No meta-narration.** Cut filler openers like *"This page brings together..."*, *"Below we explore..."*, or *"In this section, we look at..."*. Start directly with the substance.
2. **Explain each mechanism once.** Define terms like negative gearing, Fuel Tax Credits, ICSEA, or bulk-billing gaps clearly once in the mechanics box instead of repeating definitions in every card and table row.
3. **Vary titles and captions across pages.** Do not recycle identical headline templates across all ten topic pages.
4. **Keep units unbroken.** Keep compound units together (`c/L`, `kW/dw`, `/ 1k`, `/ 100k`) so headings never split mid-unit across lines.
5. **Match every number to processed data.** Every figure in HTML copy must match the current `data/processed/*.json` output and its stated reporting period.
6. **No double negatives with signed numbers.** Never pair a negative directional verb or noun with a minus sign (e.g. `fell -1.0%`, `dropped -29.8%`, `shortfall of -$12.02B`). Use unsigned magnitudes (`data-abs="true"`, e.g. `fell 1.0%`) with directional verbs, or neutral nouns (`net public road balance of -$12.02B`) with signed stats.

## 4. Pre-Commit Checklist

Before committing any change under `web/`:

1. Run `python3 scripts/check_writing_style.py` and confirm `PASS (0 violations)`.
2. Run `python3 scripts/check_sourced_numbers.py` and confirm `PASS (100% sourced, bare_text=0, broken=0)`.
3. Install the git hook once (`cp scripts/pre-commit .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit`) so both linters run automatically on every commit.
4. **Perspective & plain-English check:** read every new paragraph, explainer card, and "Why it is contested" note. Confirm it centres ordinary households and people with the least leverage (never corporate, developer, landlord, insurer, mining, or political-PR framing), uses short everyday sentences (`< 18` words where possible), and explains any policy jargon in plain English.
5. Read new headings and intro paragraphs aloud; cut any filler transition or meta-narration.
6. Confirm Australian spelling, zero em-dashes, and zero political-variety or engineering-jargon terms.
