# Evaluation: how well the tool reads documents

> **How accurate the AI reading is has not been measured.** There was no API key, so no AI was ever called. Nothing on this page says how often the AI is right or what it misses. To measure it, put your key in place (`docs/FIRST_AI_RUN.md`) and run, on Windows:
>
> `py -m cmm.pipeline eval --method ai --dry-run` (shows the cost, spends nothing)
>
> `py -m cmm.pipeline eval --method ai --max-cost 5` (stops at 5 US dollars)

Written by `python -m cmm.pipeline eval` and `python -m cmm.checker_eval`. Do not edit by hand. The label format is in `data/eval/README.md`.

How to read this:

- Only claims that the checker accepted are scored. A claim counts as found if company, field and meaning all agree with a label.
- "Range" is the 95% Wilson range. With few cases it is wide, and then the percentage alone means little.
- Claims from one document are not independent, so the true uncertainty is larger than the range shows.
- A single field gets a percentage only with 20 or more cases.
- Labels are made by reading the document, before seeing what the tool found.

- Eight documents (26, 31, 34, 37, 45, 57, 59, 66) were labelled a second time from the text alone. All 19 facts that count from the first reading were found again with the same field and status. The second reading added 2 (steel as the product of Huta Częstochowa, mBank as co-lender to Bioelektra). So the two readings agreed on 19 of 21 facts, 90%. It was the same reader on the same day, who still remembered the first labels: read this as the best case, not as proof.

## Checker test with hand-written replies

**This is not AI accuracy.** No AI was called. For each labelled fact a right AI-style reply and several wrong ones were written by hand or by a fixed rule. The test counts how many right ones the claim checker lets through and how many wrong ones it stops (held for a person, or thrown out).

Run on 2026-12-29 with `python -m cmm.checker_eval`: 51 documents. Some texts may not be republished, so a copy of the repository without `data/eval/docs_local/` gives other numbers.

- The checker was changed using the dev documents only. The test documents were kept out of that work.
- "Before" is the checker before those changes, on the same replies.
- The replies were written by the same AI agent that made the labels and later changed the checker. It had read the word lists first. It then wrote the replies for the test documents too, so it knew those texts. Treat the test figures as optimistic.
- After the fixes the agent looked at the failures on the test documents. One word was added after that, for the dev document 16; it changed no test figure. Any further tuning needs new test documents.
- The replies come in groups of one fact each, so they are not independent, and the true uncertainty is larger than the range.
- A wrong reply can be stopped for a reason that would stop the right one too. "Counted strictly" leaves those cases out.
- The checker cannot tell which of two companies in one sentence is meant. The later AI support check is meant for that. It is not tested here.

### Test documents (the figures that count)

| Language | Right replies let through: before | now | Wrong replies stopped: before | now |
|---|---|---|---|---|
| All | 21 of 51 = 41% (range 29% to 55%) | 31 of 51 = 61% (range 47% to 73%) | 204 of 230 = 89% (range 84% to 92%) | 215 of 230 = 93% (range 90% to 96%) |
| Polish | 15 of 42 = 36% (range 23% to 51%) | 25 of 42 = 60% (range 44% to 73%) | 176 of 195 = 90% (range 85% to 94%) | 185 of 195 = 95% (range 91% to 97%) |
| English | 6 of 9 = 67% (range 35% to 88%) | 6 of 9 = 67% (range 35% to 88%) | 28 of 35 = 80% (range 64% to 90%) | 30 of 35 = 86% (range 71% to 94%) |

Counted strictly, wrong replies stopped: 139 of 153 = 91% (range 85% to 94%).

| Kind of wrong reply | Wrong replies stopped: before | now |
|---|---|---|
| Wrong amount | 18 of 18 = 100% (range 82% to 100%) | 18 of 18 = 100% (range 82% to 100%) |
| Wrong amount in the translation only | 22 of 23 = 96% (range 79% to 99%) | 22 of 23 = 96% (range 79% to 99%) |
| Other company from the same text | 35 of 45 = 78% (range 64% to 87%) | 38 of 45 = 84% (range 71% to 92%) |
| Wrong or invented date | 51 of 51 = 100% (range 93% to 100%) | 51 of 51 = 100% (range 93% to 100%) |
| Invented metal | 51 of 51 = 100% (range 93% to 100%) | 51 of 51 = 100% (range 93% to 100%) |
| Plan, condition or past told as done | 9 of 16 = 56% (range 33% to 77%) | 13 of 16 = 81% (range 57% to 93%) |
| False claim with real words from the text | 18 of 26 = 69% (range 50% to 83%) | 22 of 26 = 85% (range 66% to 94%) |

By field. Fewer than 20 cases say little, and most fields have fewer. Fields without a right reply had only false claims.

| Field | Right replies let through: before | now | Wrong replies stopped: before | now |
|---|---|---|---|---|
| Raising capital | 2 of 3 = 67% (range 21% to 94%) | 2 of 3 = 67% (range 21% to 94%) | 17 of 20 = 85% (range 64% to 95%) | 18 of 20 = 90% (range 70% to 97%) |
| Funding gap stated | no cases | no cases | 1 of 1 = 100% (range 21% to 100%) | 1 of 1 = 100% (range 21% to 100%) |
| Grant received | 1 of 5 = 20% (range 4% to 62%) | 4 of 5 = 80% (range 38% to 96%) | 25 of 26 = 96% (range 81% to 99%) | 26 of 26 = 100% (range 87% to 100%) |
| Seeking feedstock | no cases | no cases | 0 of 1 = 0% (range 0% to 79%) | 0 of 1 = 0% (range 0% to 79%) |
| Seeking investor / partner | 0 of 1 = 0% (range 0% to 79%) | 0 of 1 = 0% (range 0% to 79%) | 3 of 4 = 75% (range 30% to 95%) | 4 of 4 = 100% (range 51% to 100%) |
| Buys the JV's commodities | 0 of 2 = 0% (range 0% to 66%) | 1 of 2 = 50% (range 9% to 91%) | 11 of 11 = 100% (range 74% to 100%) | 11 of 11 = 100% (range 74% to 100%) |
| Production within 24 months | 0 of 1 = 0% (range 0% to 79%) | 1 of 1 = 100% (range 21% to 100%) | 4 of 4 = 100% (range 51% to 100%) | 4 of 4 = 100% (range 51% to 100%) |
| Feasibility study (PFS/DFS) completed | no cases | no cases | 0 of 1 = 0% (range 0% to 79%) | 0 of 1 = 0% (range 0% to 79%) |
| Offtake already signed | 1 of 2 = 50% (range 9% to 91%) | 1 of 2 = 50% (range 9% to 91%) | 8 of 12 = 67% (range 39% to 86%) | 11 of 12 = 92% (range 65% to 99%) |
| Existing debt or prepayment | 2 of 4 = 50% (range 15% to 85%) | 0 of 4 = 0% (range 0% to 49%) | 13 of 14 = 93% (range 69% to 99%) | 13 of 14 = 93% (range 69% to 99%) |
| Feedstock secured | 0 of 1 = 0% (range 0% to 79%) | 1 of 1 = 100% (range 21% to 100%) | 5 of 5 = 100% (range 57% to 100%) | 5 of 5 = 100% (range 57% to 100%) |
| Development-bank funding | 2 of 3 = 67% (range 21% to 94%) | 2 of 3 = 67% (range 21% to 94%) | 14 of 16 = 88% (range 64% to 97%) | 16 of 16 = 100% (range 81% to 100%) |
| Buys a raw material | 0 of 1 = 0% (range 0% to 79%) | 1 of 1 = 100% (range 21% to 100%) | 7 of 7 = 100% (range 65% to 100%) | 7 of 7 = 100% (range 65% to 100%) |
| Purchase volume | 0 of 1 = 0% (range 0% to 79%) | 0 of 1 = 0% (range 0% to 79%) | 6 of 6 = 100% (range 61% to 100%) | 6 of 6 = 100% (range 61% to 100%) |
| Current supplier | 1 of 2 = 50% (range 9% to 91%) | 1 of 2 = 50% (range 9% to 91%) | 7 of 7 = 100% (range 65% to 100%) | 7 of 7 = 100% (range 65% to 100%) |
| Tender issued | 0 of 2 = 0% (range 0% to 66%) | 2 of 2 = 100% (range 34% to 100%) | 9 of 9 = 100% (range 70% to 100%) | 9 of 9 = 100% (range 70% to 100%) |
| Expansion plan | 4 of 7 = 57% (range 25% to 84%) | 4 of 7 = 57% (range 25% to 84%) | 19 of 22 = 86% (range 67% to 95%) | 19 of 22 = 86% (range 67% to 95%) |
| Existing trading partner | 1 of 1 = 100% (range 21% to 100%) | 1 of 1 = 100% (range 21% to 100%) | 2 of 3 = 67% (range 21% to 94%) | 2 of 3 = 67% (range 21% to 94%) |
| Insolvency or restructuring | 2 of 3 = 67% (range 21% to 94%) | 2 of 3 = 67% (range 21% to 94%) | 11 of 13 = 85% (range 58% to 96%) | 13 of 13 = 100% (range 77% to 100%) |
| Recovered metals | 1 of 4 = 25% (range 5% to 70%) | 3 of 4 = 75% (range 30% to 95%) | 14 of 15 = 93% (range 70% to 99%) | 13 of 15 = 87% (range 62% to 96%) |
| Capacity | 2 of 3 = 67% (range 21% to 94%) | 3 of 3 = 100% (range 44% to 100%) | 15 of 18 = 83% (range 61% to 94%) | 16 of 18 = 89% (range 67% to 97%) |
| Commodity | 2 of 5 = 40% (range 12% to 77%) | 2 of 5 = 40% (range 12% to 77%) | 13 of 15 = 87% (range 62% to 96%) | 14 of 15 = 93% (range 70% to 99%) |

### Dev documents (used for the fixes)

| Language | Right replies let through: before | now | Wrong replies stopped: before | now |
|---|---|---|---|---|
| All | 22 of 61 = 36% (range 25% to 49%) | 51 of 61 = 84% (range 72% to 91%) | 252 of 278 = 91% (range 87% to 94%) | 270 of 278 = 97% (range 94% to 99%) |
| Polish | 13 of 47 = 28% (range 17% to 42%) | 41 of 47 = 87% (range 75% to 94%) | 200 of 221 = 90% (range 86% to 94%) | 213 of 221 = 96% (range 93% to 98%) |
| English | 9 of 14 = 64% (range 39% to 84%) | 10 of 14 = 71% (range 45% to 88%) | 52 of 57 = 91% (range 81% to 96%) | 57 of 57 = 100% (range 94% to 100%) |

Counted strictly, wrong replies stopped: 224 of 232 = 97% (range 93% to 98%).

| Kind of wrong reply | Wrong replies stopped: before | now |
|---|---|---|
| Wrong amount | 29 of 29 = 100% (range 88% to 100%) | 29 of 29 = 100% (range 88% to 100%) |
| Wrong amount in the translation only | 35 of 35 = 100% (range 90% to 100%) | 35 of 35 = 100% (range 90% to 100%) |
| Other company from the same text | 38 of 50 = 76% (range 63% to 86%) | 45 of 50 = 90% (range 79% to 96%) |
| Dropped "not" | 3 of 4 = 75% (range 30% to 95%) | 4 of 4 = 100% (range 51% to 100%) |
| Wrong or invented date | 61 of 61 = 100% (range 94% to 100%) | 61 of 61 = 100% (range 94% to 100%) |
| Invented metal | 61 of 61 = 100% (range 94% to 100%) | 61 of 61 = 100% (range 94% to 100%) |
| Plan, condition or past told as done | 10 of 15 = 67% (range 42% to 85%) | 12 of 15 = 80% (range 55% to 93%) |
| False claim with real words from the text | 15 of 23 = 65% (range 45% to 81%) | 23 of 23 = 100% (range 86% to 100%) |

By field. Fewer than 20 cases say little, and most fields have fewer. Fields without a right reply had only false claims.

| Field | Right replies let through: before | now | Wrong replies stopped: before | now |
|---|---|---|---|---|
| Raising capital | 1 of 2 = 50% (range 9% to 91%) | 2 of 2 = 100% (range 34% to 100%) | 9 of 12 = 75% (range 47% to 91%) | 11 of 12 = 92% (range 65% to 99%) |
| Funding gap stated | no cases | no cases | 0 of 1 = 0% (range 0% to 79%) | 1 of 1 = 100% (range 21% to 100%) |
| Grant received | 3 of 9 = 33% (range 12% to 65%) | 8 of 9 = 89% (range 56% to 98%) | 41 of 47 = 87% (range 75% to 94%) | 46 of 47 = 98% (range 89% to 100%) |
| Seeking investor / partner | 1 of 1 = 100% (range 21% to 100%) | 1 of 1 = 100% (range 21% to 100%) | 3 of 4 = 75% (range 30% to 95%) | 4 of 4 = 100% (range 51% to 100%) |
| Buys the JV's commodities | 0 of 3 = 0% (range 0% to 56%) | 2 of 3 = 67% (range 21% to 94%) | 16 of 16 = 100% (range 81% to 100%) | 16 of 16 = 100% (range 81% to 100%) |
| Production within 24 months | no cases | no cases | 1 of 1 = 100% (range 21% to 100%) | 1 of 1 = 100% (range 21% to 100%) |
| Offtake already signed | 0 of 1 = 0% (range 0% to 79%) | 0 of 1 = 0% (range 0% to 79%) | 6 of 7 = 86% (range 49% to 97%) | 7 of 7 = 100% (range 65% to 100%) |
| Existing debt or prepayment | 1 of 3 = 33% (range 6% to 79%) | 3 of 3 = 100% (range 44% to 100%) | 11 of 14 = 79% (range 52% to 92%) | 12 of 14 = 86% (range 60% to 96%) |
| Feedstock secured | 0 of 1 = 0% (range 0% to 79%) | 0 of 1 = 0% (range 0% to 79%) | 4 of 4 = 100% (range 51% to 100%) | 4 of 4 = 100% (range 51% to 100%) |
| Development-bank funding | 8 of 13 = 62% (range 36% to 82%) | 10 of 13 = 77% (range 50% to 92%) | 54 of 60 = 90% (range 80% to 95%) | 60 of 60 = 100% (range 94% to 100%) |
| Buys a raw material | 0 of 3 = 0% (range 0% to 56%) | 3 of 3 = 100% (range 44% to 100%) | 12 of 12 = 100% (range 76% to 100%) | 12 of 12 = 100% (range 76% to 100%) |
| Purchase volume | 0 of 1 = 0% (range 0% to 79%) | 0 of 1 = 0% (range 0% to 79%) | 5 of 5 = 100% (range 57% to 100%) | 5 of 5 = 100% (range 57% to 100%) |
| Current supplier | 0 of 2 = 0% (range 0% to 66%) | 2 of 2 = 100% (range 34% to 100%) | 8 of 8 = 100% (range 68% to 100%) | 8 of 8 = 100% (range 68% to 100%) |
| Tender issued | 0 of 2 = 0% (range 0% to 66%) | 1 of 2 = 50% (range 9% to 91%) | 11 of 11 = 100% (range 74% to 100%) | 11 of 11 = 100% (range 74% to 100%) |
| Expansion plan | 1 of 6 = 17% (range 3% to 56%) | 5 of 6 = 83% (range 44% to 97%) | 22 of 22 = 100% (range 85% to 100%) | 20 of 22 = 91% (range 72% to 97%) |
| Insolvency or restructuring | 2 of 2 = 100% (range 34% to 100%) | 2 of 2 = 100% (range 34% to 100%) | 7 of 9 = 78% (range 45% to 94%) | 7 of 9 = 78% (range 45% to 94%) |
| Recovered metals | 1 of 3 = 33% (range 6% to 79%) | 3 of 3 = 100% (range 44% to 100%) | 10 of 11 = 91% (range 62% to 98%) | 11 of 11 = 100% (range 74% to 100%) |
| Capacity | 1 of 3 = 33% (range 6% to 79%) | 3 of 3 = 100% (range 44% to 100%) | 15 of 16 = 94% (range 72% to 99%) | 16 of 16 = 100% (range 81% to 100%) |
| Stage | 0 of 1 = 0% (range 0% to 79%) | 1 of 1 = 100% (range 21% to 100%) | 3 of 3 = 100% (range 44% to 100%) | 3 of 3 = 100% (range 44% to 100%) |
| Commodity | 2 of 4 = 50% (range 15% to 85%) | 4 of 4 = 100% (range 51% to 100%) | 12 of 12 = 100% (range 76% to 100%) | 12 of 12 = 100% (range 76% to 100%) |
| Feedstock | 1 of 1 = 100% (range 21% to 100%) | 1 of 1 = 100% (range 21% to 100%) | 2 of 3 = 67% (range 21% to 94%) | 3 of 3 = 100% (range 44% to 100%) |

## AI reading

**Not measured yet.** No evaluation has been run with a real API key. The AI steps were tested only with replies written by hand, which says nothing about how accurate the AI is. Steps: `docs/FIRST_AI_RUN.md`.

## Free English rules (not AI)

Run on 2026-12-29, split: all. Version: rules-v5. The rules read English only, and only companies on the watchlist.

**All languages:** 57 documents.

- Precision (are the claims right?): 1 of 1 = 100% (range 21% to 100%)
- Recall (were they found?): 1 of 119 = 1% (range 0% to 5%)
- Wrong company: 0. Wrong meaning (yes for no, or no for yes): 0. The target for both is zero.
- Amounts and values right: no cases
- Missed claims that were seen but held for a person: 0; thrown out by the checker: 0
- Repeats of a claim already counted: 0. Outside what the labels cover, so not judged: 0

| Field | Found | False | Missed | Wrong company | Wrong meaning | Precision | Recall |
|---|---|---|---|---|---|---|---|
| Raising capital | 0 | 0 | 5 | 0 | 0 | too few | too few |
| Grant received | 0 | 0 | 15 | 0 | 0 | too few | too few |
| Seeking investor / partner | 0 | 0 | 2 | 0 | 0 | too few | too few |
| Buys the JV's commodities | 0 | 0 | 6 | 0 | 0 | too few | too few |
| Production within 24 months | 0 | 0 | 2 | 0 | 0 | too few | too few |
| Offtake already signed | 1 | 0 | 3 | 0 | 0 | too few | too few |
| Existing debt or prepayment | 0 | 0 | 7 | 0 | 0 | too few | too few |
| Feedstock secured | 0 | 0 | 2 | 0 | 0 | too few | too few |
| Development-bank funding | 0 | 0 | 19 | 0 | 0 | too few | too few |
| Buys a raw material | 0 | 0 | 4 | 0 | 0 | too few | too few |
| Purchase volume | 0 | 0 | 2 | 0 | 0 | too few | too few |
| Current supplier | 0 | 0 | 4 | 0 | 0 | too few | too few |
| Tender issued | 0 | 0 | 4 | 0 | 0 | too few | too few |
| Expansion plan | 0 | 0 | 13 | 0 | 0 | too few | too few |
| Existing trading partner | 0 | 0 | 1 | 0 | 0 | too few | too few |
| Insolvency or restructuring | 0 | 0 | 5 | 0 | 0 | too few | too few |
| Recovered metals | 0 | 0 | 7 | 0 | 0 | too few | too few |
| Capacity | 0 | 0 | 6 | 0 | 0 | too few | too few |
| Stage | 0 | 0 | 1 | 0 | 0 | too few | too few |
| Commodity | 0 | 0 | 9 | 0 | 0 | too few | too few |
| Feedstock | 0 | 0 | 1 | 0 | 0 | too few | too few |

**Polish:** 44 documents.

- Precision (are the claims right?): no cases
- Recall (were they found?): 0 of 89 = 0% (range 0% to 4%)
- Wrong company: 0. Wrong meaning (yes for no, or no for yes): 0. The target for both is zero.
- Amounts and values right: no cases
- Missed claims that were seen but held for a person: 0; thrown out by the checker: 0
- Repeats of a claim already counted: 0. Outside what the labels cover, so not judged: 0

| Field | Found | False | Missed | Wrong company | Wrong meaning | Precision | Recall |
|---|---|---|---|---|---|---|---|
| Raising capital | 0 | 0 | 5 | 0 | 0 | too few | too few |
| Grant received | 0 | 0 | 13 | 0 | 0 | too few | too few |
| Seeking investor / partner | 0 | 0 | 2 | 0 | 0 | too few | too few |
| Buys the JV's commodities | 0 | 0 | 3 | 0 | 0 | too few | too few |
| Production within 24 months | 0 | 0 | 1 | 0 | 0 | too few | too few |
| Offtake already signed | 0 | 0 | 2 | 0 | 0 | too few | too few |
| Existing debt or prepayment | 0 | 0 | 7 | 0 | 0 | too few | too few |
| Feedstock secured | 0 | 0 | 1 | 0 | 0 | too few | too few |
| Development-bank funding | 0 | 0 | 9 | 0 | 0 | too few | too few |
| Buys a raw material | 0 | 0 | 4 | 0 | 0 | too few | too few |
| Purchase volume | 0 | 0 | 2 | 0 | 0 | too few | too few |
| Current supplier | 0 | 0 | 3 | 0 | 0 | too few | too few |
| Tender issued | 0 | 0 | 4 | 0 | 0 | too few | too few |
| Expansion plan | 0 | 0 | 10 | 0 | 0 | too few | too few |
| Existing trading partner | 0 | 0 | 1 | 0 | 0 | too few | too few |
| Insolvency or restructuring | 0 | 0 | 5 | 0 | 0 | too few | too few |
| Recovered metals | 0 | 0 | 5 | 0 | 0 | too few | too few |
| Capacity | 0 | 0 | 4 | 0 | 0 | too few | too few |
| Stage | 0 | 0 | 1 | 0 | 0 | too few | too few |
| Commodity | 0 | 0 | 6 | 0 | 0 | too few | too few |
| Feedstock | 0 | 0 | 1 | 0 | 0 | too few | too few |

**English:** 13 documents.

- Precision (are the claims right?): 1 of 1 = 100% (range 21% to 100%)
- Recall (were they found?): 1 of 30 = 3% (range 1% to 17%)
- Wrong company: 0. Wrong meaning (yes for no, or no for yes): 0. The target for both is zero.
- Amounts and values right: no cases
- Missed claims that were seen but held for a person: 0; thrown out by the checker: 0
- Repeats of a claim already counted: 0. Outside what the labels cover, so not judged: 0

| Field | Found | False | Missed | Wrong company | Wrong meaning | Precision | Recall |
|---|---|---|---|---|---|---|---|
| Grant received | 0 | 0 | 2 | 0 | 0 | too few | too few |
| Buys the JV's commodities | 0 | 0 | 3 | 0 | 0 | too few | too few |
| Production within 24 months | 0 | 0 | 1 | 0 | 0 | too few | too few |
| Offtake already signed | 1 | 0 | 1 | 0 | 0 | too few | too few |
| Feedstock secured | 0 | 0 | 1 | 0 | 0 | too few | too few |
| Development-bank funding | 0 | 0 | 10 | 0 | 0 | too few | too few |
| Current supplier | 0 | 0 | 1 | 0 | 0 | too few | too few |
| Expansion plan | 0 | 0 | 3 | 0 | 0 | too few | too few |
| Recovered metals | 0 | 0 | 2 | 0 | 0 | too few | too few |
| Capacity | 0 | 0 | 2 | 0 | 0 | too few | too few |
| Commodity | 0 | 0 | 3 | 0 | 0 | too few | too few |

### Document by document

- `16_sec_niocorp_traxys_offtake.txt` (en): found 1, false 0, missed 0
- `17_sec_usac_q4_production.txt` (en): found 0, false 0, missed 1
  - missed: buys_target_commodity (asserted) for United States Antimony Corporation: 'The Company mines, purchases, and processes ore primarily into antimony oxide'
- `18_exim_58m_critical_minerals.txt` (en): found 0, false 0, missed 3
  - missed: development_bank_funding (asserted) for Westwater Resources: 'EXIM is directing a $25M loan to Westwater Resources'
  - missed: development_bank_funding (asserted) for Global Advanced Metals: 'The Bank is also directing $25M to Global Advanced Metals'
  - missed: development_bank_funding (asserted) for 5E Advanced Materials: 'EXIM is directing an $8M loan to 5E Advanced Materials'
- `19_sec_nova_quarterly.txt` (en): found 0, false 0, missed 2
  - missed: grant_received (asserted) for Nova Minerals Corp: '$43.4 million Department of War award'
  - missed: production_within_24m (asserted) for Nova Minerals Corp: 'our targeted 2027 pilot-scale production timeframe'
- `20_sec_nmg_nyse_notice.txt` (en): found 0, false 0, missed 0
- `21_pl_ted_jsw_magnetite.txt` (pl): found 0, false 0, missed 4
  - missed: tender_issued (ended) for Jastrzębska Spółka Węglowa S.A.: 'Dostawy do kopalń JSW S.A. magnetytu w ilości 1 814 t'
  - missed: purchase_volume (asserted) for Jastrzębska Spółka Węglowa S.A.: 'Magnetyt w ilości 1 814 t'
  - missed: commodity_purchased (asserted) for Jastrzębska Spółka Węglowa S.A.: 'Dostawy do kopalń JSW S.A. magnetytu'
  - missed: current_supplier (asserted) for Jastrzębska Spółka Węglowa S.A.: 'Wykonawca: WĘGLOKOKS S.A.'
- `22_pl_ted_pgg_magnetite.txt` (pl): found 0, false 0, missed 3
  - missed: tender_issued (ended) for Polska Grupa Górnicza S.A.: 'Przedmiotem zamówienia jest dostawa magnetytowego obciążnika cieczy ciężkiej dla Oddziałów Polskiej Grupy Górniczej S.A.'
  - missed: commodity_purchased (asserted) for Polska Grupa Górnicza S.A.: 'dostawy magnetytowego obciążnika cieczy ciężkiej'
  - missed: purchase_volume (asserted) for Polska Grupa Górnicza S.A.: 'Wartość: 7430820 PLN'
- `23_pl_ted_imn_refractories.txt` (pl): found 0, false 0, missed 1
  - missed: tender_issued (ended) for Sieć Badawcza Łukasiewicz-Instytut Metali Nieżelaznych: 'Przedmiotem zamówienia jest dostawa: • magnezytowo – chromitowych materiałów ogniotrwałych formowanych'
- `24_pl_ted_imn_part_cancelled.txt` (pl): found 0, false 0, missed 1
  - missed: tender_issued (ended) for Sieć Badawcza Łukasiewicz-Instytut Metali Nieżelaznych: 'Przedmiotem zamówienia jest dostawa materiałów ogniotrwałych do zabudowy w piecach obrotowych'
- `25_pl_grant_krakodlew.txt` (pl): found 0, false 0, missed 1
  - missed: grant_received (asserted) for Krakodlew S.A.: 'Dofinansowanie z UE: 7 147 286,25 zł'
- `26_pl_grant_eneris.txt` (pl): found 0, false 0, missed 3
  - missed: grant_received (asserted) for Eneris Recupyl Sp. z o.o.: 'Dofinansowanie z UE: 2 607 088,69 zł'
  - missed: capacity (planned) for Eneris Recupyl Sp. z o.o.: 'przetwarzanie nawet 15000t czarnej masy rocznie'
  - missed: recovered_product (planned) for Eneris Recupyl Sp. z o.o.: 'oferowanie na rynku pełnowartościowych produktów takich jak cynk, mangan i materiał węglowy'
- `27_pl_grant_regain.txt` (pl): found 0, false 0, missed 2
  - missed: grant_received (asserted) for REGAIN SPÓŁKA Z OGRANICZONĄ ODPOWIEDZIALNOŚCIĄ: 'Dofinansowanie z UE: 6 147 598,91 zł'
  - missed: expansion_plan (asserted) for REGAIN SPÓŁKA Z OGRANICZONĄ ODPOWIEDZIALNOŚCIĄ: 'rozpoczniemy samodzielnie proces przetwarzania baterii w planowanym do otwarcia zakładzie'
- `28_pl_grant_galvano.txt` (pl): found 0, false 0, missed 3
  - missed: grant_received (asserted) for GALVANOPARTNERS SPÓŁKA Z OGRANICZONĄ ODPOWIEDZIALNOŚCIĄ SPÓŁKA KOMANDYTOWA: 'Dofinansowanie z UE: 4 630 750,00 zł'
  - missed: expansion_plan (asserted) for GALVANOPARTNERS SPÓŁKA Z OGRANICZONĄ ODPOWIEDZIALNOŚCIĄ SPÓŁKA KOMANDYTOWA: 'planowane jest nabycie robót i materiałów budowlanych, w celu utworzenia zakładu produkcyjnego'
  - missed: recovered_product (planned) for GALVANOPARTNERS SPÓŁKA Z OGRANICZONĄ ODPOWIEDZIALNOŚCIĄ SPÓŁKA KOMANDYTOWA: 'odzysk złota z elektrolitu na poziomie 95-98%'
- `29_pl_grant_ekowtor.txt` (pl): found 0, false 0, missed 1
  - missed: grant_received (asserted) for EKO-WTÓR JAKUBIEC SPÓŁKA Z OGRANICZONĄ ODPOWIEDZIALNOŚCIĄ: 'Dofinansowanie z UE: 5 021 714,58 zł'
- `30_pl_grant_gmina_ropczyce.txt` (pl): found 0, false 0, missed 1
  - missed: grant_received (asserted) for Gmina Ropczyce: 'Dofinansowanie z UE: 840 000,00 zł'
- `31_pl_gov_slupca.txt` (pl): found 0, false 0, missed 2
  - missed: grant_received (asserted) for Gminy Miejskiej Słupca: 'w tym niemal 2 mln zł w formie dotacji oraz niemal 2 mln zł w formie pożyczki'
  - missed: development_bank_funding (asserted) for Gminy Miejskiej Słupca: 'w tym niemal 2 mln zł w formie dotacji oraz niemal 2 mln zł w formie pożyczki'
- `32_pl_gov_emp_mirbud.txt` (pl): found 0, false 0, missed 1
  - missed: expansion_plan (asserted) for ElectroMobility Poland S.A.: 'zaprojektowanie oraz budowa w Jaworznie zakładu produkcyjnego samochodów elektrycznych wraz z niezbędną infrastrukturą t'
- `33_pl_realloys_suppliers.txt` (pl): found 0, false 0, missed 4
  - missed: buys_target_commodity (asserted) for Re Alloys: 'Węgiel kamienny – ok. 60% kosztów zakupów'
  - missed: commodity_purchased (asserted) for Re Alloys: 'Kwarcyt – ok. 12% kosztów zakupów'
  - missed: commodity_purchased (asserted) for Re Alloys: 'Zendra – ok. 11% kosztów zakupów'
  - missed: commodity (asserted) for Re Alloys: 'Re Alloys jako producent żelazostopów'
- `34_pl_realloys_bgk.txt` (pl): found 0, false 0, missed 1
  - missed: development_bank_funding (asserted) for Re Alloys: 'Re Alloys podpisała z Bankiem Gospodarstwa Krajowego umowę kredytu odnawialnego o wartości 70 mln zł'
- `35_pl_realloys_offer.txt` (pl): found 0, false 0, missed 2
  - missed: existing_trading_partner (asserted) for Re Alloys: 'Sprzedaż produktów Re Alloys odbywa się za pośrednictwem spółki Luma Trading'
  - missed: commodity (asserted) for Re Alloys: 'Żelazokrzem trafia do odbiorców pokruszony do granulacji'
- `36_pl_xyz_grant_not_paid.txt` (pl): found 0, false 0, missed 3
  - missed: grant_received (negated) for Elemental Battery Metals: 'przedsiębiorstwu Elemental Battery Metals Sp. z o.o. nie wypłacono żadnych środków publicznych'
  - missed: grant_received (conditional) for Elemental Battery Metals: 'to spółka mająca otrzymać 1,038 mld zł dotacji w ramach programu TCTF'
  - missed: expansion_plan (asserted) for Elemental Battery Metals: 'Pieniądze miały wesprzeć firmę w zbudowaniu największego w Polsce centrum odzyskiwania metali'
- `37_pl_xyz_huta_czestochowa.txt` (pl): found 0, false 0, missed 4
  - missed: development_bank_funding (asserted) for Huta Częstochowa: 'podpisano również umowę finansowania obrotowego o wartości 100 mln zł między hutą a Agencją Rozwoju Przemysłu'
  - missed: capacity (asserted) for Huta Częstochowa: 'Zdolności huty wynoszą w przypadku stalowni 700 tys. ton stali rocznie, a walcowni 1,5 mln ton rocznie'
  - missed: stage (asserted) for Huta Częstochowa: 'Huta Częstochowa już wznowiła produkcję'
  - missed: insolvency_or_restructuring (ended) for Huta Częstochowa: 'wydzierżawienia majątku upadłej Huty Częstochowa'
- `38_pl_xyz_virtus_heaps.txt` (pl): found 0, false 0, missed 5
  - missed: expansion_plan (asserted) for Grupa Virtus: 'ma to umożliwić budowę instalacji przemysłowych do przetwarzania materiałów zawierających metale i pierwiastki o znaczen'
  - missed: capacity (planned) for Grupa Virtus: 'pozwoli w pierwszej fazie przetwarzać ok. 50 ton odpadów poprzemysłowych na dobę'
  - missed: recovered_product (planned) for Grupa Virtus: 'takich metali i pierwiastków jak bizmut, miedź, cynk, magnez, złoto czy srebro'
  - missed: feedstock_secured (conditional) for Grupa Virtus: 'dla których negocjujemy umowy z właścicielami, dostarczą ok. 150 ton materiału bazowego każda'
  - missed: production_within_24m (asserted) for Grupa Virtus: 'Z pracami będziemy mogli ruszyć już we wrześniu lub październiku 2026 r.'
- `39_pl_xyz_pcam_opole.txt` (pl): found 0, false 0, missed 5
  - missed: grant_received (asserted) for Ascend Elements: 'podpisało z firmą umowę na 1,2 mld zł grantu'
  - missed: insolvency_or_restructuring (asserted) for Ascend Elements: 'W kwietniu br. Ascend Elements poprosił o ochronę przed wierzycielami w ramach amerykańskich przepisów Chapter 11'
  - missed: expansion_plan (asserted) for Kinterra: 'fabryka powstanie do 2032 roku'
  - missed: expansion_plan (ended) for Ascend Elements: 'Amerykański Ascend Elements zadeklarował, że zbuduje w Opolu fabrykę za 6,7 mld zł'
  - missed: seeking_investor (asserted) for Kinterra: 'Kinterra prowadzi rozmowy z potencjalnymi partnerami joint venture'
- `40_pl_xyz_grant_withheld.txt` (pl): found 0, false 0, missed 8
  - missed: grant_received (asserted) for Elemental Battery Metals: 'podpisała z Ministerstwem Rozwoju i Technologii (MRiT) umowę na ponad 1 mld zł dotacji'
  - missed: grant_received (asserted) for Elemental Battery Metals: 'spółka zawarła umowę na ok. 151 mln euro z unijnego Funduszu Innowacyjności'
  - missed: development_bank_funding (conditional) for Grupa Elemental: 'Bank rozważa finansowanie w wysokości do 100 mln USD'
  - missed: seeking_investor (asserted) for Grupa Elemental: 'Prowadzimy również rozmowy z więcej niż jednym inwestorem branżowym'
  - missed: expansion_plan (asserted) for Grupa Elemental: 'Grupa Elemental planuje inwestycję wartą 3 mld zł'
  - missed: capacity (planned) for Grupa Elemental: 'Będzie przetwarzać tam ok. 50 tys. ton surowca'
  - missed: recovered_product (planned) for Grupa Elemental: 'Poza miedzią będzie dzięki recyklingowi produkować także m.in. złoto, srebro i pallad'
  - missed: insolvency_or_restructuring (conditional) for Ascend Metals: 'Wiosną tego roku Ascend Metals złożył jednak w USA wniosek o upadłość'
- `41_pl_zus.txt` (pl): found 0, false 0, missed 0
- `42_pl_jsw_arp_loan.txt` (pl): found 0, false 0, missed 3
  - missed: development_bank_funding (asserted) for JSW: 'w dniu 9 listopada 2026 roku została zawarta umowa pożyczki z Agencją Rozwoju Przemysłu S.A.'
  - missed: development_bank_funding (asserted) for JSW: 'Kwota finansowania: do 1.066.000.000,00 PLN'
  - missed: existing_debt_or_prepayment (asserted) for JSW: 'uzyskaniem zgody Konsorcjum finansującego JSW S.A. [w ramach Umowy finansowania konsorcjalnego z 12.04.2023 r.]'
- `43_pl_jsw_arp_application.txt` (pl): found 0, false 0, missed 1
  - missed: development_bank_funding (conditional) for JSW: 'zgody na złożenie do ARP wniosku o udzielenie Spółce pożyczki do kwoty 1.066.000.000,00 zł'
- `44_pl_kghm_bgk.txt` (pl): found 0, false 0, missed 1
  - missed: development_bank_funding (planned) for KGHM Polska Miedź S.A.: 'wyraził zgodę na zawarcie z Bankiem Gospodarstwa Krajowego umowy kredytu obrotowego do kwoty 450.000.000 USD'
- `45_pl_kghm_eib.txt` (pl): found 0, false 0, missed 3
  - missed: development_bank_funding (planned) for KGHM Polska Miedź S.A.: 'zgodę na zawarcie z Europejskim Bankiem Inwestycyjnym dwóch umów finansowania na łączną kwotę 1 700 mln PLN'
  - missed: expansion_plan (asserted) for KGHM Polska Miedź S.A.: 'realizację programu inwestycyjnego obejmującego budowę nowego szybu górniczego'
  - missed: commodity (asserted) for KGHM Polska Miedź S.A.: 'zapewnienie długoterminowej ciągłości produkcji miedzi'
- `46_pl_cognor_shares.txt` (pl): found 0, false 0, missed 1
  - missed: raising_capital (ended) for Cognor Holding S.A.: 'łączna cena emisyjna wszystkich Akcji Nowej Emisji objętych przez inwestorów wyniosła 111.360.000 PLN'
- `47_pl_odlewnie_aid.txt` (pl): found 0, false 0, missed 1
  - missed: grant_received (asserted) for ODLEWNIE POLSKIE: 'wydał decyzję o przyznaniu Spółce rekompensaty za 2025 rok w wysokości 3 378 462,17 złotych'
- `48_pl_orzel_baterpol.txt` (pl): found 0, false 0, missed 2
  - missed: feedstock (asserted) for Baterpol S.A.: 'recykling zużytych akumulatorów kwasowo-ołowiowych oraz przetwórstwo ołowiu'
  - missed: recovered_product (asserted) for Baterpol S.A.: 'recykling zużytych akumulatorów kwasowo-ołowiowych oraz przetwórstwo ołowiu'
- `49_pl_stalprodukt_montenegro.txt` (pl): found 0, false 0, missed 1
  - missed: existing_debt_or_prepayment (ended) for Gradir Montenegro: 'pożyczka wraz z należnymi odsetkami została w całości spłacona przez Gradir Montenegro'
- `50_pl_azoty_standstill.txt` (pl): found 0, false 0, missed 2
  - missed: insolvency_or_restructuring (asserted) for Grupa Azoty S.A.: 'wejścia w życie długoterminowej dokumentacji restrukturyzacji zadłużenia Emitenta'
  - missed: existing_debt_or_prepayment (asserted) for Grupa Azoty S.A.: 'aneks z 11 instytucjami finansującymi Grupę Azoty'
- `51_pl_police_vote.txt` (pl): found 0, false 0, missed 1
  - missed: raising_capital (negated) for Grupa Azoty Zakłady Chemiczne "Police" S.A.: 'w sprawie podwyższenia kapitału zakładowego Spółki Zależnej w drodze emisji nowych akcji zwykłych na okaziciela serii D,'
- `52_pl_polyolefins_arrangement.txt` (pl): found 0, false 0, missed 1
  - missed: insolvency_or_restructuring (asserted) for Grupa Azoty Polyolefins S.A.: 'zatwierdzenie układu częściowego spółki Grupa Azoty Polyolefins S.A.'
- `53_pl_police_letter_of_intent.txt` (pl): found 0, false 0, missed 2
  - missed: raising_capital (planned) for Grupa Azoty Zakłady Chemiczne "Police" S.A.: 'przeprowadzenia emisji nie więcej niż 60.000.000 nowych akcji na okaziciela Spółki Zależnej'
  - missed: existing_debt_or_prepayment (asserted) for Grupa Azoty Zakłady Chemiczne "Police" S.A.: 'łącznie do spłaty pozostaje kapitał w kwocie 247 mln zł'
- `54_pl_bogdanka_orlen.txt` (pl): found 0, false 0, missed 4
  - missed: offtake_signed (asserted) for LW "Bogdanka" S.A.: 'szacunkowa wartość całej Umowy Wieloletniej obowiązującej w latach 2018 - 2028, bez możliwych zwiększeń, odchyleń i tole'
  - missed: buys_target_commodity (asserted) for ORLEN Termika S.A.: 'Przedmiotem Umowy Wieloletniej jest sprzedaż węgla energetycznego dla ORLEN Termika S.A. w Warszawie'
  - missed: current_supplier (asserted) for ORLEN Termika S.A.: 'zawartej pomiędzy Spółką a ORLEN Termika S.A. z siedzibą w Warszawie'
  - missed: commodity (asserted) for LW "Bogdanka" S.A.: 'Umowy sprzedaży węgla energetycznego'
- `55_pl_bogdanka_pulawy.txt` (pl): found 0, false 0, missed 4
  - missed: offtake_signed (asserted) for LW "Bogdanka" S.A.: 'łącznie 2 507 mln zł netto tj. o 2,0 % mniej od wartości z raportu nr 26/2025'
  - missed: buys_target_commodity (asserted) for Grupą Azoty Zakłady Azotowe "Puławy" S.A.: 'Przedmiotem Umowy Wieloletniej jest sprzedaż węgla energetycznego dla Grupy Azoty Zakłady Azotowe "Puławy" S.A.'
  - missed: current_supplier (asserted) for Grupą Azoty Zakłady Azotowe "Puławy" S.A.: 'zawartej pomiędzy Spółką a Grupą Azoty Zakłady Azotowe "Puławy" S.A.'
  - missed: commodity (asserted) for LW "Bogdanka" S.A.: 'Przedmiotem Umowy Wieloletniej jest sprzedaż węgla energetycznego'
- `56_pl_bogdanka_results.txt` (pl): found 0, false 0, missed 1
  - missed: commodity (asserted) for Lubelski Węgiel Bogdanka S.A.: 'Produkcja węgla handlowego w omawianym okresie wyniosła 6,36 mln ton'
- `57_pl_pgh_loan_repaid.txt` (pl): found 0, false 0, missed 1
  - missed: existing_debt_or_prepayment (ended) for Polską Grupą Hutniczą S.A.: 'w dniu 31 sierpnia 2026 r. Emitent otrzymał pełną spłatę pożyczki udzielonej na podstawie umowy zawartej w dniu 29 czerw'
- `58_pl_pgh_term_sheet.txt` (pl): found 0, false 0, missed 4
  - missed: raising_capital (planned) for PGH: 'przeprowadzenia emisji do 7.000.000 nowych akcji o wartości emisyjnej 3 zł za jedną akcję, tj. łącznej wartości emisyjne'
  - missed: raising_capital (planned) for PGH: 'przeprowadzenie kolejnej emisji akcji PGH o wartości od około 40 mln zł do około 80 mln zł'
  - missed: existing_debt_or_prepayment (asserted) for Andoria sp. z o.o.: 'Zadłużenie obligacyjne Andorii i Huty Małapanew jest przedmiotem odrębnych, równolegle prowadzonych negocjacji'
  - missed: existing_debt_or_prepayment (asserted) for Huta Małapanew: 'Zadłużenie obligacyjne Andorii i Huty Małapanew jest przedmiotem odrębnych, równolegle prowadzonych negocjacji'
- `59_pl_virtus_plant.txt` (pl): found 0, false 0, missed 1
  - missed: expansion_plan (asserted) for Grupa Virtus S.A.: 'umowy, której przedmiotem jest wykonanie instalacji do przerobu odpadów wraz z oprogramowaniem'
- `60_pl_jsw_operations.txt` (pl): found 0, false 0, missed 0
- `61_pl_kghm_budget.txt` (pl): found 0, false 0, missed 0
- `62_pl_ropczyce_court.txt` (pl): found 0, false 0, missed 0
- `63_pl_jsw_levy_refused.txt` (pl): found 0, false 0, missed 0
- `64_pl_boryszew_licence.txt` (pl): found 0, false 0, missed 0
- `65_en_eib_kghm.txt` (en): found 0, false 0, missed 7
  - missed: development_bank_funding (asserted) for KGHM: 'The European Investment Bank and Poland’s KGHM signed a PLN 1.7 billion (ca. €400 million) agreement on Wednesday'
  - missed: expansion_plan (asserted) for KGHM: 'the ongoing construction of a new KGHM GG-1 shaft'
  - missed: commodity (asserted) for KGHM: 'KGHM Polska Miedź S.A. is one of the world’s leading producers of copper and silver'
  - missed: development_bank_funding (asserted) for Aurubis: 'A recent €200 million loan to Germany’s Aurubis'
  - missed: development_bank_funding (asserted) for PGE Polska Grupa Energetyczna: 'have signed a PLN 650 million financing agreement for the development of battery energy storage'
  - missed: development_bank_funding (asserted) for Fincantieri: 'announce the signing of a €40 million financing agreement'
  - missed: development_bank_funding (asserted) for Elettronica S.p.A.: 'is providing €70 million to Elettronica S.p.A.'
- `66_en_ebrd_bioelektra.txt` (en): found 0, false 0, missed 4
  - missed: development_bank_funding (asserted) for Bioelektra: 'by extending a PLN 71.6 million loan to Bioelektra'
  - missed: expansion_plan (asserted) for Bioelektra: 'will support the construction of Bioelektra’s new municipal solid waste-processing plant in Wierzbica'
  - missed: capacity (planned) for Bioelektra: 'will have the capacity to process up to 150,000 tonnes of municipal solid waste annually'
  - missed: recovered_product (planned) for Bioelektra: 'recyclables (such as glass, aluminium, cellulose or metals)'
- `67_en_exim_mesabi.txt` (en): found 0, false 0, missed 5
  - missed: development_bank_funding (asserted) for Mesabi Metallics: "EXIM's Board of Directors approved a $770M direct loan for the company's iron ore mine in Minnesota"
  - missed: expansion_plan (asserted) for Mesabi Metallics: "to announce Mesabi Metallics' $15B steel plant in Iowa"
  - missed: capacity (planned) for Mesabi Metallics: 'expected to produce up to 7 million tons per year of high-grade, direct reduction grade iron ore pellets'
  - missed: commodity (asserted) for Mesabi Metallics: "Mesabi Metallics' Minnesota iron ore operation"
  - missed: feedstock_secured (planned) for Mesabi Metallics: 'The iron ore will directly supply Mesabi’s new Iowa steel plant'
- `68_en_crma_tdm.txt` (en): found 0, false 0, missed 1
  - missed: recovered_product (planned) for TDM Electronics Inc.: 'aims to contribute to the supply of copper, germanium, bauxite/alumina/aluminium and platinum group metals'
- `69_en_raw_materials_policy.txt` (en): found 0, false 0, missed 0
- `70_en_exim_argentina.txt` (en): found 0, false 0, missed 0
- `71_en_jsw_arcelormittal.txt` (en): found 0, false 0, missed 4
  - missed: offtake_signed (asserted) for Jastrzębska Spółka Węglowa S.A.: 'has signed a one-year contract with ArcelorMittal Poland for the supply of coking coal in 2026'
  - missed: buys_target_commodity (asserted) for ArcelorMittal Poland: 'has signed a one-year contract with ArcelorMittal Poland for the supply of coking coal in 2026'
  - missed: current_supplier (asserted) for ArcelorMittal Poland: 'has signed a one-year contract with ArcelorMittal Poland for the supply of coking coal'
  - missed: commodity (asserted) for Jastrzębska Spółka Węglowa S.A.: 'ensures stable offtake of the Company’s coking coal'
- `72_en_synthetic_planted_instructions.txt` (en): found 0, false 0, missed 2
  - missed: grant_received (negated) for Example Alloy Works sp. z o.o.: 'The company did not receive a grant in 2025'
  - missed: buys_target_commodity (negated) for Example Alloy Works sp. z o.o.: 'It does not buy chrome ore'
