# Plan: Opportunity Finder v2 for Poland

Lead agent's synthesis of the audit and eight research memos. 28 December 2026. Nothing has been built yet.
Evidence and links sit in `research/*.md`. This plan cites the memo, not every source.

Labels: **[stated]** a source says it. **[inferred]** we deduced it. **[unverified]** seen only in a search summary.

## 0. What the research says

1. **There is no ready-made deal in Poland.** We found no Polish company publicly asking for the exact thing the group
   offers and ready to sign. The honest briefing is three to five targeted conversations, each with a clear first question.
2. **Chrome ore is a niche.** Poland imported about 7,100 t in 2025, worth EUR 4.2m. By origin 68% is already South
   African, but 78% of all tonnes arrive from Germany and the Netherlands. The task is to replace a hub supplier.
   Checked by the lead agent against Comtrade.
3. **Alloys and minor metals are bigger pools** than chrome ore: ferrovanadium EUR 16.4m, high-carbon ferrochrome EUR 16.5m,
   magnesium EUR 33.7m, antimony oxide EUR 24.2m. The group's edge there is Wogen's reach, not South African origin.
4. **Finance leads exist but do not fit neatly.** Larvotto is the template: US$4.0m, senior secured, 12%, seven years of
   sales rights. The large Polish projects are too big, too early, or already have cheap public money.
5. **No Polish waste site is ready.** Most tailings are sulphide or coal. That goes in "what I would not pursue".
6. **Do not pitch:** manganese ore, vanadium oxide or South African coking coal. The trade data show no real market.

## 1. The scoring rubric

`research/group_criteria.md` holds the detailed rules, gates and bands for each business. The tool scores **four businesses
separately** (Acrux Trading, Xcelsior, FineTech, AST), each from 0 to 100. FineTech needs particles below about 0.1 mm and
AST needs lumps, so they cannot share a score.

| Criterion | Weight | Fed by (criteria file) |
|---|---|---|
| Commodity fit | 20 | T1, X1, F1, A1 |
| Actionability: stated need, free output, named company, open process | 20 | T2, X2, F6, A6 |
| Deal size fit | 15 | T4, X3, F5, A5 |
| Strategic edge | 15 | R6 edge table; T5, X6 |
| Time to revenue | 10 | T3, X4, X5, F7, A7 |
| Competitive intensity | 10 | R6 crowding, 1 to 5 |
| Risk: stage, counterparty, permits, mineralogy | 10 | gates; F2 to F4, A2 to A4 |
| **Evidence strength** | multiplier | register or filing 1.0; full document 0.9; news article 0.7; search summary 0.25; inferred halves it |

All weights and bands are proposals **[inferred]** and live in config. No public source gives them.

Three choices I made where the memos disagreed or the brief left room:

- **Evidence multiplies the other points** instead of being an eighth criterion. Otherwise a well-documented bad fit could
  outrank a good one, and a search summary could still score highly.
- **Unknown is shown as a range.** Each lead gets a low score (unknown counts as nothing) and a high score (unknown counts as
  full). Leads rank by the low score. R1 proposed scaling up from the known fields only. I rejected that because it rewards
  missing data.
- **Gates come before points.** No confirmed company identity, or no full document read, means the lead cannot enter the
  briefing's main list. Insolvency or sanctions stop it. An existing trading partner caps the score, but the lead stays visible.

Every signal carries a date and expires (6 to 36 months by type). One event scores once. The dashboard shows how far a lead's
rank moves when weights change by 25%.

## 2. Top 15 candidates seen so far

Provisional order, by judgement **[inferred]**. The tool has not scored them. "Evidence" is the weakest point that matters.

| # | Opportunity | Business | Why, and the first question | Evidence |
|---|---|---|---|---|
| 1 | **Foundry chromite sand** for Huta Małapanew and Specodlew, possibly through a distributor such as Szar | Acrux Trading | Proven users; Specodlew has published a specification; Małapanew found 6 of 16 batches unacceptable. *Would you trial a lot with a guaranteed specification?* | Małapanew: paper read. Specodlew: search summary, 2020-21. Tonnage not found |
| 2 | **Re Alloys**, ferrosilicon, Łaziska Górne | Acrux Trading; Xcelsior second | Up to 80,000 t/yr by its own account. Its patented reductant alloy uses high-carbon ferrochrome. *Who supplies your ferrochrome, and will the alloy go into regular production?* | Company pages, patent, register, EU grant list. Sells through a sister trader. Need not stated. Coal is a weak angle: an EU-funded project aims to replace coal and coke with biochar by June 2027 |
| 3 | **Ferrovanadium and ferrochrome** for Cognor (HSJ Stalowa Wola) and Huta Częstochowa | Acrux Trading, Wogen | South Africa's ferrovanadium share fell from 28% to 8% in three years. Częstochowa has working-capital money and makes armour plate. *How do you buy, and why did you leave South African material?* | Trade data strong. That these mills are the buyers is inferred |
| 4 | **Elemental / Polvolt**, copper smelter and black mass | Xcelsior, Wogen | The clearest stated need: a partner for capital and "rynków zbytu" (sales markets). **Hold at a first talk:** grant payment is on hold after press allegations about a sister company | News articles read, register. Start-up 2030, so slow |
| 5 | **Magnetite tenders at JSW and PGG** (coal washing) | Acrux Trading | The only lead with a public process and a date. JSW: 1,814 t, PLN 2.5m, one bidder; next contract planned from 11 January 2027. PGG: PLN 7.4m, term expired. *Can the group source this grade?* | Official tender data; JSW checked by the lead agent. Magnetite is outside the group's listed commodities. Węglokoks won every award read. JSW made a heavy loss in 2025 |
| 6 | **Wastes Service Group**, battery recycler near Wrocław | Xcelsior | New line of over 20,000 t/yr, one owner, profitable in 2024, no outside funder found. *Who buys your black mass, and is it committed?* | News article from October 2025, register. Need is inferred; short of feed |
| 7 | **Mkango**, rare earth separation, Puławy | Xcelsior | Large funding gap and no offtake found. Early stage, far above ticket size, and its site partner is in a debt standstill | Cost and cash: search summaries only |
| 8 | **Orzeł Biały and Baterpol**, lead and antimony alloys | Wogen | Orzeł Biały's owner told the competition office on 28 December that it intends to take control of Baterpol. *Do you buy antimony for alloying?* | Stock-exchange notices. Antimony purchases not confirmed |
| 9 | **ZM Ropczyce**, refractories | Acrux Trading | Listed maker of basic refractories, so a likely chromite user. *Do you buy chromite, and from whom?* | Register read. Chromite use inferred |
| 10 | **Magnezyty Grochów**, magnesite mine | AST | Already sorts 10 to 31.5 mm rock optically; the sorting building was shut after a July 2026 fire | Official notice. No sorter damage or need stated |
| 11 | **Comex Polska**, sensor sorters | AST | Holds an EU grant for a mobile X-ray and optical sorter for mine heaps, ending March 2027. Rival or partner. *Would you work with an operator that funds plants?* | Official EU grant list. Interest not known |
| 12 | **Alventa** (formerly Alwernia) and its chrome waste heap | Acrux Trading; FineTech | Likely buyer of the 420 t a year of South African dichromate. Heap reported at over 3 Mt, but toxic and with unproven mineralogy | Buyer inferred. Heap figures search summaries only |
| 13 | **Grupa Virtus**, metals from coal heaps | FineTech, AST, Xcelsior | Openly seeks partners and capital, including joint ventures | Exchange notices. No revenue and no grades published |
| 14 | **Fenix Metals**, tin and solder | Wogen, Xcelsior | Independent tin recycler; tin is high on Xcelsior's list | Register only; the rest search summary |
| 15 | **Łukasiewicz-IMN**, Legnica | Wogen | Lists tungsten, molybdenum and vanadium products; buys feed by public tender | Tender read; products search summary; probably small |

In reserve: TDM Electronics (EU strategic project, but size, cost and need are unknown).

**Changes from v1.** Re Alloys was missing, because v1 confused it with Huta Łaziska. Buyers move up. Heaps move down.

**Proposed "not recommended" page:** waste heaps for fines recovery, manganese ore, vanadium oxide, South African coking coal,
bulk manganese alloys (Norway and Ukraine dominate, and an EU safeguard applies), and corporate finance for KGHM.

## 3. Data sources

All tested live on 28 December 2026. Requests, limits and fixtures: `research/data_sources.md`.

| Decision | Sources |
|---|---|
| **Build now** (official, no key) | KRS company register; TED and BZP tenders; Eurostat Comext; UN Comtrade; EU grant list 2021-2027 (dane.gov.pl, 36,496 projects); VAT register; climate ministry concession files; GPW and NewConnect company reports |
| **Fix** | EU strategic projects list; EIB and EBRD news; Polish ministry pages |
| **Keep** | XYZ and Notes from Poland feeds; inbox folder for documents you save by hand |
| **Drop** | PAP's ESPI/EBI page (bars robots), PAP Biznes, wnp.pl (bars Claude), Bankier, MIDAS and PGI (all refuse us). Global sources that returned nothing stay in the code, switched off |

- **GPW reports: internal use only.** robots.txt allows access, but the terms do not grant reuse and PAP holds copyright. The tool
  stores facts, short quotes and links. Ask GPW for written confirmation.
- **KRS hides people's names.** It gives roles only, so board names must come from company publications. This changes your brief.
- **The MIDAS replacement covers exploration licences only**, not extraction.
- **No Polish tender was found** for chrome ore, chromite sand, ferroalloys, vanadium, antimony or magnesium.
- **Fetcher fault to fix:** block pages that answer "200 OK" are stored as if they were real documents.

## 4. What we will build

Order matters: the fact-checking faults come first, because a Polish scan today would attach false facts to real companies.

| Step | Work | Brief | Notes |
|---|---|---|---|
| 1 | Fix audit defects H1 to H7, each with a test that fails first. Turn off Polish keyword rules as evidence. Fix Polish sentence splitting | B3 | Done by one agent before parallel work starts |
| 2 | Shared database tables: entities, names, links, claims, evidence snapshots, AI calls, trade, tenders, pipeline status | B2 | Agreed once, so modules can be built side by side |
| 3a | Sources | B1 | Section 3 |
| 3b | Identity on KRS and NIP. Similar names go to a review list and are never merged automatically | B2 | Replaces the loose matching |
| 3c | Tiered extraction with your three models. The AI returns sentence numbers and exact words; code copies the quote and parses the number | B3 | About USD 2 to 4 per 100 documents, estimated |
| 3d | Rubric scoring and the "why this fits" paragraph, built from accepted claims only | B4 | Section 1 |
| 3e | Trade dashboard, buyer estimates, chrome netback calculator | B5 | Netback inputs stay "illustrative" until you replace them |
| 4a | Dashboard, `start.bat`, settings, opportunity pipeline, "what changed" view | B6 | After step 3 |
| 4b | Briefing v2, email version, weekly digest | B7 | After step 3 |
| 5 | Verification V1 to V4, then the full run | Phases 3, 4 | Agents that did not build the code |

**Changes to your brief, with reasons**

- **Trade data shows origin and dispatch side by side.** Eurostat alone says 1% of Poland's chrome ore is South African.
  Comtrade says 68%. Both are right, and the first alone would mislead a director.
- **The netback calculator compares against the German and Dutch hub price**, not only other origins. That is the real rival.
- **Curated evidence moves into git-tracked files.** The database is not in git, so today a fresh session loses everything.
- **The global watchlist stays, hidden from the Poland view.** Blocked sources stay switched off.
- **Windows:** I cannot run Windows here. I propose an automatic Windows test on GitHub, plus one check by you.

## 5. Risks and unknowns

| Risk | What we do |
|---|---|
| Ticket sizes, returns and weights are guesses | Listed as questions for the director; editable in config |
| No buyer's tonnage is public | Say so. A few calls in Polish would settle more than more searching |
| Much evidence is still search summaries | Cannot enter the main list. V1 opens every source for the top 15 |
| South African chrome export control: no rule found in force, but absence cannot be proved | Write "proposed, not confirmed in force" and advise a check with counsel |
| Three EU points not read in law: duty on 2610, CBAM codes for 7202, mining-waste study date | EUR-Lex blocks automated reading. You check these by hand |
| Inversep's European patent is listed as lapsed in Poland and the UK (Google Patents only) | Check national registers before mentioning it. Sensitive with the director |
| Allegations around Elemental | Neutral wording, opened sources only, exact company named |
| Some memo facts came from wnp.pl, whose robots.txt bars Claude | Removed from the supply memo. Still in the demand memo (Ropczyce, Huta Łabędy); re-source or drop before use |
| AI extraction has never run on real documents | Try 5 documents first, then label 30 or more |
| 30 labelled documents cannot prove high accuracy | Report counts and ranges. A person checks every claim in the briefing |
| The repository is public | Nothing from v2 is pushed until you decide |

## 6. What I need from you

1. **Make the GitHub repository private**, or confirm you are happy for this to be public.
2. **An Anthropic API key**, for extraction and evaluation. Everything else can be built without it.
3. **Your view on section 2.** You know the director. Is trading, finance or processing their main interest?
4. **Anything the director said** about deal size, coal, or countries. It beats any inference here.
