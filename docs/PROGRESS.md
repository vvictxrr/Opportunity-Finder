# Progress: Opportunity Finder v2

Updated by the lead agent so a fresh session can pick up here. The full brief is in the session prompt of 28 Dec 2026;
the plan is `docs/PLAN.md`.

| Phase | Status |
|---|---|
| 0 Audit (`docs/AUDIT.md`) | done 28 Dec 2026 |
| 1 Research R1 to R8 (`research/*.md`) | done, two passes |
| 1 Synthesis (`docs/PLAN.md`), then check in with the user | done; the user approved it |
| 2 Build, steps 1 and 2 (audit fixes, shared tables, `docs/ARCHITECTURE.md`) | done 29 Dec 2026 |
| 2 Build, step 3 (B1 sources, B2 entities and data, B3 extraction, B4 scoring, B5 market) | done |
| 2 Build, step 4 (B6 dashboard, B7 reports; v2 reports go to the git-ignored `private_reports/`) | done |
| 3 Verification V1 to V4 | done: `docs/FACT_CHECK.md`, `docs/DEVILS_ADVOCATE.md`, `docs/EVAL.md`, `docs/REVIEW.md` |
| 4 Run and deliver | done 29 Dec 2026 without AI reading (no key here). The database and reports are not in git |

Branch: `claude/eloquent-rubin-psrf6y`. Shared research rules: `research/README.md`. Agent definitions: `.claude/agents/`.

The repository is public. The user confirmed on 29 Dec 2026 that this material may be pushed.

## Left to do

- The first AI run, with a real key: `docs/FIRST_AI_RUN.md`. AI accuracy on real documents has never been measured.
- The open findings in `docs/REVIEW.md`. None is rated high.
- Never built: the REGON register and the EU Funding portal. The VAT list is skipped, because its robots.txt cannot be read.
- All 24 policy points rest on search summaries. No lead has a sourced position, so the map has no dots.
- Sanctions and existing trading partners have not been checked for any lead.
