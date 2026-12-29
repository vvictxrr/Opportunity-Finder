# Labelled documents

These files are the test of how well the tool reads. One document has one label file. To add a document you add two
files. No code changes.

| Folder | What it holds |
|---|---|
| `docs/` | Texts we may publish: official filings, registers, tenders and public bodies. In git |
| `docs_local/` | Texts we may **not** publish, such as press articles. On your computer only; git ignores it |
| `labels/` | One `.yaml` file per document. In git, so keep quotes short |
| `results/` | The last result of each method. Written by the tool |

## Add a document

1. Save the text as `.txt`, `.html` or `.pdf` in `docs/` or `docs_local/`. A `.txt` file starts with these lines, then a blank line, then the text:

   ```
   URL: https://...
   TITLE: ...
   DATE: 2026-11-13
   LANG: pl
   ```

2. Read the **whole** document. Do this **before** you see what the tool found in it.
3. Write `labels/<same name>.yaml` in the format below.
4. Check it: `python -m cmm.pipeline eval --check`. Every mistake is listed in plain words.
5. Score it: `python -m cmm.pipeline eval` (rules, free) or `python -m cmm.pipeline eval --method ai` (paid).

Open only sites whose robots.txt and terms allow it, or save the page by hand in your browser. A label whose text is not on
the computer is reported as "not scored". It is never counted as a miss.

## Format

```yaml
file: 21_example.txt            # required; name in docs/ or docs_local/
lang: pl                        # required; pl, en, ...
relevant: true                  # required; true if the document holds at least one signal (not only facts such as a location)
claims:                         # required; [] if there are none
- entity: "Huta X S.A."         # required; the company the claim is about, word for word as the document writes it
  field: grant_received         # required; a name from cmm/claim_fields.py
  status: negated               # required; asserted | negated | planned | conditional | ended | reported_by_others
  quote: "Spółka nie otrzymała dotacji"     # required; exact words, short, from one sentence if possible
  value_text: ""                # exact words of the amount or value; must be inside the quote
  date_text: ""                 # exact words of the date; must be inside the quote
  counterparty: ""              # the other side, word for word
  aliases: ["Huta X"]           # other names in this document that mean the same company
  or_fields: []                 # other fields that would also be right
  optional: false               # true: debatable. Not a miss if absent, not an error if found
  note: ""
url: "https://..."
split: dev                      # dev: used while improving the prompt. test: locked away until the prompt is final
labelled_by: "initials or role, no personal data"
labelled_on: "2026-12-29"
note: ""
scope:                          # leave out if you looked for every field and every status
  fields: all                   # or a list: claims in other fields are then not judged
  statuses: all                 # or a list, e.g. [asserted]
```

A document with nothing to find is useful. Give it `relevant: false` and `claims: []`.

## Rules for labelling

- Label what the document **says**, not what you know. If it is not in the text, it is not a label.
- One label per fact. If a fact is repeated, quote the clearest sentence.
- Label the refused grant, the ended contract and the cancelled tender too, with that status. They are the hardest cases.
- For a need, a search, a tender or a plan, `asserted` means the company states it now.
- The entity is the company that acts: the one that got the grant, buys the ore or issued the tender.
- What counts for each field is written next to it in `cmm/claim_fields.py`. If two fields could be right, use the better one and put
  the other in `or_fields`.
- If you cannot decide, set `optional: true` and say why in `note`.
- Put quotes around anything with a colon, a number or the words yes, no, on or off.

## What to include

At least 30 documents, 20 of them Polish and 10 with nothing to find. Include refused grants, producers that are not buyers, ended
contracts, similar company names, old news, tables, and a page with instructions aimed at an AI. For claims about quality, about 100
documents are needed (`research/methods.md`, section 6). Relabel ten of them a week later and note how often you agree with yourself.

## How it is scored

Only claims the checker accepted are compared.

| Word | Meaning |
|---|---|
| Found | Company, field and meaning (true now, or not) all agree with a label |
| False | An accepted claim that no label supports |
| Missed | A label with no accepted claim. A document the AI could not read counts as missed in full |
| Wrong company | The right fact given to another company. Also counted as false |
| Wrong meaning | A "no" read as "yes", or the other way round. Also counted as false |
| Repeat | A second claim for a label already found. Not an error |
| Not judged | A claim outside `scope`, or for an optional label |

Company names must be equal after normalising, or both be known names of one company. Part of a name is never enough.

## The checker test

`python -m cmm.checker_eval` tests the claim checker with hand-written replies. It is free, calls no AI and says nothing
about how accurate an AI is. Add `--show` to list what went wrong, and `--split dev` while you change the checker.

The hand-written parts are in `data/eval/checker/replies.yaml`. For texts that are not in git they are in
`data/eval/docs_local/replies.yaml`, because they hold translations of those texts. For each label file name:

- `names`: other companies in the text that an AI could confuse with the right one.
- `correct`: for each claim number of the label file, `english` (translation of the cited sentences), `commodity` (exact words)
  and `also` (quotes from further sentences to cite).
- `false`: claims that use real words from the text but are wrong, each with `entity`, `field`, `quote` and `why`.

## Where the texts come from

- Documents 25 to 30: EU grant list on dane.gov.pl, dataset 13939, CC0 1.0. In git.
- 31 and 32: gov.pl pages (NFOŚiGW and Ministry of State Assets), CC BY-SA 4.0, shortened to plain text. In git. The page address is in the first line of each file.
- 67, 69 and 70: EXIM and gov.pl pages in English. In git. EXIM is a US government agency. Its own terms page could not be opened.
- 21 to 24 (TED, put together from notice fields), 33 to 66 without the ones above, 68 and 71: not in git, because reuse
  is not allowed or was not confirmed. Only labels with short quotes and links are.
- 72: written by a tester. It is not a real page.
