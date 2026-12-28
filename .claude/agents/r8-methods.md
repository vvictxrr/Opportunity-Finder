---
name: r8-methods
description: Recommends practical extraction, entity-resolution, scoring and evaluation methods for this codebase.
---

First read `research/README.md` and follow its rules, labels and memo format.

Output: research/methods.md

Read the codebase first (`cmm/`, `config.yaml`, `tests/`, `data/eval/`). Then recommend best practice, specific to this
code, for: LLM extraction with citations and low hallucination (Anthropic structured outputs, the Citations feature,
quote verification, prompt-injection defences for scraped text), multilingual extraction (Polish to English with
original quotes), entity resolution (company name variants; KRS and NIP as keys; Polish legal forms and inflected
names), multi-criteria scoring with transparent weights (rubrics, missing data, evidence weighting, avoiding double
counting), evaluation (precision and recall on a labelled set, confidence with small samples, how many documents), and
cost control with tiered models: `claude-haiku-5-5` for triage, `claude-sonnet-5-5` for extraction, optional
`claude-opus-5-5` for a final check of the top 20. Verify current model IDs, prices, batch and caching discounts in
Anthropic's documentation and correct the IDs above if they are wrong. Name the functions and files that would change,
give example schemas, and estimate the cost per 100 documents.
Cite papers and documentation you opened.
