# CMM Deal Finder

Finds and ranks commercial opportunities in critical minerals and metals, worldwide, for a metals group with three businesses: a financing arm (private credit, prepayments, streams and royalties against long-term offtake), a trading JV (chrome ore, manganese ore, coal, vanadium, antimony, magnesium) and a processing business (ultra-fine oxide recovery from tailings and fines, plus sensor-based ore sorting). It produces country briefings ("[Country]: Critical Minerals and Metals Opportunities"), a one-page global Top 10, and a Streamlit dashboard. It grew out of the Poland Opportunity Finder; Poland is now one country pack among many possible ones.

The rule the code is built around: **every claim must trace to a source, and nothing is invented.** The AI only points at sentences and exact words. Code copies the quote and reads the numbers. A fact that isn't in the cited sentences is rejected, and an unclear one waits for a person. How the parts fit together is in `docs/ARCHITECTURE.md`.

## Contents

```
config.yaml                         core settings: global sources, English keywords and rules, scoring, briefing
config/ai.yaml, config/entities.yaml AI models, prices and cost caps; name matching
config/countries/poland/            the Poland pack: pack.yaml (sources, keywords, word lists, regions, briefing text),
                                    entities/evidence/opportunities.yaml (checked facts, git-tracked, still empty),
                                    watchlist.yaml (27 curated leads), policy.yaml (sourced policy points)
config/countries/_template/         copy this to add a country
config/global/watchlist_global.csv  43 small and mid-cap companies outside Poland, one row each
config/global/watchlist_global_evidence.csv   one row per sourced claim behind those rows
config/global/region_centroids.csv  approximate state/country centres for leads without a site location
config/global/ne_110m_admin_0_countries.geojson   country outlines for the map (Natural Earth, public domain)
data/inbox/                         drop folder for PDFs / pages / text you save yourself
data/eval/                          evaluation set (see data/eval/README.md)
cmm/sources/                        one module per source (see Sources below)
cmm/http.py                         polite fetcher: robots.txt (incl. AI-agent rules), crawl-delay, rate limit, cache, block detection
cmm/prefilter.py                    keyword filter, English plus each pack's language
cmm/extractor.py, cmm/ai.py         AI extractor (Anthropic API) with cost cap, and the English rule-based fallback
cmm/claim_fields.py                 every kind of fact the tool knows; add a new one here
cmm/extract_schema.py               JSON schema + the checker that ties each fact to its sentences
cmm/entities.py                     company identity: register numbers, exact names, review queue
cmm/db.py, cmm/store.py             tables, and the functions that read and write them
cmm/curated.py                      loads the checked country files
cmm/commands/                       one file per group of commands
cmm/scoring.py                      points system per business + overall
cmm/calculator.py                   deal calculator (pure functions)
cmm/briefing/                       country briefing, global Top 10, PDF and Word renderers
app.py                              Streamlit dashboard
tests/                              unit and integration tests
```

## Setup

Python 3.11+.

```bash
pip install -r requirements.txt
```

### The Anthropic API key

The key is read from the `ANTHROPIC_API_KEY` environment variable or a `.env` file in the project folder (`ANTHROPIC_API_KEY=sk-ant-...`), never from code. Create one at console.anthropic.com under API Keys, and set a monthly spend limit there as a backstop.

Without a key everything else still runs. Scans fetch, cache and pre-filter documents, simple English rules run on companies in the watchlist (rules, not AI; documents in other languages are only marked "keyword hit, not read"), and the tool prints how to add the key. Once you've added it:

```bash
python -m cmm.pipeline extract
```

sends the documents already cached to the model, without fetching anything again. Each run has a cap, `ai.caps_usd.scan` in `config/ai.yaml` (default USD 5). Before each call the tool reserves the most it could cost and stops if that might cross the cap, so a run can stop a little below it. Every reply is saved as it arrives, and the next run pays only for what is missing. A reply that was cut off or declined never counts as "no leads found".

## Running

```bash
python -m cmm.pipeline scan --global --dry-run
```

collects and pre-filters, then prints how many documents would go to the API and the estimated cost. No API calls.

```bash
python -m cmm.pipeline scan --global
```

runs every enabled global source and every enabled country pack. `--pack poland` runs one pack only, `--sources sec_edgar,newswires` named sources only. `--offline` uses cached pages only.

```bash
python -m cmm.pipeline sources
```

lists every source, whether it is on, and its scope.

```bash
python -m cmm.pipeline leads --top 10
```

prints the ranked table.

```bash
python -m cmm.pipeline curated --check
```

checks the git-tracked country files. Without `--check` it loads them; every scan does this too.

```bash
streamlit run app.py
```

opens the dashboard. The sidebar's Country box scopes every tab; choosing a country drills the map down to it.

What a scan does:

1. Each source fetches through `PoliteFetcher`. It reads robots.txt and obeys it, including rules aimed at AI agents (ClaudeBot, anthropic-ai and others): documents may be sent to an AI model, so a site that bars those agents is skipped and logged as `robots_disallowed_ai`. It honours Crawl-delay, waits at least 5 s between hits to a host (1 s for SEC, as the SEC allows), and caches every response for 24 hours. If robots.txt can't be read because of a server error or timeout, the site is not fetched. When a redirect leads to another site, that site's robots.txt is checked too. A 401/403/429/451 answer or a block page (even one sent as "200 OK") is not stored and blocks the host for the rest of the run. Nothing is retried under another identity. Every outcome goes to the `source_log` table (dashboard: Run log).
2. Text is extracted and stored in SQLite (`data/cmm.sqlite`), tagged with country, exchange and ticker where known.
3. The keyword pre-filter needs at least two distinct terms (English plus each pack's language). Newswire and international-news headlines must also name a target commodity before an article is fetched.
4. Extraction results are cached per document text, prompt and schema. Every AI call is logged with its tokens and cost.
5. The checker rejects facts that aren't in the cited sentences, sends negative or unclear ones to review, and records why.
6. Company names match only on a register number, the exact name or a listed short name. Similar names go to a review list and are never merged automatically.

## Sources

Each global source is one module and can be switched off in `config.yaml → global_sources`. What happened on the 12 December 2026 test run (from this build's restricted network; see Known limitations):

| Source | Module | Result |
|---|---|---|
| SEC EDGAR | `sec_edgar` | Worked. Official submissions API for every watchlist company with a `sec_cik` (17), 8-K/6-K exhibits, 10-Q and S-1. 37 documents. Set `http.contact_email` to add a contact to the User-Agent, as the SEC asks. |
| ASX announcements | `asx` | Off. ASX's terms say announcement PDFs may not be used commercially without written authority. Set `commercial_use_authorised: true` only if you have it. |
| LSE / AIM (RNS) | `lse` | Nothing to collect: the news page loads announcements client-side. RNS needs a licensed feed. Logged as `no_items`. |
| TSX / TSX-V / CSE | `canada` | Reads each Canadian company's `news_url` if you add one; newswire items tagged `(TSX-V: ABC)` are also recorded. No `news_url` set yet. |
| JSE SENS | `jse` | Skipped: jse.co.za robots.txt bars ClaudeBot and anthropic-ai. |
| Newswires | `newswires` | PR Newswire mining-and-metals RSS worked. Its two matching items were pharma releases and were deleted; the commodity headline gate now stops that. GlobeNewswire and Newsfile (robots.txt disallows) and Business Wire (refused by this build's network) were skipped. |
| International news | `intl_news` | Mining.com (robots.txt disallows), MiningNews.net and Recycling Today (robots.txt bars AI agents) skipped; Mining Weekly's feed URL returned 404. |
| Development finance | `dev_finance` | US EXIM (4 documents) and UK Export Finance (1) worked. EBRD and EIB pages loaded but had no matching items. US DFC skipped (robots.txt bars ClaudeBot); EDC served a challenge page. |
| Inbox | `inbox` | Your own saved documents. |
| Poland pack | `rss`, `listing`, `single_page`, `topic_pages` | Unchanged sources (PAP, Bankier, ESPI/EBI, EC CRMA page, NFOŚiGW and ministries, EBRD/EIB topics). Not reachable from this build's network. |

## Countries

A country pack is a folder under `config/countries/`. To add one, copy `_template/` to `config/countries/<country>/`, fill in `pack.yaml` (code, name, language, keywords, selection patterns, word lists, sources, briefing text), and optionally add `watchlist.yaml` and `policy.yaml` in the Poland pack's format. Nothing in the code changes. The pack's sources join `scan --global`, its leads appear in the dashboard, and `python -m cmm.pipeline brief --country <country>` builds its briefing. `config.yaml → packs` can restrict which packs load; empty means all.

Companies outside any pack live in the global watchlist (two CSV files, so they're easy to edit in a spreadsheet):

- `watchlist_global.csv`: id, name, aliases (`|`-separated), country (ISO code), region, location, exchange, ticker, listing_confirmed, listing_note, project, what_it_does, commodities, feedstock, stage, capacity, opportunity_types, context_only, named_partner, confidence, signals, signal_amounts, risks, next_step, sec_cik, news_url, lat, lon, coords_note, mineralogy_note.
- `signals` cites evidence ids: `offtake_signed:nioc4; funding_gap~:nioc1`. A `~` marks a signal inferred from the evidence rather than stated; it scores at half weight and is labelled.
- `watchlist_global_evidence.csv`: id, lead_id, claim, url, source, captured, basis, url_uncertain.

Every record, Polish ones included, carries country, exchange and ticker. Where a listing couldn't be confirmed, `listing_confirmed` is 0 and `listing_note` says why. Leads without a site location sit at the centre of their state or country on the map, labelled approximate.

## How scoring works

Every lead gets three scores, one per business, plus an overall score. Weights are in `config.yaml → scoring`, and every rule that fires appears in the dashboard's score breakdown.

| Business | Points for |
|---|---|
| Financing arm | commodity on the financing list (only if the lead is a financing or offtake opportunity), raising capital, funding gap, grant received (co-finance likely needed), seeking offtake or a trading partner, seeking an investor, production within 24 months, feasibility study (PFS/DFS) completed (+15), type financing/offtake, stage (exploration 0, PFS 10, DFS 15, planned 10, construction 15, operating 5) |
| Trading JV | commodity on the JV list (only if the lead is a supply or offtake opportunity), buys the JV's commodities, seeking offtake, type supply/offtake, operating stage |
| Processing | waste heap / tailings / plant (feedstock type), seeking feedstock, commodity fit, chromite stated in the material |

Penalties: named trading or offtake partner, or an offtake already signed with an unnamed buyer (−15, and the lead is flagged so you can decide whether to drop it); existing debt or prepayment that would rank ahead (−5); low confidence (−15); medium confidence (−5); context or peer only (−100). Inferred signals count half. A business's score is floored at zero unless the lead is context-only.

**Overall** = the best business score + 0.25 × the other businesses' positive scores. A score of 30 or more for a business counts as a fit.

Signals: raising_capital, funding_gap, grant_received, seeking_offtake, seeking_feedstock, seeking_investor, buys_target_commodity, production_within_24m, feasibility_study_completed, offtake_signed (with the buyer as counterparty), existing_debt_or_prepayment (with the lender as counterparty). Stages: idea, exploration, PFS, DFS, planned, construction, operating.

## Deal calculator

The calculator is in the dashboard's Deal calculator tab, with the code in `cmm/calculator.py`.

The financier advances money at year 0 and keeps an arrangement fee. Interest accrues on the outstanding balance, and principal falls due in equal slices over the repayment period. Each year the producer can pay at most:

- **delivered tonnes**: the market value of the tonnes the financier receives (production × (1 − shortfall) × offtake share × price);
- **cash**: a share of the producer's whole revenue.

Unpaid amounts roll forward, and unpaid interest is added to the balance. The financier earns its trading margin on every tonne it buys over the offtake term. Whatever is still owed at the end of the term is lost.

### Worked example (reproduced exactly by `tests/test_calculator.py`)

Inputs, all illustrative: USD 20m advance, 10% interest, 2% fee, repayment in delivered tonnes over 4 years, production 60,000 t/yr with no shortfall, financier buys 50%, 5-year offtake, flat price USD 250/t, trading margin USD 8/t, discount rate 12%.

Each year the financier receives 30,000 t worth USD 7.5m, which is enough to cover debt service in full.

| Year | Interest | Principal | Financing cash | Trading cash (30,000 t × 8) | Total | Balance after |
|---|---|---|---|---|---|---|
| 0 | | | −20.0m + 0.4m fee = −19.6m | | −19,600,000 | 20,000,000 |
| 1 | 2,000,000 | 5,000,000 | 7,000,000 | 240,000 | 7,240,000 | 15,000,000 |
| 2 | 1,500,000 | 5,000,000 | 6,500,000 | 240,000 | 6,740,000 | 10,000,000 |
| 3 | 1,000,000 | 5,000,000 | 6,000,000 | 240,000 | 6,240,000 | 5,000,000 |
| 4 | 500,000 | 5,000,000 | 5,500,000 | 240,000 | 5,740,000 | 0 |
| 5 | | | 0 | 240,000 | 240,000 | 0 |

Results:

- Combined IRR **13.15%**.
- MOIC **1.337×** (26.2m received ÷ 19.6m net out).
- Payback **2.90 years**: −5.62m outstanding after year 2, recovered by 6.24m in year 3.
- Peak capital at risk **USD 19.6m**.
- NPV at 12% **USD 462,937**.
- Financing income **USD 5.4m** (5.0m interest + 0.4m fee) and trading income **USD 1.2m**.
- The financier loses money above a **49.4%** production shortfall.

One non-obvious result: up to about a 30% shortfall, total nominal profit *rises* slightly, because the producer pays late, unpaid interest compounds, and year 5 collects the arrears. The IRR still falls, from 13.2% to 11.9%. Look at IRR and the break-even shortfall, not nominal profit.

## Briefings

```bash
python -m cmm.pipeline brief --country poland
```

```bash
python -m cmm.pipeline brief --country AU
```

```bash
python -m cmm.pipeline top10
```

The first writes `output/Poland_Critical_Minerals_Briefing_<date>.pdf` and `.docx`. Its text is identical to the original Poland Opportunity Finder briefing, now generated from the pack. Any other country works the same way, with the same structure: summary, why [country] now (from the pack's policy points, if any), opportunities by group fit, lead profiles, risks, next steps and numbered sources. A country without a pack gets the generic wording.

`top10` writes `output/Global_Top10_Leads_<date>.pdf` and `.docx`: one landscape page with the ten highest-scoring leads worldwide (peers excluded), with country, commodity, stage, why each fits, evidence and source links.

Every page carries the footer and "Draft, verify before sending" until you set `briefing.draft_watermark: false` (or pass `--no-draft`). The dashboard's Briefings tab has buttons for all three.

## Evaluation

Each file in `data/eval/labels/` describes one hand-labelled document; the format is in `data/eval/README.md`. So far there are five English documents (four SEC filings and one EXIM release) and no Polish ones. Results are written to `docs/EVAL.md`. First steps with a key: `docs/FIRST_AI_RUN.md`.

```bash
python -m cmm.pipeline eval --method rules
```

```bash
python -m cmm.pipeline eval --method ai
```

Rule-based result on the five documents: 1 true positive, 0 false positives, 6 false negatives (precision 1.00, recall 0.14). On so few documents this says little. The rules are deliberately strict: a signal sentence must name the company, boilerplate is ignored, and a company's own filing is attributed only to that company. The AI method hasn't been run (no key in this build).

## Tests

```bash
python -m pytest -q
```

The tests cover the calculator, scoring, claim checking, name matching, storage and database upgrades, the fetcher, the curated files, the commands and the dashboard. **AI replies in the tests are written by hand (mocked)**: they check how the tool handles a reply, not how good the model is. No test goes online.

## Estimated cost per run

With claude-sonnet-5-5 at USD 2 / 10 per million input/output tokens, a typical article or filing exhibit costs about 3–5k input tokens and 1–2k output tokens, roughly **USD 0.02–0.03 per document**. Long filings are split between sentences and cost more. `scan --dry-run` put the 29 documents from the test run at about **USD 2.40**. It prints an estimate for your document set; the cap stops any run at USD 5.

## Privacy

Only text from the public documents is sent to the API, with the instructions and schema. Nothing of yours is included, and `http.contact_email` is empty by default. If you fill it in, it is sent to sec.gov only, which asks for one. The group's business lines are named in the opportunity tables. Set `BANNED_NAMES="name1,name2"` and run the tests to check outputs for names you want kept out.

## Known limitations

- **Most curated facts come from web-search summaries** captured on 12 December 2026, each with its URL, not from full articles read by the extractor. Evidence marked † (`url_uncertain`) was matched to a URL by the researcher. Five global facts were taken from SEC filings read in full. Verify before sending.
- **This build's network allowed only some hosts.** Polish news, ESPI/EBI, gov.pl and the EC were refused, so the Poland pack's sources didn't run; the global sources ran against the hosts listed above.
- **No API key, so the AI extractor hasn't run on real documents.** Request shapes were checked against the installed SDK, not the live API. Try five documents first.
- **Several global sources are blocked by their own rules** (JSE, DFC, GlobeNewswire, Mining.com, MiningNews.net, Recycling Today) and LSE needs a licensed feed. They are logged and skipped. ASX needs written authority for commercial use.
- **Map positions for global leads are approximate** (state or country centre) unless a site is given. The basemap needs internet access to the tile server; country outlines work offline.
- **The rule-based extractor is conservative**: English only, known companies only, no translations, never sets "production within 24 months".
