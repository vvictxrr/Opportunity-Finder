# Audit of the existing tool (Phase 0)

Date: 28 December 2026. Code audited: commit `6acd57c`.

**How this was done.** I read all code, config, tests, the README and the eval set. I opened `data/cmm.sqlite` read-only. The CLI writes to the database, so I ran every command on a scratch copy. The original database checksum was the same before and after. Bugs marked **[reproduced]** were triggered by a small test script on that copy.

**Not tested.** Windows itself, a live scan, and a real AI call. There is no API key here. I checked the briefing PDFs by text and looked at one page of each. I did not open the Word files.

## 1. Verdict

The structure is sound and worth keeping. The calculator, fetcher, quote check, country packs, renderers and dashboard all run. The content is not yet fit to defend in front of a director:

1. All 160 evidence items are labelled as search-result summaries. None is a full document.
2. No Polish document has ever been collected. No document of any kind has been read by the AI extractor.
3. The quote check covers less than the README says. Invented amounts, capacities, stages and translations pass it.
4. The Polish keyword rules turn any mention of a metal, or of a grant, into a positive signal.
5. Company matching is by loose text overlap. "Grupa" matches Elemental and "Huta" matches Huta Małapanew.

Fix items 3, 4 and 5 before running any Polish scan. Otherwise the first scan will add false evidence to real companies.

## 2. What I ran

| Command | Result |
|---|---|
| `python3 -m pytest -q` | 51 passed. Line coverage of `cmm/`: 42% |
| `sources`, `leads`, `leads --country PL` | Worked |
| `eval --method rules` | 5 of 20 documents scored: 1 true positive, 0 false positives, 6 misses (precision 1.00, recall 0.14) |
| `extract --dry-run` | 29 documents, estimate USD 1.42 |
| `extract --method rules` | 29 cache hits |
| `scan --pack poland --offline --dry-run` | Ran, 0 new documents |
| `scan --global --offline --method rules` | Ran, 0 new documents |
| `brief --country poland`, `top10` | PDF (10 pages; 1 page) and Word files written |
| `brief --country ZZ` | Clean error, exit 1 |
| Dashboard through Streamlit's test runner | 7 tabs, no exceptions, global and Poland views |

## 3. Known problems, checked

| Claim | Finding |
|---|---|
| Most sources returned nothing | **Confirmed.** See section 3.1. |
| Most evidence is search summaries | **Worse than stated.** 160 of 160 items have `basis: search_summary` (Poland 64, global 96). 47 of 160 have an uncertain URL (Poland 12). All 24 policy points are search summaries too, 5 with an uncertain URL. |
| AI extraction has never run on real data | **Confirmed.** 29 extractions stored, all `rules-v4`. 0 API calls, USD 0 in all 7 runs. |
| Many signals are inferred | **Partly right.** Overall 20 of 100 are inferred. In Poland it is 10 of 19. All 10 Polish inferred signals are "buys target commodity", out of 11 such signals. |
| Recyclers and buyers are under-ranked | **Right globally, mixed in Poland.** See section 3.3. |

README line 227 says five global facts came from SEC filings read in full. The data does not record this: every item is still labelled `search_summary`.

### 3.1 Documents and sources

The database holds 42 documents: SEC EDGAR 37, US EXIM 4, UK Export Finance 1. Of these, 29 pass the keyword filter. None is tagged Poland and none is in Polish.

Results of the last run (run 7, 12 December 2026):

| Source | Result | Cause |
|---|---|---|
| SEC EDGAR | 37 documents | Works. 10 companies have a `sec_cik`. The README says 17 (`README.md:98`). |
| EXIM, UK Export Finance | 5 documents | Works |
| EBRD, EIB | Page loaded, no items | No links matched the topic words |
| US DFC, Export Development Canada | 0 | robots.txt bars AI agents; challenge page |
| ASX | 0 | Off: written authority needed |
| LSE | 0 | News loads in the browser only |
| Canada | 0 | No company has a `news_url` |
| JSE | 0 | robots.txt bars AI agents |
| Newswires (4) | 0 | One feed loaded with no matches, two disallowed by robots.txt, one refused by the network |
| International news (4) | 0 | One 404, three barred by robots.txt |
| Polish news (7 feeds), ESPI/EBI, EC page, 3 gov.pl pages | 0 | Refused by the build network, so never tested |

**The network has changed.** On 28 December I requested only `robots.txt` from seven hosts. These now answer: `biznes.pap.pl`, `espiebi.pap.pl`, `www.gov.pl`, `api-krs.ms.gov.pl`, the European Commission site and `api.anthropic.com`. `www.bankier.pl` returned 403. This shows the hosts can be reached. It does not show that crawling is allowed or that the page parsers work.

### 3.2 What the scan added

The 29 extractions produced 3 signals:

- NioCorp: offtake signed with Traxys. Correct.
- Westwater: convertible notes, June 2025. A dated fact.
- Almonty: "raising capital", from a **January 2025** placement. This is about 23 months old but scores the full 20 points. The README says each signal was checked by hand.

Nothing in the scoring looks at the date of a signal.

### 3.3 Leads by type and rank

There are 70 leads: 27 in Poland and 43 elsewhere. 56 are real leads and 14 are context only (Poland: 23 and 4). A lead can have more than one type. Ranks exclude context entries.

| Type | All: leads | Median rank | In top 10 | Poland: leads | Median rank | In top 10 |
|---|---|---|---|---|---|---|
| Financing | 32 | 22 | 8 | 5 | 8 | 4 |
| Offtake | 21 | 15 | 8 | 9 | 10 | 5 |
| Supply (buyers) | 17 | 33 | 2 | 11 | 9 | 6 |
| Feedstock | 8 | 47 | 1 | 6 | 18.5 | 2 |

- **The bias is built in.** The highest possible score is 190 for financing, 115 for trading and 90 for processing. A pure buyer can reach only 90 (`config.yaml:201-237`). Eight of the 11 signals score for financing.
- **Buyers have one signal** that counts for them, and for 10 of 11 Polish cases it is inferred, so it scores half.
- **Battery recyclers rank low in Poland:** SungEel 11th, AE Elemental 15th, Wastes Service Group 16th, Eneris 21st. Elemental's Polvolt project is 1st because of its grants.
- 9 of the 23 Polish leads have no signal at all, and 7 are low confidence.

**The top Polish leads are thin.** Elemental (1st) starts production in 2031 by its own account, and one report says its state grant was withheld. Huta Małapanew (2nd) rests on a 2024 academic paper about testing chromite sand. That is not a stated purchase or need, yet it is marked "stated". ArcelorMittal's purchasing signal cites an article about steel output that says nothing about ore or alloy buying.

## 4. Defects

### High: fix before any new scan

| # | Defect | Where |
|---|---|---|
| H1 | **The validator lets unsupported facts through.** Only the quote, company, commodity, counterparty, ticker and exchange are checked. An invented "EUR 900m", "500,000 t/yr", country, stage, summary and English translation were all accepted. **[reproduced]** | `cmm/extract_schema.py:231-237`, `:264-269` |
| H2 | **Polish rules accept mentions and negatives.** "Huta Łaziska does not use vanadium or magnesium" set *buys target commodity*. "Orzeł Biały sells antimony" did the same. "Did not receive a grant" set *grant received*. **[reproduced]** | `config/countries/poland/pack.yaml:64,67,68` |
| H3 | **Company matching is loose.** Any overlap of more than 3 letters counts. "Azoty" matches the Puławy rare earth project, "Polska" matches KGHM, "Metal" matches Hastings. **[reproduced]** | `cmm/leads.py:198-205` |
| H4 | **Cut-off or refused AI replies are saved as "no leads found".** The document is then skipped for good and the money is lost. **[reproduced]** | `cmm/extractor.py:124-130`, `:254-258` |
| H5 | **Hitting the cost cap midway through a long document discards paid work.** The next run pays for the same parts again, with no progress. **[reproduced]** | `cmm/extractor.py:96-99`, `:268-271` |
| H6 | **An API error stops the run** and leaves the run record without its cost. **[reproduced: error is not caught]** | `cmm/extractor.py:263-271`, `cmm/pipeline.py:99-100` |
| H7 | **Prompt safety is weak.** The prompt never says that document text is data, not instructions. The scraped title sits outside the `<document>` tags. The quote check limits the damage, but see H1. | `cmm/extractor.py:26-45`, `:100-101` |

### Medium

| # | Defect | Where |
|---|---|---|
| M1 | A curated "inferred" signal stays at half weight even when a document later states it. This holds buyers down. **[reproduced]** | `cmm/leads.py:255-257` |
| M2 | "tin" matches "pla**tin**um", so platinum group metals earn 15 points as if they were tin. This inflates TDM Electronics. **[reproduced]** | `cmm/scoring.py:19` |
| M3 | "Ferroalloys" is not on the trading list. Cognor, Huta Częstochowa, CMC and Celsa get no commodity points. Whether it belongs there is a question for the strategy research. | `config.yaml:198` |
| M4 | "Seeking feedstock" adds points for processing, though a firm short of feed is not a source of tailings. | `config.yaml:233` |
| M5 | The "named partner" penalty also hits joint-venture partners. AE Elemental loses 15 points for Ascend Elements. | `cmm/scoring.py:87-88` |
| M6 | Commodity terms are too broad: "złotych" supports gold, "Germany" supports germanium and "reef" supports rare earths. **[reproduced]** | `pack.yaml:49,56`, `cmm/extract_schema.py:62` |
| M7 | `contact_email` goes to **every** site. The config says it goes only to sec.gov. It is empty now. Keep it empty until fixed. **[reproduced]** | `cmm/http.py:40-43`, `config.yaml:26-28` |
| M8 | robots.txt gaps: a server error or timeout is treated as permission, and redirects to another site are not checked. | `cmm/http.py:116-117,128-129,167` |
| M9 | When a page changes, the old text is overwritten. Evidence cannot be shown as it was when captured. | `cmm/db.py:119-127` |
| M10 | The dry-run estimate counts one reply per document. The 29 documents need 40 calls: about USD 1.67, not 1.42. Text with no blank lines is never split. | `cmm/extractor.py:48-59,281-287` |
| M11 | Text from documents (amount, counterparty) is shown with HTML allowed. I did not test for an exploit. | `app.py:143-146` |
| M12 | Risks, next steps and mineralogy notes print without citations, though the module says every factual sentence has one. Some Polish conclusions are fixed text and will go stale. | `cmm/briefing/build.py:7-9,297-306`, `pack.yaml:135-157` |

### Low

- Old `pof` name: the command in `data/inbox/README.md:2` does not work. Also `config.yaml:264`.
- Database connections are never closed. Coverage runs show the warnings.
- The group-name test passes without checking anything unless `BANNED_NAMES` is set, and it reads only 4 files (`tests/test_watchlist_integrity.py:36-46`). Wogen already appears in the global watchlist data. v2 changes this rule, so the test needs rewriting.

## 5. Tests

Well covered: calculator 98%, scoring 97%, config 92%, pre-filter 90%, validator 86%, extractor 82%.

**No coverage at all:** the pipeline and CLI, all briefing code, and every source module except the inbox. The fetcher is at 45%, evaluation 42%, text extraction 37%. The dashboard has no test.

The passing tests did not catch H1 to H6. There are no tests for negated sentences, cut-off replies, API errors or company-name clashes.

**Eval set:** 20 documents listed, 5 captured and labelled, 0 of them Polish. The v2 target is 30. Five of the 11 signals have an expected positive. The other six cannot show recall.

## 6. Windows

- **Crash risk.** Printing Polish names fails when output uses the Windows cp1252 code page, for example when redirected to a file: `UnicodeEncodeError` on "ł". **[reproduced by forcing cp1252 on Linux]** Force UTF-8 output at start-up.
- **No `start.bat`.** All instructions say `python -m`, not `py -m`.
- **Versions are loose.** `requirements.txt` allows Streamlit 1.40, but `app.py` uses `width="stretch"`. In 1.40.0 that setting accepts only a number. Raise the minimum and pin versions. I ran it on 1.68.0.
- Good already: file reads name their encoding where it matters, paths use `pathlib`, and fonts are bundled.

## 7. Security and privacy

- The API key is read from the environment or `.env`, which git ignores. I found no key in the git history.
- YAML is loaded safely and SQL values are passed as parameters.
- The fetcher does not disguise itself or work around blocks. Keep this.
- Open points: H7, M7, M8 and M11.

The model ID (`claude-sonnet-5-5`), its price (USD 2 / 10) and the request format match the current API reference. A newer Sonnet, 5.6, costs the same. None of this has been tested with a live call.

## 8. What blocks v2

1. **No company identity.** There are no KRS or NIP fields. One KRS number appears, inside a note (`watchlist.yaml:497`). Entity resolution needs new tables and replaces H3.
2. **Leads live in YAML and CSV**, and are rebuilt on each load. There is no place for status, history or director feedback.
3. **No evidence levels or dates in scoring.** `basis` is stored but never used.
4. **No strategy profile.** Fit is a list of commodities and fixed points. It ignores deal size, margins, competitors and whether the group can act.
5. **One AI tier.** One model reads everything. There is no cheap first pass or second check.
6. **No trade data or tender sources**, and no tables for them.
7. **The database is not in git.** `data/cmm.sqlite` and `data/cache/` are ignored, so a fresh session starts empty. `docs/PROGRESS.md` cannot restore them. Decide how to carry captured evidence forward.

## 9. Reuse, refactor or replace

| Module | Decision | Why |
|---|---|---|
| `calculator.py` | **Reuse** | Correct against the worked example, well tested |
| `config.py`, country packs | **Reuse**, extend | Clean design. Add the strategy profile. |
| `http.py` | **Reuse**, small fixes | M7, M8 |
| `textextract.py` | **Reuse**, add tests | Works |
| `db.py` | **Refactor** | Keep the migration approach. Add entities, evidence, snapshots, trade, tenders. |
| `prefilter.py` | **Reuse**, tune terms | Works |
| `extract_schema.py` | **Refactor** | Keep the quote check. Extend it to every field (H1, M6). |
| `extractor.py`: AI part | **Refactor** | Keep the caching idea and cost guard. Fix H4 to H7, add tiers. |
| `extractor.py`: rules, English | **Reuse** as a fallback | Strict: no false positives in 5 documents |
| Polish rules in `pack.yaml` | **Replace** | H2. Do not run them on real documents. |
| `leads.py`: loading | **Refactor** | Move from files to the database |
| `leads.py`: matching | **Replace** | H3. Use KRS/NIP. |
| `scoring.py` | **Refactor** | Keep the line-by-line breakdown. Replace the weights and add dates and evidence levels. |
| `evaluate.py` | **Reuse**, extend | Save results; handle the cost cap |
| `pipeline.py` | **Refactor** | Keep the commands. Add tests and error handling. |
| `sources/base.py`, `rss`, `listing`, `single_page`, `topic_pages`, `inbox` | **Reuse** | Generic. Untested on Polish sites. |
| `sources/sec_edgar.py`, `dev_finance.py` | **Reuse** | Work, but low value for Poland |
| `asx`, `lse`, `jse`, `canada`, `newswires`, `intl_news` | **Keep, switch off** | No documents today |
| `briefing/render_pdf.py`, `render_docx.py` | **Reuse** | Layout is plain and clear |
| `briefing/build.py`, `top10.py` | **Refactor** | New v2 structure; cite every claim |
| `app.py` | **Refactor** | All tabs work. Split the single file and add v2 views. |
| Polish watchlist and policy points | **Keep as unverified leads** | Re-check each against its full source before use |
| Global watchlist (43) | **Keep, out of scope** | Hide from the Poland ranking |

## 10. Suggested order of work

1. Fix H1 to H7, each with a test that fails first.
2. Fix the Windows output crash and pin versions.
3. Add the entity and evidence tables, then load the existing watchlist as "unverified".
4. Check each Polish source's rules, then run the first live Polish scan.
5. Capture and label Polish documents before judging the AI extractor.
6. Rebuild scoring last, once the strategy research is done.
