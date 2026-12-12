# Poland Opportunity Finder

Finds and ranks commercial opportunities in Poland's critical-minerals and metals sector for a metals group with three businesses: a financing arm (private credit, prepayments, streams and royalties against long-term offtake), a trading JV (chrome ore, manganese ore, coal, vanadium, antimony, magnesium), and a processing business (ultra-fine oxide recovery from tailings and fines, plus sensor-based ore sorting). The tool produces a briefing, "Poland: Critical Minerals and Metals Opportunities", as PDF and Word, and a Streamlit dashboard to keep it current.

The one rule the code is built around: **every claim must trace to a source, and nothing is invented.** A signal without a supporting quote is rejected. A quote that doesn't appear verbatim in the source document is rejected. A company the document doesn't name is rejected.

## Contents

```
config.yaml              feeds, keywords, scoring weights, briefing settings
data/watchlist.yaml      researched companies, projects and sites, each claim with a URL
data/policy.yaml         policy and funding points for the briefing and Policy tab
data/inbox/              drop folder for PDFs / pages / text you save yourself
data/eval/               evaluation set (labels.yaml + docs/)
pof/sources/             one module per source: espi, rss (Polish + international), crma, grants, inbox
pof/http.py              polite fetcher: robots.txt, per-host rate limit, cache, block detection
pof/prefilter.py         Polish + English keyword filter
pof/extractor.py         AI extractor (Anthropic API) and rule-based fallback
pof/extract_schema.py    JSON schema + the validator that enforces quotes
pof/scoring.py           points system per business + overall
pof/calculator.py        deal calculator (pure functions)
pof/briefing/            briefing builder + PDF and Word renderers
app.py                   Streamlit dashboard
tests/                   unit and integration tests
```

## Setup

Python 3.11+.

```bash
pip install -r requirements.txt
```

```bash
cp .env.example .env
```

Then put your key in `.env` (see the next section). The key is read from `.env` or the environment, never from code.

### Getting an Anthropic API key

Create an account at console.anthropic.com, add a payment method under Billing, then create a key under API Keys and paste it into `.env` as `ANTHROPIC_API_KEY=...`. Set a monthly spend limit in the Console as a backstop; the tool also stops calling the API once a run reaches `ai.max_cost_per_run_usd` (default USD 5).

Without a key the tool still works. It falls back to the rule-based extractor, which only quotes sentences matching Polish/English patterns for companies already on the watchlist. It doesn't translate or discover new companies.

## Running a scan

```bash
python -m pof.pipeline scan --dry-run
```

This collects and pre-filters documents and prints how many would go to the API and the estimated cost. It makes no API calls.

```bash
python -m pof.pipeline scan
```

This is the real run. Useful options are `--sources inbox,espi,polish_news,international,crma,grants`, `--offline` (cached pages only) and `--method rules|ai`.

What a scan does:

1. Each source module fetches pages through `PoliteFetcher`. It checks robots.txt, waits `min_seconds_between_requests_per_host` (default 5 s) between hits to a host, and caches responses for `cache_hours`. If a site answers 401/403/429/451 or serves a challenge page, the host is logged as `blocked` and skipped for the rest of the run. It is never retried with a different identity. Every fetch outcome goes to the `source_log` table (dashboard: Briefing and runs tab).
2. Text is extracted (PyMuPDF, falling back to pdfplumber for PDFs; BeautifulSoup for HTML) and stored in SQLite (`data/pof.sqlite`).
3. The keyword pre-filter needs at least two distinct terms from `prefilter.terms_pl` / `terms_en` (accent-insensitive, so `hałda` matches `halda`). Only documents that pass go to the AI.
4. Extraction results are cached per document and content hash, so a document is only re-sent if its text changes. Tokens and cost are logged for each document and each run (`runs` table).
5. The validator drops unsupported signals, commodities and companies and records why (`extractions.rejected`).

```bash
python -m pof.pipeline leads --top 10
```

prints the ranked table.

```bash
streamlit run app.py
```

opens the dashboard.

## Adding companies and sources

**Companies.** Add an entry to `data/watchlist.yaml`. Copy an existing one. Every `true` signal must list evidence IDs, and every evidence item needs a `claim`, a `url` and a `basis`. `tests/test_watchlist_integrity.py` fails if any of that is missing. Use `inferred: true` when the signal follows from the evidence but isn't stated (for example, a maker of magnesia-chrome bricks needs chrome ore). Inferred signals score at half weight and are labelled in the briefing.

**Feeds and pages.** Edit `sources:` in `config.yaml`. The feed URLs are marked `verified: false` because they couldn't be fetched from the build machine (see Known limitations). If one is wrong, the scan logs `http_error` or `parse_error`; correct the URL there.

**Your own documents.** Save them into `data/inbox/` as PDF, HTML or `.txt`/`.md`, then run `scan --sources inbox`. For text files, put `URL:`, `TITLE:`, `DATE:` and `LANG:` on the first lines so the briefing cites the original page.

## How scoring works

Every lead gets three scores, one per business, plus an overall score. All weights are in `config.yaml → scoring` and every rule that fires appears in the dashboard's score breakdown.

| Business | Points for |
|---|---|
| Financing arm | commodity on the financing list (only if the lead is a financing or offtake opportunity), raising capital, funding gap, grant received (co-finance likely needed), seeking offtake or a trading partner, seeking an investor, production within 24 months, type financing/offtake, stage |
| Trading JV | commodity on the JV list (only if the lead is a supply or offtake opportunity), buys the JV's commodities, seeking offtake, type supply/offtake, operating stage |
| Processing | waste heap / tailings / plant (feedstock type), seeking feedstock, commodity fit, chromite stated in the material |

Penalties: named trading or offtake partner (−15, and the lead is flagged so you can decide whether to drop it), low confidence (−15), medium confidence (−5), context or peer only (−100). Inferred signals count half. A business's score is floored at zero unless the lead is context-only.

**Overall** = the best business score + 0.25 × the other businesses' positive scores, so a lead that fits two businesses ranks above one that fits only one equally well. A score of 30 or more for a business counts as a fit.

## Deal calculator

The calculator is in the dashboard's Deal calculator tab, with the code in `pof/calculator.py`.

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

## Generating the briefing

```bash
python -m pof.pipeline brief
```

You can also use the button in the dashboard's Briefing and runs tab. Either way it writes `output/Poland_Critical_Minerals_Briefing_<date>.pdf` and `.docx`. Every page carries "Draft, verify before sending" until you set `briefing.draft_watermark: false` in `config.yaml` (or pass `--no-draft`). The footer, title, accent colour and illustrative deal are configured in the same section.

Structure: summary of the top five with suggested next steps; why Poland now (sourced policy, funding, CRMA and industry points); opportunities by group fit; profiles of the top seven; risks and unknowns; next steps; numbered sources. Sources marked † were matched to a claim by the researcher rather than pinned by the search tool.

## Evaluation

`data/eval/labels.yaml` lists the 15 target documents (Polish and English, including the Bankier article on the Polvolt EU grant). Save each one into `data/eval/docs/`, fill in the expected signals after reading it, then run:

```bash
python -m pof.pipeline eval --method rules
```

```bash
python -m pof.pipeline eval --method ai
```

Each reports precision and recall per signal. Documents without a file or labels are skipped and counted; if none are ready, nothing is computed.

## Tests

```bash
python -m pytest -q
```

The suite covers the calculator (including the worked example above), scoring, pre-filter, quote validator, rule extractor, an end-to-end inbox-to-lead run on a synthetic fixture in a temp folder, the AI request shape and cost accounting with a mocked client, and the integrity of the curated data.

## Estimated cost per run

With claude-sonnet-5-5 at USD 2 / 10 per million input/output tokens, a typical news article or ESPI report costs about 3–5k input tokens (document plus instructions and schema) and 1–2k output tokens, so roughly **USD 0.02–0.03 per document**.

- A first full scan that sends about 50 pre-filtered documents costs roughly **USD 1–1.50**.
- Later runs only send new or changed documents, typically **USD 0.10–0.50**.

These are estimates, not measurements, because no API run has been made yet. `scan --dry-run` prints an estimate for your actual document set, and each real run logs its true cost.

## Privacy

Only text from the public documents themselves is sent to the API. No names, emails or notes of yours are included. The prompt contains instructions and the document, nothing else. The group and its companies are not named anywhere in the code, data or outputs. To check, set `BANNED_NAMES="name1,name2"` and run the tests.

## Known limitations

- **This build's research was done through web-search summaries.** The machine the tool was built on could not reach the Polish news, GPW/ESPI, EC, EIB/EBRD or NFOŚiGW sites (its network proxy refused them), and no API key was available. So the 27 watchlist entries and the policy points rest on search-result summaries captured on 12 December 2026, each with its URL, not on full articles read and quoted by the extractor. Twelve evidence items carry `url_uncertain: true`, where the summary didn't tie the claim to a single result. Verify before sending.
- **The extractor and evaluation have not been run on real documents.** The AI path is tested with a mocked client only. Precision and recall need the 15 documents captured and labelled (above).
- **Feed and listing-page URLs are unverified.** ESPI/EBI listing layouts change, so the ESPI module follows links by a configurable pattern rather than fixed selectors. Expect to adjust `config.yaml` after the first real run.
- **Purchasing signals for most buyers are inferred** from what the plant makes. Only Huta Małapanew has a source showing it buys chromite sand.
- **Map points are town-level and some are approximate** (marked on the lead page). The basemap needs internet access to the tile server.
- **The rule-based extractor is conservative.** It finds known companies only, gives no translations, and never sets "production within 24 months", which needs date reasoning.
