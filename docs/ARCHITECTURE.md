# Architecture: Opportunity Finder v2

For the people and agents who build on this code. It says what exists, who owns which file, and what each part hands to the
next. Why we build it is in `docs/PLAN.md`. The faults it fixes are in `docs/AUDIT.md`.

**Built** means it is in the code and tested. **To build** names the builder (B1 to B7). Signatures marked "to build" are the
agreed interface: change them only by telling the others.

## 1. Rules every part follows

1. **No source, no fact.** Everything shown to a reader comes from a row in `claims`, with its source and dates.
2. **Code copies, the AI points.** The AI returns sentence numbers and exact words. Code copies the quote and reads the numbers.
3. **Unclear goes to a person.** Unclear facts get status `review`. Unclear names go to `match_queue`. Neither is used until decided.
4. **Scraped text is data.** It reaches the AI only inside a tool result. It reaches the screen only through `cmm/safe.py`.
5. **Everything works without an API key.** Without one, English documents get simple rules, labelled "matched by rules, not AI".
   Documents in other languages are marked "keyword hit, not read", and nothing is taken from them.
6. **Paid work is saved at once.** The next run never pays for the same reply twice.
7. **Only the fetcher goes online**, and only `cmm/ai.py` calls the AI.

## 2. How data flows

```
sources (B1) -> documents + snapshots -> prefilter -> extractor (B3) -> claims + entities
curated YAML files (B2) -------------------------------------------> claims + entities + opportunities
trade and tenders (B5, B1) ----------------------------------------> trade_flows, tenders
claims + opportunities + trade + tenders -> scoring (B4) -> OpportunityScore -> dashboard (B6), reports (B7)
```

## 3. Files and owners

Edit only the files you own. If you need a change elsewhere, ask the owner. "Shared" files belong to the lead agent.

| Owner | Files | State |
|---|---|---|
| Shared | `cmm/db.py`, `store.py`, `config.py`, `pipeline.py`, `commands/__init__.py`, `ai.py`, `safe.py`, `console.py`, `quantities.py`, `textextract.py`, `score_model.py`, `config.yaml`, `requirements.txt` | Built |
| B1 sources | `cmm/sources/*`, `cmm/http.py`, `cmm/prefilter.py`, `commands/scan.py`, the `sources:` part of each `pack.yaml` | Old sources work; new ones to build |
| B2 entities and curated data | `cmm/entities.py`, `cmm/curated.py`, `config/entities.yaml`, `config/countries/<pack>/{entities,evidence,opportunities}.yaml`, name lists in `pack.yaml`, `commands/curated.py` | Built; the files are empty |
| B3 extraction | `cmm/extractor.py`, `extract_schema.py`, `claim_fields.py`, `evaluate.py`, `config/ai.yaml`, word lists in `pack.yaml`, `commands/extract.py`, `data/eval/` | Extraction built; triage, support check and final check to build |
| B4 scoring | `cmm/scoring.py`, `cmm/fit.py`, `cmm/leads.py`, `config/scoring.yaml`, `commands/leads.py` | Old scoring works; rubric to build |
| B5 market | `cmm/market/*`, `cmm/calculator.py`, `config/market.yaml`, `commands/market.py` | Calculator works; the rest to build |
| B6 dashboard | `app.py`, `cmm/ui/*`, `start.bat`, `config/ui.yaml` | Old dashboard works; the rest to build |
| B7 reports | `cmm/briefing/*`, `config/briefing.yaml`, `commands/briefings.py` | Old briefings work; v2 to build |

Tests: `tests/test_<your module>*.py`. `tests/mock_ai.py` is shared.

### Adding things without editing shared files

| To add | Do this |
|---|---|
| A command | A file `cmm/commands/<module>.py` with `register(subparsers)`; call `parser.set_defaults(func=run)`. It is found by itself. A module that fails to load is reported and skipped |
| Settings | A file `config/<module>.yaml`. It is merged over `config.yaml`. Two such files may not set the same key: loading stops with an error |
| A private table | A file `cmm/schema/<module>.sql` with `CREATE TABLE IF NOT EXISTS`. It runs each time the database is opened |
| A claim field | One line in `cmm/claim_fields.py` (section 5) |
| A country | A folder `config/countries/<pack>/`, copied from `_template` |

In YAML, put quotes around `no`, `yes`, `on` and `off`, or they turn into true and false. Put KRS, NIP and REGON in quotes too.

## 4. Tables

Shared tables are in `cmm/db.py`. Use the helpers in `cmm/store.py` rather than SQL. `connect()` upgrades an old database in
place and keeps its data. The database file is not in git.

| Table | One row is | Key columns |
|---|---|---|
| `documents` | the current text of one URL | `url`, `source_type`, `lang`, `published`, `text`, `sha256`, `prefilter_pass`, `read_status` |
| `document_snapshots` | one version of a document's text. Never changed or deleted | `document_id`, `sha256`, `text`, `fetched_at`, `last_seen_at` |
| `extractions` | the checked result of reading one document | `method`, `model`, `prompt_version`, `schema_version`, `payload` |
| `document_triage` | the cheap first pass over one document | `document_id`, `doc_sha`, `relevant`, `reason_code`, `injection_suspected`, `stopped` |
| `ai_calls` | one paid or attempted AI call | `tier`, `part_sha`, `status`, `raw_json`, tokens, `cost_usd` |
| `entities` | one company, project or public body | `id` (the watchlist id if there is one), `krs`, `nip`, `regon9`, `identity_status` |
| `entity_names` | one name of an entity | `name`, `name_key`, `type`, `auto_match` |
| `entity_links` | parent, operator, owner, former name or partner | `from_id`, `to_id`, `relation`, `share_pct` |
| `match_queue` | a name a person must decide on | `document_id`, `name_as_written`, `candidate_ids`, `reason`, `decision` |
| `claims` | one fact with its evidence | see below |
| `trade_flows` | one trade figure | `source`, `partner_basis`, `reporter`, `partner`, `flow`, `hs_code`, `period`, `quantity_t`, `value_eur`, `value_usd` |
| `tenders` | one tender notice | `source`, `notice_id`, `buyer_name`, `buyer_nip`, `quantity_t`, `award_value`, `winner_name`, `deadline`, `contract_end` |
| `opportunities` | one opportunity to score | `entity_id`, `businesses`, `inputs`, `evidence_refs`, `not_recommended`, `pipeline_status` |
| `opportunity_notes`, `opportunity_status_history` | the user's notes; every status change | `opportunity_id`, `at` |
| `source_health` | how one source did last time | `last_status`, `last_success_at`, `consecutive_failures` |
| `runs`, `source_log` | one run; one request | `cost_usd`, `stopped_reason`; `status`, `detail` |

### `claims`

| Column | Values |
|---|---|
| `status` | `accepted` (usable), `review` (a person must look), `rejected`, `superseded` (replaced by a newer reading). **Only `accepted` may be scored or printed** |
| `reasons` | why it is in review or rejected; for an inference, what it rests on |
| `assertion` | `asserted`, `negated`, `planned`, `conditional`, `ended`, `reported_by_others`. **Only `asserted` can earn points.** The others are still useful: "did not get the grant" is a fact |
| `label` | `stated`, `inferred`, `unverified` |
| `evidence_level` | `register_filing`, `full_document`, `news_article`, `search_summary`. A search summary is always `unverified` |
| `origin` | `ai`, `rules`, `curated`, `register`, `manual` |
| `quote_original`, `quote_lang`, `quote_english`, `translation_status` | the original is the evidence; the translation is `machine` or `human` |
| `value_text`, `value_num`, `value_unit`, `value_currency`, `value_per_year`, `value_normalised` | exact words, then what code read from them |
| `date_text`, `date_start`, `date_end` | exact words, then the first and last day they can mean |
| `source_name`, `source_url`, `published_date`, `accessed_date`, `snapshot_id` | where and when |
| `entity_id` | empty while the name waits in `match_queue` |
| `event_key` | claims with the same key are one real event and score once. Default: entity, field and start date |

A saved file from the inbox counts as `news_article`, because we cannot tell what it is. B1 sets `source_type` on new sources;
`store.evidence_level_for()` turns it into a level.

`read_status` of a document: `keyword hit, not read`; `read by rules, not AI`; `read by AI`; `AI reading failed, will retry`;
`AI could not read it, needs a person`; `AI first pass: not relevant` (the cheap first pass said no, so it was not read in full); or empty (not selected, or changed since it was read).

## 5. Interfaces

### Storage (built): `cmm/store.py`

The connection always comes first. Writers save before returning and refuse unknown columns or values.

```python
upsert_entity(con, *, id, legal_name, names=(), **fields)
get_entity(con, id) -> dict | None
list_entities(con, *, country=None, identity_status=None) -> list[dict]
link_entities(con, from_id, to_id, relation, *, share_pct=None, source_url="", as_of="")
list_links(con, entity_id) -> list[dict]
queue_match(con, *, name_as_written, candidate_ids, reason, document_id=0)
pending_matches(con) -> list[dict]
decide_match(con, queue_id, "same" | "different", *, entity_id="", decided_by)
save_claim(con, claim: dict) -> int
replace_document_claims(con, document_id, origin, claims) -> list[int]
list_claims(con, *, entity_id=None, document_id=None, field=None, status="accepted", origin=None) -> list[dict]
review_claim(con, claim_id, "accepted" | "rejected", *, reviewed_by, label=None)
save_trade_flows(con, rows) -> int
list_trade_flows(con, *, hs_code=None, reporter=None, flow=None, source=None, partner_basis=None, period=None) -> list[dict]
save_tender(con, **tender) -> int
list_tenders(con, *, source=None, buyer_entity_id=None, commodity=None) -> list[dict]
upsert_opportunity(con, *, id, entity_id, title, **fields)
get_opportunity(con, id) -> dict | None
list_opportunities(con, *, pipeline_status=None, country=None) -> list[dict]
set_pipeline_status(con, id, new_status, *, changed_by="", reason="")
status_history(con, id); add_note(con, id, text, *, author=""); list_notes(con, id)
record_source_health(con, source_id, *, run_id, label="", new_documents=0, enabled=True) -> str
list_source_health(con) -> list[dict]
list_snapshots(con, document_id) -> list[dict]
ai_spend(con, *, run_id=None, tier=None) -> float
```

Pipeline statuses: New, Researching, Contacted, Parked, Rejected. Businesses: `trading`, `xcelsior`, `finetech`, `ast`.

### B1 sources

```python
# each module in cmm/sources/ (built for the old ones)
collect(con, fetcher, run_id, cfg, src: dict) -> list[int]      # ids of new or changed documents
PoliteFetcher(cfg, offline=False).get(url) -> FetchResult        # .ok .status .content .text .detail
```

- Add the module name to `MODULES` in `pipeline.py` (ask the lead agent), then list the source in `pack.yaml` or `global_sources`.
- Tenders go to `store.save_tender`, trade to `save_trade_flows`, register facts to `upsert_entity` and `save_claim` with origin
  `register`. Text documents go through `sources/base.py: store_text`, with the right `source_type` and `lang`.
- The fetcher refuses a site whose robots.txt it cannot read, checks robots.txt again when a redirect leads to another host,
  and does not store block pages. **To build in `http.py`:** POST requests, a size limit, and waiting as long as a 429 reply asks.
- `select_patterns` in a pack only choose documents to read. They are never evidence.

### B2 entities and curated data

```python
entities.index_for(leads, con=None) -> EntityIndex
EntityIndex.match(name, *, krs="", nip="", regon="", country="") -> Match     # status: matched | review | none
entities.resolve_in_document(con, index, name, *, document_id, krs="", nip="", ...) -> Match
curated.load_curated(pack_dir, known_entities=()) -> Curated                  # raises CuratedError listing every mistake
curated.sync_curated(con, cfg) -> dict                                        # runs in every scan and extract
```

- Order of matching: register number, exact normalised name, listed safe short name. Anything only similar goes to `match_queue`.
  Never compare names in any other way.
- The three YAML files are the master copy. Each file explains its format at the top. The field `context` holds a useful fact that
  is not a scored field.
- `pipeline_status` in `opportunities.yaml` counts only on first load. After that the user's choice in the dashboard wins.

### B3 extraction

```python
extractor.extract_pending(con, run_id, watchlist, *, dry_run=False, method=None, cfg=None, log=print, stats=None, recheck=False) -> dict
extract_schema.validate_claim(claim, entities, source: Source, cfg=None) -> dict       # columns of `claims`, plus entity_ref
extract_schema.validate_payload(payload, doc_text, cfg=None, *, lang="", published="") -> (dict, notes)
ai.build_request(cfg, tier, *, system, payload, question, schema, max_tokens=None) -> dict
ai.run_call(con, client, guard, cfg, *, tier, request, part_sha, prompt_version, schema_version, attempt=1, ...) -> Reply
ai.CostGuard(limit_usd, cfg)       # .reserve() before a call, .settle() after it
```

- **To add a field**, add one `FieldSpec` line to `cmm/claim_fields.py`. The AI schema, the prompt, the checker, the labels and the
  lead view follow. All documents are then read again with the new prompt, which costs money, so add fields in one batch.
  English rule patterns are optional (`rule_patterns_en`). Points for a new field are B4's work.
- `ai_calls.status`: only `ok` counts as read. `truncated` is retried with twice the room, then split in two. `refused` and
  `invalid` are tried again next time, up to `max_attempts_per_part`, then left for a person.
- A new AI step (triage, support, final) uses `build_request` and `run_call` with its own tier name and its own version labels. Give
  it its own `CostGuard` if it has its own cap. The final check is off by default and has a separate USD 5 cap.
- `extract --recheck` runs a changed checker over saved replies, free of charge.
- **Never tested against the live API.** Request shapes were checked against the installed SDK only. Read five documents first.

### B4 scoring

```python
# to build, cmm/scoring.py
score_opportunities(con, cfg, *, weights=None, today=None) -> list[OpportunityScore]      # best first; weights: slider values
score_opportunity(con, opportunity_id, cfg, *, weights=None, today=None) -> OpportunityScore
# to build, cmm/fit.py
why_it_fits(opportunity, claims, cfg) -> str          # accepted claims only
# built, old version, used by the current dashboard and briefings until B6 and B7 have moved over
leads.build_leads(con=None, cfg=None, country=None) -> list[dict]
```

**The score object** is `OpportunityScore` in `cmm/score_model.py`. Build it exactly as defined there, and read it from there:

| Part | Contents |
|---|---|
| `low`, `high`, `best_business`, `rank`, `rank_low`, `rank_high` | the headline. Rank by `low`. The last two are the rank range when weights move by 25% |
| `businesses` | four `BusinessScore`: `low`, `high`, `band`, `criteria`, `gates` |
| each `CriterionScore` | `key`, `label`, `weight`, `low`, `high`, `known`, `evidence_factor`, `reason`, `claim_ids` |
| each `GateResult` | `key`, `label`, `outcome` (pass, cap, stop, hold), `cap`, `reason`, `claim_ids` |
| `main_list`, `held_because` | may it appear in the briefing's main list, and if not, why |
| `why_it_fits`, `unknowns`, `claim_ids` | the paragraph, what to ask next, every claim used |

`claim_ids` are `claims.id` values, valid only within one database. To name a curated fact in a file, use its `evidence_ref`.
Weights, bands, gates and expiry times go in `config/scoring.yaml`. The seven criteria and gates are in `docs/PLAN.md` section 1.

### B5 market (to build)

```python
market.trade_view(con, hs_code, *, reporter="PL", years=5) -> dict    # {"by_origin": [...], "by_dispatch": [...], "sources": [...]}
market.buyer_estimates(con, hs_code, cfg) -> list[dict]               # each labelled inferred, with its method and claim_ids
market.netback(inputs: NetbackInputs) -> NetbackResult                # no database, no network; every default marked illustrative
```

Always show origin and dispatch side by side. `partner_basis` is part of the key: Comext is `dispatch`, Comtrade can be `origin`.

### B6 dashboard

- `app.py` becomes a thin shell. Each page is `cmm/ui/<page>.py` with `render(con, cfg) -> None`.
- Use `safe.esc(text)` for every text from a document, a YAML file or the user inside `st.markdown`, `st.write`, `st.caption` and
  headings. Use `safe.link(label, url)` for every link. Never use `unsafe_allow_html` on text that has not been through `esc`.
- Show `read_status`, `label` and `evidence_level` next to the facts they describe.
- Pages for `pending_matches` and claims in `review` are needed: nothing leaves those queues without a person.
- `start.bat` calls the same commands as the command line. Output is forced to UTF-8 by `cmm/console.py`.

### B7 reports

```python
briefing.build.generate(country, draft=None) -> list[Path]            # built (old version); keep the signature
briefing.top10.generate_top10(draft=None) -> list[Path]               # built (old version)
briefing.digest.weekly_digest(con, cfg, *, since) -> list[Path]       # to build
```

- Print only accepted claims. The main list is every score with `main_list` true. `not_recommended` has its own page.
- Every printed fact needs its source, publication date and access date, from the claim's row.
- PDF and Word files must have the same words. Escape text for each format.

## 6. Commands

`python -m cmm.pipeline <command>`: `scan`, `sources`, `extract` (`--dry-run`, `--recheck`), `eval`, `leads`, `brief`, `top10`,
`curated` (`--check`). Every run is closed with its cost, even if it breaks off.

## 7. Known gaps

- **Status, notes and review decisions live only in the database**, which is not in git. If the file is lost, so are they. B6 should
  offer an export.
- Results made by the old version are ignored. Run `python -m cmm.pipeline extract` once to rebuild them.
- The AI has never read a real document here. All AI tests use hand-written replies.
- The free rules are weak: on the five labelled documents they find 1 of 7 facts, with no false one. They do not understand tense
  or a later sentence that changes the meaning.
- Negative words send a sentence to review even when it is positive ("not only buys"). That is deliberate.
- A short opening such as "Umowę podpisano w 2025 r." is joined to the next sentence. The quote is longer, but nothing is lost.
- If the connection breaks during an AI call, we do not learn its cost. The worst case is held against the cap for that run only.
