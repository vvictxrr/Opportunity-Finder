# Opportunity Finder

This tool looks for business openings in metals and minerals in Poland. It collects public documents, keeps the facts with their
sources, and ranks the openings for four businesses: metals trading, finance, recovery of fine particles, and ore sorting.

It is independent research by a student. It does not speak for any company it names.

One rule matters most: **every fact must point to a source, and nothing is invented.** If a fact is missing, the tool says so.

## Start it (Windows)

1. Install Python 3.13 from <https://www.python.org/downloads/>. In the installer, tick **Add python.exe to PATH**.
2. On the GitHub page of this project, choose **Code**, then **Download ZIP**.
3. Right-click the ZIP file and choose **Extract All**. Use a short folder path, such as `C:\OpportunityFinder`.
4. Open the folder and double-click **start.bat**.

The first start installs what is missing. That can take several minutes. Then your browser opens the dashboard.
Keep the black window open while you work. Close it to stop.

If Windows shows a blue "Windows protected your PC" box, it is because the file came from the internet. Look at `start.bat` in Notepad
first if you want to see what it does. Then choose **More info** and **Run anyway**.

## Your first session

1. Open **Run** and collect documents. This is free. Sites are asked slowly on purpose, so it can take half an hour or more.
2. On the same page, score the opportunities. This is free and takes a few seconds.
3. Open **Opportunities**. Use the filters, then open a lead to see its facts, sources, risks and questions.
4. Set a status: New, Researching, Contacted, Parked or Rejected. Add your notes. If you reject a lead, say why. The tool then
   marks similar weak leads.
5. Back on **Run**, make the reports. They are saved in the folder `private_reports`.

Other pages show a map, trade figures, policy and funding, tenders, what changed since last week, and which sources work.

## How to read a score

Each lead has two numbers from 0 to 100. The **low** number counts everything we do not know as nothing. The **high** number counts it as
full marks. Leads are ranked by the low number. A wide gap means we know little, not that the lead is good.

- **Main list:** we know who the company is, we read at least one full document, and a source states a commercial reason.
- **Ideas to check first:** one of those is missing. The page says which. Do not act on these yet.
- **Not recommended:** we looked and advise against it, with the reason.

Being on the main list is not advice to do a deal.

Every fact also shows how strong it is:

| Words you see | Meaning |
|---|---|
| Stated | The source says it |
| Inferred | Our own deduction. It counts for half |
| Not verified | Seen only in a search summary, or not confirmed. It counts for little |
| Not checked yet | Nobody has looked. It is never a pass |

## Reading documents with AI (optional, costs money)

Without an API key, the tool still collects documents, loads the facts that were checked by hand, scores and makes reports.
With a key, it can also read new documents for you, in Polish and English.

1. Create a key at <https://platform.claude.com> under API keys. Set a monthly spending limit there too.
2. In the dashboard, open **Settings** and paste the key. It is saved in the file `.env` on your computer. It is never shown in full.
3. Never put the key in a chat, an email or a document.
4. Follow [docs/FIRST_AI_RUN.md](docs/FIRST_AI_RUN.md). It starts with five documents and a small limit.

The tool shows the estimated cost and asks before it spends. A run stops before it can pass USD 5, unless you change the limit.

**The AI step has never been tried on a real document in this project.** We had no key. The tests use replies written by hand. They show how
the tool handles an answer, not how good the answers are.

## The same things as commands

Open PowerShell in the project folder. Type one line at a time.

| Command | What it does |
|---|---|
| `py -m cmm.pipeline scan --pack poland --method rules` | Collect documents. No AI, no cost |
| `py -m cmm.pipeline score` | Load the checked facts and rank the leads |
| `py -m cmm.pipeline leads` | Show the ranking |
| `py -m cmm.pipeline brief --country poland` | Make the briefing and the email version |
| `py -m cmm.pipeline digest` | Make the weekly digest |
| `py -m cmm.pipeline extract --dry-run` | Show what reading with AI would cost |

Before your first command, run this once: `py -m pip install -r requirements.txt`. You need it even if you use `start.bat`, which
installs the parts in a folder of its own. If it fails because your Python is too new, install Python 3.13 and type `py -3.13` instead of `py`.

A command that can cost money says how much and waits until you type `yes`. Only one such run can go at a time.

## Before you send a report

1. Read the file that ends in `_private_checks.md` in `private_reports`. It lists what was left out and what to check. Do not send it.
2. Open every source behind the leads you mention. Compare the quote with the page.
3. Ask someone who reads Polish to check the translated quotes. They were translated by machine.
4. Check insolvency, sanctions and existing trading partners for each company.
5. Only then switch off the "Draft, verify before sending" mark in **Settings**.

Files in `private_reports` stay on your computer. Git ignores that folder.

**Do not send the old files in the `output` folder.** They are from version 1 and rest mostly on search summaries.

## What it can't do

- It sees public documents only. It does not know what companies say in private.
- Some sites do not allow automatic reading. The tool respects that and skips them. **Sources health** shows which.
- Stock-exchange reports are kept for your own reading. We found no written permission to republish them.
- Trade figures show what was imported. They do not show open demand.
- Most scores rest on few facts. Tonnes and prices are often unknown.

## If something goes wrong

| What you see | What to do |
|---|---|
| "Python was not found" | Install Python again and tick **Add python.exe to PATH** |
| The download failed | Check your internet connection and double-click `start.bat` again |
| The page does not open | Look in the black window for the address, such as `http://localhost:8501`, and type it in your browser |
| A source failed | Look at **Sources health**. If it says "blocked", leave it. That is the site's choice |
| "The API key was refused" | Paste the key again in **Settings** |

## Make a safe copy

Your notes, statuses and documents are in one file: `data\cmm.sqlite`. Close the tool and copy that file to keep it safe.

## More detail

- [docs/TECHNICAL.md](docs/TECHNICAL.md): other countries, sources and the deal calculator
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): how the code is built
- [docs/SOURCES_STATUS.md](docs/SOURCES_STATUS.md): each Polish source, tested
- [docs/EVAL.md](docs/EVAL.md): how well documents are read
- [research/](research/): the research behind the plan
