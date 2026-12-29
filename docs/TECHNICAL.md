# Technical notes

For anyone who works on the code or on countries other than Poland. Start with the [README](../README.md).
How the parts fit together: [ARCHITECTURE.md](ARCHITECTURE.md). Polish sources: [SOURCES_STATUS.md](SOURCES_STATUS.md).

Version 1 of this tool covered the whole world. Its global watchlist (`config/global/`, 43 companies) is still here. Most of those
facts came from search summaries in December 2026 and were not checked against full documents. Only 10 of the companies have a
number for the US securities database, not 17 as an earlier note said. Do not send anything built from that list without checking it.

## Sources

Each global source is one module and can be switched off in `config.yaml → global_sources`. What happened on the 12 December 2026 test run. This build's network allowed only some hosts. The Polish sources are newer: see `SOURCES_STATUS.md`.

| Source | Module | Result |
|---|---|---|
| SEC EDGAR | `sec_edgar` | Worked. Official submissions API for every watchlist company with a `sec_cik` (10 when last counted), 8-K/6-K exhibits, 10-Q and S-1. 37 documents. Set `http.contact_email` to add a contact to the User-Agent, as the SEC asks. |
| ASX announcements | `asx` | Off. ASX's terms say announcement PDFs may not be used commercially without written authority. Set `commercial_use_authorised: true` only if you have it. |
| LSE / AIM (RNS) | `lse` | Nothing to collect: the news page loads announcements client-side. RNS needs a licensed feed. Logged as `no_items`. |
| TSX / TSX-V / CSE | `canada` | Reads each Canadian company's `news_url` if you add one; newswire items tagged `(TSX-V: ABC)` are also recorded. No `news_url` set yet. |
| JSE SENS | `jse` | Skipped: jse.co.za robots.txt bars ClaudeBot and anthropic-ai. |
| Newswires | `newswires` | PR Newswire mining-and-metals RSS worked. Its two matching items were pharma releases and were deleted; the commodity headline gate now stops that. GlobeNewswire and Newsfile (robots.txt disallows) and Business Wire (refused by this build's network) were skipped. |
| International news | `intl_news` | Mining.com (robots.txt disallows), MiningNews.net and Recycling Today (robots.txt bars AI agents) skipped; Mining Weekly's feed URL returned 404. |
| Development finance | `dev_finance` | US EXIM (4 documents) and UK Export Finance (1) worked. EBRD and EIB pages loaded but had no matching items. US DFC skipped (robots.txt bars ClaudeBot); EDC served a challenge page. |
| Inbox | `inbox` | Your own saved documents. |

## Countries

A country pack is a folder under `config/countries/`. To add one, copy `_template/` to `config/countries/<country>/`, fill in `pack.yaml` (code, name, language, keywords, selection patterns, word lists, sources, briefing text), and optionally add `watchlist.yaml` and `policy.yaml` in the Poland pack's format. Nothing in the code changes. The pack's sources join `scan --global`, and `py -m cmm.pipeline brief --country <country>` builds a short country note in `private_reports/`. `config.yaml → packs` can restrict which packs load; empty means all.

Companies outside any pack live in the global watchlist (two CSV files, so they're easy to edit in a spreadsheet):

- `watchlist_global.csv`: id, name, aliases (`|`-separated), country (ISO code), region, location, exchange, ticker, listing_confirmed, listing_note, project, what_it_does, commodities, feedstock, stage, capacity, opportunity_types, context_only, named_partner, confidence, signals, signal_amounts, risks, next_step, sec_cik, news_url, lat, lon, coords_note, mineralogy_note.
- `signals` cites evidence ids: `offtake_signed:nioc4; funding_gap~:nioc1`. A `~` marks a signal inferred from the evidence rather than stated; it scores at half weight and is labelled.
- `watchlist_global_evidence.csv`: id, lead_id, claim, url, source, captured, basis, url_uncertain.

Every record, Polish ones included, carries country, exchange and ticker. Where a listing couldn't be confirmed, `listing_confirmed` is 0 and `listing_note` says why. Leads without a site location sit at the centre of their state or country on the map, labelled approximate.

## Deal calculator

The code is in `cmm/calculator.py`.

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

