# First AI run

For a Windows PC. About five documents first, then a check of the cost, then the evaluation.

**The AI has never read a real document in this project.** All tests used replies written by hand. So treat this as a trial, and read
what comes out. Every price below is an estimate, not a measurement.

Open PowerShell in the project folder. Run the commands one at a time. Before the first one, run this once, even if you use `start.bat`:

```
py -m pip install -r requirements.txt
```

If it fails because your Python is too new, install Python 3.13 and type `py -3.13` instead of `py` everywhere.

## 1. Add your key

1. Create a key at `platform.claude.com`, under API keys. Set a monthly spending limit there too.
2. Run `New-Item .env -ItemType File`, then `notepad .env`. Type one line and save:

   ```
   ANTHROPIC_API_KEY=your key
   ```

Do not put the key in a chat, an email or any other file. Git ignores `.env`. The tool never prints the key.

## 2. Collect documents (free)

```
py -m cmm.pipeline scan --pack poland --dry-run
```

This fetches pages and shows an estimate. It does not use the AI. Skip it if you have scanned before.

## 3. See the cost of five documents (free)

```
py -m cmm.pipeline extract --dry-run --limit 5
```

Look at the table: documents, tokens and USD for each step. At the end, `"ai_skipped"` must be empty. If it says "no API key",
go back to step 1 and check that the file is called `.env` and not `.env.txt`.

## 4. Read five documents (paid)

```
py -m cmm.pipeline extract --limit 5 --max-cost 3
```

It says how much it can spend. Type `yes` to go on.

We expect roughly USD 0.10 to 0.50. The run stops by itself before it could pass USD 3. Do not set a lower limit: before
each call the tool checks that even the dearest possible answer would fit. That is about USD 0.65 for a short document and can be
USD 2 for a very long one. If it stops early, nothing is lost:
the same command goes on where it stopped and does not pay twice.

If you see "the API key was refused", nothing was read. Check the key. If you see "API errors", send us the message.

## 5. Check the cost and the result

- Just above the last block in curly brackets, the tool shows the real tokens and USD for each step. Compare them with step 3, and with the usage page at
  `platform.claude.com`.
- If the real cost is more than twice the estimate, stop and tell us before reading more.
- Open the dashboard with `py -m streamlit run app.py`. For each new fact, click the source and compare the quote. Look for the wrong
  company, and for a "no" read as "yes".

## 6. Run the evaluation (paid, about USD 2.20)

```
py -m cmm.pipeline eval --check
py -m cmm.pipeline eval --method ai --dry-run
py -m cmm.pipeline eval --method ai --max-cost 5
```

The result is in `docs/EVAL.md`. Read the ranges, not only the percentages. The test has 51 real documents, 44 of them Polish.
Some of their texts may not be republished, so a fresh download does not include them. The tool then says which are missing and tests
the rest. `data/eval/README.md` says how to save them yourself.

Until this has been run, nobody knows how well the AI reads. With answers written by hand, the checker let through 61% of the right
ones and stopped 93% of the wrong ones. So expect many good facts to wait on the **Review** page.

## 7. Read the rest

```
py -m cmm.pipeline extract --dry-run
py -m cmm.pipeline extract
```

The cap is USD 5 per run. To change it for one run, add for example `--max-cost 3`.

For the first 100 documents or so, add `--read-all`. The cheap first pass then still gives its opinion, but nothing is skipped, so we
can see what it would have missed.

## 8. Before a board briefing (optional, own cap of USD 5)

```
py -m cmm.pipeline final-check
py -m cmm.pipeline final-check --run
```

The first shows the cost only. The second asks the strongest model to argue against the top 20 leads. It can confirm, downgrade or flag
a lead. It cannot add facts or raise a score. A person must still check every fact in the briefing.
