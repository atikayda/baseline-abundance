# Writing Style Guide

Every public page on `openabundance.au` uses plain Australian English modelled on ABC News, Grattan Institute, and ABS reporting. Readers come here for primary records and local numbers, not commentary or rhetoric.

## Protected Site Theme (Never Strip)

The project's core editorial framing was requested explicitly by the site owner and must never be stripped or watered down during copy edits:

- **Cut through the noise to get to the facts:** do not let manufactured or fake outrage news cycles distract from measurable long-term outcomes.
- **Hold elected leaders accountable via real KPIs:** treat official public records as plain, observable performance indicators.
- **Test long-term capability and custodianship:** judge how capable leaders are of running the country not just this week, month, year, or election cycle, but as custodians of Australia's natural resources, public finances, national debt, ecology, broad prosperity, and independence from corporate pressure.

## 1. Voice and Tone

- **Numbers first, plain sentences.** Put the verified figure, place, and source up front. Keep most sentences under 22 words and vary sentence length naturally.
- **No corporate-poster slogans in headings.** Avoid motivational or PR-poster phrasing like *"Judge leadership on the facts"* or *"Empowering informed citizens"*. State plainly what the reader can check or do (e.g. *"Check how Australia is actually being run"*).
- **Impartial facts, zero preaching.** State what the official record shows and explain how the system works. Never tell readers how to feel, what to vote for, or which side is right.
- **Australian English.** Use `-ise` / `-yse` (`normalised`, `standardised`, `subsidised`, `analysed`, `prioritised`, `organisations`), `labour`, `centre`, `programme` (or `program` for software/statutory titles), `public transport`, and `fuel` or `petrol`.
- **No political labels or ideology debates.** Never discuss or defend against political varieties (`socialism`, `communism`, `capitalism`, `ideology`, `left-wing`, `right-wing`, `party platform`). Judge measurable public outcomes equally across all governments.
- **No internal engineering jargon.** Never mention `keyless`, `WAF`, `paywall`, `API`, or scraping mechanics in reader-facing copy. State the official public agency and publication name instead.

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

## 4. Pre-Commit Checklist

Before committing any change under `web/`:

1. Run `python3 scripts/check_writing_style.py` and confirm `PASS (0 violations)`.
2. Install the git hook once (`cp scripts/pre-commit .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit`) so `python3 scripts/check_writing_style.py --staged` runs automatically on every commit.
3. Verify every number against `data/processed/*.json` with zero fabricated or stale figures.
4. Read new headings and intro paragraphs aloud; cut any filler transition or meta-narration.
5. Confirm Australian spelling, zero em-dashes, and zero political-variety or engineering-jargon terms.
