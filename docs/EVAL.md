# Evaluation: how well the tool reads documents

Written by `python -m cmm.pipeline eval`. Do not edit by hand. The label format is in `data/eval/README.md`.

How to read this:

- Only claims that the checker accepted are scored. A claim counts as found if company, field and meaning all agree with a label.
- "Range" is the 95% Wilson range. With few cases it is wide, and then the percentage alone means little.
- Claims from one document are not independent, so the true uncertainty is larger than the range shows.
- A single field gets a percentage only with 20 or more cases.
- Labels are made by reading the document, before seeing what the tool found.

## AI reading

**Not measured yet.** No evaluation has been run with a real API key. The AI steps were tested only with replies written by hand, which says nothing about how accurate the AI is. Steps: `docs/FIRST_AI_RUN.md`.

## Free English rules (not AI)

Run on 2026-12-29, split: all. Version: rules-v5. The rules read English only, and only companies on the watchlist.

**All languages:** 5 documents.

- Precision (are the claims right?): 1 of 1 = 100% (range 21% to 100%)
- Recall (were they found?): 1 of 7 = 14% (range 3% to 51%)
- Wrong company: 0. Wrong meaning (yes for no, or no for yes): 0. The target for both is zero.
- Amounts and values right: no cases
- Missed claims that were seen but held for a person: 0; thrown out by the checker: 0
- Repeats of a claim already counted: 0. Outside what the labels cover, so not judged: 0

| Field | Found | False | Missed | Wrong company | Wrong meaning | Precision | Recall |
|---|---|---|---|---|---|---|---|
| Grant received | 0 | 0 | 1 | 0 | 0 | too few | too few |
| Buys the JV's commodities | 0 | 0 | 1 | 0 | 0 | too few | too few |
| Production within 24 months | 0 | 0 | 1 | 0 | 0 | too few | too few |
| Offtake already signed | 1 | 0 | 0 | 0 | 0 | too few | too few |
| Development-bank funding | 0 | 0 | 3 | 0 | 0 | too few | too few |

**Polish:** no labelled documents were scored.

**English:** 5 documents.

- Precision (are the claims right?): 1 of 1 = 100% (range 21% to 100%)
- Recall (were they found?): 1 of 7 = 14% (range 3% to 51%)
- Wrong company: 0. Wrong meaning (yes for no, or no for yes): 0. The target for both is zero.
- Amounts and values right: no cases
- Missed claims that were seen but held for a person: 0; thrown out by the checker: 0
- Repeats of a claim already counted: 0. Outside what the labels cover, so not judged: 0

| Field | Found | False | Missed | Wrong company | Wrong meaning | Precision | Recall |
|---|---|---|---|---|---|---|---|
| Grant received | 0 | 0 | 1 | 0 | 0 | too few | too few |
| Buys the JV's commodities | 0 | 0 | 1 | 0 | 0 | too few | too few |
| Production within 24 months | 0 | 0 | 1 | 0 | 0 | too few | too few |
| Offtake already signed | 1 | 0 | 0 | 0 | 0 | too few | too few |
| Development-bank funding | 0 | 0 | 3 | 0 | 0 | too few | too few |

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
