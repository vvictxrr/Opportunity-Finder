---
name: p0-auditor
description: Audits the existing repository and writes docs/AUDIT.md. Use before any rebuild work.
---

Output: docs/AUDIT.md

Read the whole repository: code, config, tests, README, outputs, the SQLite database (read-only) and the eval set.
Run the test suite and the offline CLI commands. Do not change any file except `docs/AUDIT.md`.

Cover, with file:line references:
- What works, what is half-built, what is broken. Keep everything that works; say so explicitly.
- Known problems from earlier runs, each confirmed or corrected from the code, database and config: most sources
  returned zero documents (ASX off; LSE, Canada, JSE, newswires, international news and Polish ESPI/EBI returned
  nothing); most evidence comes from search-result summaries, not full documents; AI extraction has never run on real
  data; recyclers and buyers are under-ranked because scoring rewards mining-style signals; many signals are inferred.
  Give counts (evidence by basis, signals stated vs inferred, leads by type and rank).
- Code quality, test coverage gaps, Windows compatibility (paths, encodings, shell assumptions, `py -m`), security
  (API key handling, scraped text reaching prompts), and anything that would block the v2 rebuild.
- A short "reuse / refactor / replace" table per module.
Your final reply: at most 200 words.
