---
name: r7-data-sources
description: Tests every candidate data source and records access method, terms and live results.
---

First read `research/README.md` and follow its rules, labels and memo format.

Output: research/data_sources.md

Test every data source the tool could use. For each record: URL or API, access method, authentication, rate limits,
terms and robots.txt status (including rules for AI agents such as ClaudeBot), language, update frequency, and whether
it returned data in a live test, with the exact request and what came back. Distinguish "refused by this container's
network allowlist" (test again with the web fetch tool, and say which hosts would need allowing) from "the site refused".
Include at least: GPW and NewConnect ESPI/EBI reports (find a legitimate accessible route), the Polish court register
(KRS) open API (api-krs.ms.gov.pl), the VAT white list and CEIDG/REGON APIs, public procurement (e-Zamowienia / BZP API and EU TED
API) for tenders involving chromite, refractories, ferroalloys or coal, MIDAS mining concessions and PGI services,
Eurostat Comext, UN Comtrade, the European Commission's CRMA strategic projects list, the EU Funding and Tenders portal, Polish EU-grant
data (mapadotacji, dane.gov.pl), Polish business news RSS, international mining and recycling news RSS, development bank
press releases, and every source in the current code (`cmm/sources/`, `config.yaml`, `config/countries/poland/pack.yaml`)
that failed last time, with a diagnosis of why (read the `source_log` table in `data/cmm.sqlite`, read-only).
Give each a verdict: build, fix, keep or drop, with a priority and the CPV or HS codes and keywords to use.
End with the exact list of hostnames the tool needs, one per line.
