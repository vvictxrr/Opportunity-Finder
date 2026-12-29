# Security, money and Windows review

Date: 2026-12-29. The reviewer did not build the tool. All tries used made-up documents, hand-written AI answers and fake keys.
No real AI call was made and no Windows computer was used.

"Fixed" means the code was changed and a test covers it. Line numbers are those on the day of the review.
The new tests are in `tests/test_spending.py`, `tests/test_hostile_input.py` and `tests/test_docs_and_privacy.py`.

## Serious

| # | Where | What went wrong | State |
|---|---|---|---|
| 1 | `cmm/ai.py:182` | The Anthropic library repeats a request up to two more times by itself, also after a time-out. Each try may be billed. The cap counted one. A run could pass its cap without showing it | Fixed. The library no longer repeats. We ask again only after "too many requests" or a server error, which we understand are not billed |
| 2 | `cmm/commands/extract.py`, `scan.py` | With a key saved, `extract`, `scan`, `eval --method ai` and `final-check --run` spent up to USD 5 without a question. The README says the tool asks first | Fixed in `cmm/spending.py`. The command names the cap and waits for `yes`, or needs `--yes` |
| 3 | `cmm/pipeline.py`, `cmm/ui/jobs.py` | A run in PowerShell and one in the dashboard could go at once. Both would pay for the same documents, each with its own cap | Fixed. One paid run at a time, on one computer |
| 4 | `docs/FIRST_AI_RUN.md` step 4 | The first paid run had a cap of USD 0.50. One call can cost up to USD 0.65, so the run stopped before reading anything. **Reproduced** | Fixed. The cap is now USD 3 |
| 5 | `README.md`, `docs/FIRST_AI_RUN.md` | `start.bat` installs into its own folder, but the `py -m ...` commands use another Python. They would stop with "No module named ..." | Fixed in the text. Not tried on Windows |
| 6 | `cmm/textextract.py:96` | A page with a very long row of dots made the sentence splitter extremely slow. 100,000 dots did not finish in 8 seconds. One such page could hang a scan. **Reproduced** | Fixed. The same text now takes well under a second |
| 7 | `cmm/extract_schema.py:240` | The AI's English translation is printed in reports, but only its numbers, dates and "not" were checked. A hostile page could get the AI to add a sentence, a link or an email address | Fixed in part. Added addresses and very long translations go to a person, and the second AI check now sees the translation. A short, false addition still depends on that AI check |

## Medium

| # | Where | What went wrong | State |
|---|---|---|---|
| 8 | `cmm/ai.py:247` | If the connection broke in the middle of a long answer, the run crashed. The call was not recorded, and its money was not held against the cap | Fixed |
| 9 | `cmm/ai.py:110` | The worst case counted 1.5 characters per token for everything. Digits, signs and rare letters can be one token each, so tables could cost more than was reserved | Fixed |
| 10 | `cmm/db.py:364`, `cmm/pipeline.py:59` | The database was locked for other programs during the whole first filter, and others waited only 5 seconds. A paid answer could be lost with "database is locked" | Fixed. Short lock, 60 seconds of waiting |
| 11 | `cmm/http.py:95` | A link or redirect could send the tool to an address inside the home or office network, such as a router page. The text could then have gone to the AI | Fixed for links, redirects and robots.txt |
| 12 | `cmm/sources/base.py:103` | A feed whose content is a file name made the feed reader open that file on this computer. **Reproduced** | Fixed |
| 13 | `cmm/scoring.py:581` | An out-of-date final check was shown as "Passed" | Fixed. It is now "Not checked" and listed among the unknowns |
| 14 | `cmm/scoring.py:580` | If the final check **flags** a lead, any later change of its evidence, even a small one, takes the flag away. The lead can return to the main list without a person looking | **Open.** An existing test asks for this, so the owner must decide. Advice: keep the hold until a new check |
| 15 | `cmm/textextract.py:15` | A control character from a PDF stopped the Word report with an error. A broken character could stop the whole inbox. Invisible characters could hide "ignore previous instructions" from the check. **Reproduced** for Word | Fixed |
| 16 | `cmm/commands/briefings.py:7` | On Windows, a report that is open in Word cannot be replaced. The user saw a technical error | Fixed. It says which file to close. Tried with a simulated error only |
| 17 | `cmm/config.py:193` | A `.env` file made with PowerShell's `>` is stored as UTF-16. Every page that looks for the key crashed. **Reproduced** | Fixed |
| 18 | `data/eval/docs/17`, `19`, `20` | Email addresses and phone numbers of named press contacts were in the public repository | Fixed in the files. They are **still in the git history**. Removing them there means rewriting it, which the owner must decide |

## Low

| # | Where | What | State |
|---|---|---|---|
| 19 | `cmm/http.py:239` | robots.txt had no size limit | Fixed, 2 MB |
| 20 | `cmm/textextract.py:10` | A small PDF could unpack into endless text | Fixed. Text stops at 3 million characters |
| 21 | `cmm/ai.py:133` | A wrongly pasted key that does not start with `sk-ant-` was not removed from error messages | Fixed |
| 22 | `cmm/store.py:233` | If a person accepted or labelled a curated fact and its text in `evidence.yaml` is corrected later, the old label stays on the new text | Open |
| 23 | `cmm/http.py` | A site that sends its answer one letter at a time can hold a scan for a very long time. The Stop button works | Open |
| 24 | `cmm/http.py:95` | The address is looked up once for the check and again for the request. A hostile name server could give two answers | Open. Very unlikely here |
| 25 | `cmm/sources/eu_grants.py:114` | The Excel file from dane.gov.pl may be 80 MB, and its unpacked size is not checked | Open. It is an official source |
| 26 | `cmm/ui/trade.py`, `cmm/ui/sources.py` | Streamlit tables can be saved as CSV. A text that starts with `=` would be a formula in Excel. We found no table there that shows free text from web pages | Open |
| 27 | `cmm/ui/jobs.py:152` | Stopping a paid run in the middle of a call loses that one answer. It may have been billed and is not counted | Open. Cannot be fixed on our side |
| 28 | `requirements.txt` | Versions are limited to small updates, not fixed to one. A new install can differ from the tested one | Open. Reasonable for this use |

## Looked at, nothing wrong found

- **Key:** kept only in `.env`, which git ignores. Not in the database, run files, child command lines or reports. The program that the dashboard
  starts gets it in its environment, as any program on the same account could. No key was found in the files or the git history.
- **Text from documents:** goes to the AI as data inside a tool result. A forged end of that result stays inside the data. HTML, links and
  pictures from documents are shown as plain text in the dashboard.
- **Final check:** returns only codes. It cannot add facts or raise a score.
- **Files and database:** SQL values are never pasted into commands. YAML is read safely. No file name from a document is used as a path.
  Zip files are read in memory with a size limit. A classic XML bomb in a feed did no harm.
- **Dashboard:** answers on this computer only. Streamlit's own protection against other sites is on.
- **Your work:** statuses and notes survive a reload and a database upgrade. Reports use accepted facts only.
- **Public files:** the longest quote in the Polish evidence has 57 words and is from an official filing. No private report is or was in git.
- **Known security problems in the parts we use:** not checked. The tool for that was not at hand.

## Only a real Windows computer can show

- Whether `start.bat` works after a real double-click with the "Windows protected your PC" box, and with a virus scanner.
- Whether Stop ends a run cleanly, and whether the message for a report open in Word appears.
- Whether the `py` commands work after the one-time install.

## Only a real key can show

- Whether our request is accepted as we send it, and what a document really costs. All prices and token counts are assumptions.
- How well the AI reads, and how often it follows a hostile page. Our tests check what the code does with an answer, not the answer.
- Whether failed requests are really not billed. Set a monthly limit at `platform.claude.com` as a second safety net.
