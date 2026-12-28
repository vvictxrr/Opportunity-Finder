# Data sources: what works, what does not, and what to build

Agent: data source testing. Date: 28 December 2026. Second pass the same day, after more hosts were allowed.

## Summary

- **Build first: TED, BZP, KRS and Comext.** All four are official, free, need no key and returned real data today.
- **ESPI/EBI now has a working automatic route:** the GPW and NewConnect websites. robots.txt allows it and I found no term that bans it. No term grants reuse either. So use it internally, store facts and links, and ask GPW for written confirmation (section 3.1).
- **The 2021-2027 EU grant list is found and works:** 36,496 projects, open licence (CC0). It shows Re Alloys with three grants, and a grant for a mobile sensor sorter aimed at mine heaps.
- **MIDAS and PGI are blocked by a bot wall.** There is a legitimate replacement: the climate ministry publishes monthly concession shapefiles on gov.pl. They list operator, mineral and decision date. They cover exploration licences, not extraction.
- **KRS masks people's names.** It gives roles, but "K\*\*\*\*\*" instead of a surname. Board names must come from company publications.
- **The VAT white list works on its new address** and returns the KRS number.
- **Tender data shows two recurring magnetite buyers.** JSW and PGG each award about PLN 2.5m to 8m at a time, and Węglokoks won every award whose winner I could read. A state institute buys magnesia-chromite bricks every year.
- **Every host the tool needs is now allowed.** `ted.europa.eu` answered with a bot challenge, so take tender text from the TED API instead.
- **One fetcher defect to fix first:** bot-wall pages that answer HTTP 200 are stored as if they were real documents (section 5).

## How to read this memo

**Labels.** `[stated]` the source says it. `[tested]` I made the request today and saw the answer. `[inferred]` I deduced it. `[unverified]` not confirmed.

**Access date** for every link is 28 December 2026. **Evidence level** is an official system or full page, unless marked "search summary only".

**Method.** Each request used the tool's own user agent, checked robots.txt first (including `ClaudeBot`, `Claude-User`, `Claude-SearchBot`, `Claude-Web`, `anthropic-ai`), and left at least 5 seconds between my requests to one host. Other research agents were running at the same time, so I cannot vouch for the combined spacing.

**Refusal types**

| Term | Meaning |
|---|---|
| Not on allowlist | This container's network refused. Says nothing about the site. |
| Site refused | The site answered with a block, a challenge or a robots.txt ban. Do not work around it. |

## 1. Verdicts at a glance

Priority: 1 = build now, 2 = next, 3 = later.

| Source | Live test today | Verdict | Priority |
|---|---|---|---|
| TED search API | Data | **Build** | 1 |
| BZP (e-Zamówienia) API | Data | **Build** | 1 |
| KRS open API | Data | **Build** | 1 |
| Eurostat Comext API | Data | **Build** | 1 |
| Climate ministry concession files (gov.pl) | Data | **Build**, replaces MIDAS | 1 |
| CRMA strategic projects (EC) | Data | **Fix**: read the PDF annexes | 1 |
| ESPI/EBI through www.gpw.pl and newconnect.pl | Data | **Build**, internal use only | 1 |
| ESPI/EBI through espiebi.pap.pl | Robots ban | **Drop** | - |
| VAT white list API | Data | **Build** | 2 |
| UN Comtrade API | Data | **Build** as a cross-check | 2 |
| EIB press releases | Data by sitemap | **Fix** | 2 |
| EBRD news | Data by sitemap | **Fix** | 2 |
| NFOŚiGW, climate and state assets ministry news | Pages load | **Fix** keywords | 2 |
| xyz.pl RSS | Data | **Keep** | 2 |
| Notes from Poland RSS | Data | **Keep** | 3 |
| PAP Biznes RSS | Headlines only | **Drop** once GPW is built | 3 |
| EU Funding and Tenders portal | Data, 132 MB file | **Build**, weekly | 3 |
| EU grant list 2021-2027 (dane.gov.pl) | Data, 41 MB file | **Build**, quarterly | 1 |
| EU grant list 2014-2020 (gov.pl) | Page loads, 59 MB file not opened | Later, for history | 3 |
| mapadotacji | Page loads | **Drop**: adds nothing to the list above | 3 |
| ted.europa.eu (website) | Bot challenge | **Drop** as a fetch target. Links for people only | - |
| REGON (GUS) | Not on allowlist | **Build** if a key is obtained | 3 |
| CEIDG | Not tested | **Drop**: sole traders only | - |
| MIDAS, www.pgi.gov.pl | Site refused | **Drop** | - |
| Rzeczpospolita RSS | HTTP 404 | **Drop** until a valid feed is found | 3 |
| wnp.pl | robots.txt bars Claude agents | **Drop** | - |
| Bankier.pl | HTTP 403 (audit) | **Drop** | - |
| Puls Biznesu (www.pb.pl) | **Untested**: cannot be allowed here | Undecided | - |
| UK Export Finance, US EXIM, SEC EDGAR | Work | **Keep**, off for Poland | 3 |
| Other global sources | See section 4 | Mostly **drop** | - |

## 2. Working APIs, with requests to code from

### 2.1 TED (EU tenders above threshold)

| Item | Detail |
|---|---|
| Endpoint | `POST https://api.ted.europa.eu/v3/notices/search`, JSON body `[tested]` |
| Login | None `[tested]` |
| Robots | None published (404) `[tested]` |
| Limits | 250 notices a page. Page mode is described as reaching 15,000 notices a query; iteration mode has no limit. [Search API docs](https://docs.ted.europa.eu/api/latest/search.html), search summary only `[unverified]`. No requests-per-minute figure found. |
| Terms | The [fair usage policy](https://ted.europa.eu/en/news/fair-usage-policy-on-ted) tells technical users to use the API, not the website. Search summary only. Reuse licence not found. |
| Language, updates | Titles in all EU languages, body in Polish. Newest notice seen: 24 December 2026 `[tested]`. |

```json
{"query": "place-of-performance = POL AND classification-cpv = 14600000 AND publication-date >= 20260101 SORT BY publication-date DESC",
 "fields": ["publication-number","notice-title","description-lot","buyer-name","publication-date","notice-type",
            "classification-cpv","deadline-receipt-tender-date-lot","total-value","total-value-cur","winner-name"],
 "limit": 20, "scope": "ALL", "paginationMode": "ITERATION"}
```

Result: HTTP 200, `totalNoticeCount: 57`, plus `iterationNextToken` for the next page. Sample: `samples/ted_search_cpv_14600000_poland.json`. Trimmed:

```json
{"publication-number": "494958-2026", "notice-type": "can-standard",
 "notice-title": "Polska – Rudy i stopy metali – Dostawy do kopalń JSW S.A. magnetytu w ilości 1 814 t ...",
 "total-value": 2503320, "total-value-cur": ["PLN"], "winner-name": {"pol": ["WĘGLOKOKS S.A."]}}
```

**Traps, all `[tested]`**

- **A wrong full-text query returns zero, not an error.** `FT ~ ("magnetyt" OR "wymurówka")` gives 0. `(FT ~ "magnetyt" OR FT ~ "wymurówka")` gives 21. Write one `FT ~` per term. Add a canary query that must return results.
- **Polish word endings matter.** `FT ~ "ogniotrwałe"` missed the refractory tender. `FT ~ (ogniotrwał*)` found it. Use stems with `*`.
- **A parent CPV code also returns its children.** 14600000 returned mostly 14622000 (steel). Exclude with `AND NOT (classification-cpv = 14622000)`: 122 notices became 32 over a longer period.
- An unknown field name returns HTTP 400 and lists every valid field. Useful for finding names.
- Notice types seen: `cn-standard` = open tender, `can-standard` = award, `pin-*` = advance notice.

**Full notice detail comes from the API** `[tested]`. The website is not needed, and it refused us: its robots.txt returned HTTP 202 with an empty body, a bot challenge. I fetched no page there.

```json
{"query": "publication-number IN (494958-2026 296346-2026)",
 "fields": ["publication-number","notice-type","buyer-name","description-proc","title-lot","estimated-value-proc",
            "tender-value","winner-name","winner-decision-date","contract-conclusion-date","contract-duration-period-lot",
            "deadline-receipt-tender-date-lot","received-submissions-type-val","received-submissions-type-code","document-url-lot"],
 "limit": 20}
```

Sample: `samples/ted_notice_detail_magnetite_refractories.json`. Quantities often sit only in the tender documents on the buyer's own platform, not in the notice.

### 2.2 BZP / e-Zamówienia (Polish tenders below the EU threshold)

| Item | Detail |
|---|---|
| Endpoint | `GET https://ezamowienia.gov.pl/mo-board/api/v1/notice` and `/notice/stats` `[tested]` |
| Login | None. Free and public, no licence needed. The operator asks callers to send a User-Agent. [Integration page](https://ezamowienia.gov.pl/pl/integracja/) `[stated]` |
| Limits | 30 requests a minute per IP since 6 October 2026. **Going over returns HTTP 403**, not 429. Same page `[stated]` |
| Robots | Allowed. The file contains only the text "as". `[tested]` |
| Coverage | National notices only. EU notices are not in this API `[stated]` |
| Updates | Notices from 21 December 2026 were available `[tested]` |

```
GET /mo-board/api/v1/notice?NoticeType=ContractNotice&PublicationDateFrom=2026-12-01T00:00:00
    &PublicationDateTo=2026-12-28T00:00:00&CpvCode=09111000&PageSize=10
```

Result: HTTP 200, 9 notices. Samples: `samples/bzp_notices_cpv_09111000.json`, `samples/bzp_stats_2026-12-21.json`. Trimmed:

```json
{"noticeType": "ContractNotice", "bzpNumber": "2026/BZP 00570037", "publicationDate": "2026-12-01T...",
 "orderObject": "Dostawa węgla typu ekogorszek oraz dostawa pelletu do ZSCKR w Bożkowie",
 "cpvCode": "09111000-0 (Węgiel i paliwa na bazie węgla),09111400-4 (Paliwa drzewne),...",
 "organizationName": "...", "organizationNationalId": "<NIP>", "objectId": "<uuid>", "htmlBody": "<html>..."}
```

**Traps, all `[tested]`**

- **`PageNumber` is ignored.** Pages 1 and 2 were identical. Page with `SearchAfter=<objectId of the last item>`, which worked.
- **`CpvCode` matches digits anywhere.** `146` returned building works coded 45421**146** and similar. Send full 8-digit codes, then filter again locally.
- **Responses are large.** 100 notices came to 4.2 MB, because each carries its full HTML. Use a page size of 10 to 25 and drop `htmlBody` after extraction.
- `htmlBody` holds contact details. Strip them before storage.
- `organizationNationalId` is the buyer's tax number (NIP), so it can join to other registers `[inferred from its format]`.
- One third-party page says the maximum page size falls to 100 on 11 January 2027. Search summary only `[unverified]`.

**Value:** low for metals. Results were mostly school and municipal heating coal. TED is the better source for industrial buyers.

### 2.3 KRS (company register)

| Item | Detail |
|---|---|
| Endpoints | `GET https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/{krs}?rejestr=P&format=json` (current), `/OdpisPelny/` (full history), `/api/Krs/Biuletyn/{date}` and `/api/Krs/BiuletynGodzinowy/{date}?godzinaOd=10&godzinaDo=11` (numbers changed that day or hour) `[tested]` |
| Login | None `[tested]` |
| Limits, terms | Not found |
| Robots | None published (404) `[tested]` |
| Updates | The extract is generated live. Huta Łaziska's last entry was 17 December 2026 `[tested]` |

Sample: `samples/krs_odpis_aktualny_0000067503.json`. Trimmed:

```json
{"odpis": {"naglowekA": {"numerKRS": "0000067503", "dataOstatniegoWpisu": "17.12.2026"},
 "dane": {"dzial1": {"danePodmiotu": {"nazwa": "HUTA ŁAZISKA SPÓŁKA AKCYJNA",
   "identyfikatory": {"regon": "27344380000000", "nip": "6350000469"}},
   "kapital": {"wysokoscKapitaluZakladowego": {"wartosc": "67793193,00", "waluta": "PLN"}}},
  "dzial2": {"reprezentacja": {"sklad": [{"nazwisko": {"nazwiskoICzlon": "K*****"}, "funkcjaWOrganie": "PREZES ZARZĄDU"}]}},
  "dzial3": {"przedmiotDzialalnosci": {"...": "PRODUKCJA SURÓWKI, ŻELAZOSTOPÓW, ŻELIWA I STALI ..."}},
  "dzial6": {"postepowanieUpadlosciowe": ["..."]}}}}
```

- **Names are masked**, as shown above. Roles are readable `[tested]`.
- **You must know the KRS number.** I found no search by name or NIP. The VAT white list can supply it (section 3.2).
- An unknown number returns HTTP 404. A company in the other register part needs `rejestr=S` `[unverified]`.
- The bulletin for 22 December held 5,056 entries, 3,465 of them unique. Numbers have no leading zeros. Remove duplicates, pad to 10 digits, then compare with the watchlist. This is a cheap daily change alert `[tested]`. Sample: `samples/krs_biuletyn_2026-12-22.json`.
- Section 6 shows insolvency history. For Huta Łaziska: insolvency opened in 2007 and an arrangement approved on 12 April 2021. Show this on every lead page `[tested]`.

### 2.4 Eurostat Comext (trade by product and country)

| Item | Detail |
|---|---|
| Endpoint | `GET https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409` `[tested]` |
| Login, robots | None; path allowed `[tested]` |
| Limits | An unfiltered request returns HTTP 413 `EXTRACTION_TOO_BIG_COMEXT` `[tested]` |
| Terms | Reuse allowed for commercial and non-commercial use if the source is named. Some exceptions apply. [Copyright notice](https://ec.europa.eu/eurostat/help/copyright-notice) `[stated]` |
| Updates | Last updated 16 December 2026. For chrome ore, world totals ran to September 2026 and some non-EU partners to October `[tested]` |

```
?format=JSON&lang=EN&freq=A&reporter=PL&partner=WORLD&partner=ZA&product=261000&flow=1
&indicators=QUANTITY_IN_100KG&indicators=VALUE_IN_EUROS&time=2024&time=2025
```

Samples: `samples/comext_chrome_ore_annual.json`, `samples/comext_product_basket_2025.json`.

**How to read the reply.** It is JSON-stat: `value` is a sparse map from one flat index to a number.

```python
def cell(j, **pick):            # pick: partner="ZA", indicators="QUANTITY_IN_100KG", time="2025", ...
    i = 0
    for dim, size in zip(j["id"], j["size"]):
        idx = j["dimension"][dim]["category"]["index"]
        i = i * size + (idx[pick[dim]] if dim in pick else 0)
    return j["value"].get(str(i))   # None = no data, not zero
```

- Quantity is in **100 kg**: divide by 10 for tonnes.
- `flow=1` is import, `flow=2` is export. `freq=M` with `sinceTimePeriod=2026-06` gives months.
- The server sorts products and partners itself. Never rely on request order.

**Poland 2025, whole world** `[tested]`

| HS code | Product | Import, t | Import, EUR m | Export, t |
|---|---|---|---|---|
| 261000 | Chrome ore | 7,135 | 4.2 | 292 |
| 260200 | Manganese ore | 1,220 | 0.9 | 18 |
| 720241 | Ferro-chrome, high carbon | 10,626 | 16.5 | 225 |
| 720249 | Ferro-chrome, low carbon | 1,729 | 3.9 | 65 |
| 720211 | Ferro-manganese, high carbon | 45,802 | 42.0 | 26,350 |
| 720219 | Ferro-manganese, other | 21,303 | 25.4 | 7,811 |
| 720230 | Silico-manganese | 68,688 | 68.9 | 22,273 |
| 720221 | Ferro-silicon | 24,665 | 30.7 | 66,331 |
| 720292 | Ferro-vanadium | 939 | 16.3 | 161 |
| 810411 + 810419 | Unwrought magnesium | 7,933 | 23.9 | 114 |
| 811010 | Unwrought antimony | 53 | 2.6 | 40 |
| 251990 | Magnesia, fused or sintered | 93,261 | 49.0 | 3,544 |
| 270112 | Bituminous coal | 4,778,563 | 560.8 | 3,105,961 |

### 2.5 UN Comtrade

`GET https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=616&period=2024&cmdCode=261000&flowCode=M`

Result: HTTP 200, 9 rows, no key `[tested]`. Partner 0 is the world. Names come back empty, so map country codes yourself. No robots.txt (404). Sample: `samples/comtrade_preview_pl_261000_2024.json`.

- An unfiltered preview returned 500 rows `[tested]`. The [Comtrade wiki](https://comtradewiki.azurewebsites.net/?p=78) says a free key gives 500 calls a day and 100,000 records a call. Search summary only. Redistribution terms not found.
- **The two sources disagree on origin.** For 2024 chrome ore, totals are close: 4,638 t (Comtrade) and 4,699 t (Comext). South Africa is 1,750 t in Comtrade but 479 t in Comext `[tested]`. The likely reason is South African ore arriving through other EU countries `[inferred]`. **Show both, and never quote Comext alone as "origin".**

### 2.6 Concession files (replaces MIDAS)

- **Index:** [gov.pl, year 2026](https://www.gov.pl/web/klimat/rok-20210). Months January to November are listed. Month URLs are irregular (`wrzesien3`, `listopad2`), so follow the links and do not build them.
- **File:** each month has a `shp.zip` of about 0.2 MB. November: [page](https://www.gov.pl/web/klimat/listopad2), [file](https://www.gov.pl/attachment/fb308333-41cc-4433-a962-c22bf4f4b627).
- **Access:** no login; robots.txt allows everything `[tested]`.
- **Format:** UTF-8 DBF tables with shapes. Main fields: `NR_KONC`, `NAZWA_KONC`, `RODZAJ_KON`, `DATA_DECYZ`, `KOPALINA` (mineral), `PRZEDSIEBI` (operator).
- **Content on 30 November 2026** `[tested]`: 27 exploration licences for metals, chemicals and rock; 8 for hard coal and methane; 5 pending applications for polymetallic ores. The applications table names no applicant.
- **Limit:** extraction licences appear only in the PDF maps.
- **Sample:** `samples/gov_pl_koncesje_2026-11-30_subset.zip`.

```json
{"NR_KONC": "1/2021/p", "NAZWA_KONC": "Szklary i Grochowa-Braszowice", "RODZAJ_KON": "poszukiwanie i rozpoznawanie",
 "DATA_DECYZ": "20260303", "KOPALINA": "rudy niklu", "PRZEDSIEBI": "Ferrite Resources Polska Sp. z o.o."}
```

Compare each month with the last one. New rows are leads: "Karolina" (copper and silver, Ostrzeszów Copper) was decided on 25 November 2026.

**MIDAS itself.** `midas.pgi.gov.pl` and `www.pgi.gov.pl` both returned a 212-byte Incapsula challenge page with HTTP 200. **The site refused** `[tested]`. PGI's catalogue lists an official WFS service at `https://cbdgmapa.pgi.gov.pl/arcgis/services/midas/MapServer/WFSServer` ([record](https://metadane.pgi.gov.pl/geonetwork/inspire/api/records/d90161b9-841b-464b-8031-38aa7605d805), search summary only). **Do not test it:** PGI has refused us, so the lead agent asked to leave this host alone.

### 2.7 CRMA strategic projects

- [Selected projects page](https://single-market-economy.ec.europa.eu/sectors/raw-materials/areas-specific-interest/critical-raw-materials/strategic-projects-under-crma/selected-projects_en): 93 projects in the EU and 32 outside `[stated]`. Robots allow it.
- **Diagnosis:** the configured page holds links only. The project names are in PDF annexes, linked as "List of projects". The parser must follow those.
- I read the [9 October 2026 annex](https://single-market-economy.ec.europa.eu/document/download/efabd887-9c12-4a3d-910e-8433c0f63a81_en?filename=C_2026_8051_F1_ANNEX_EN_V3_P1_5091583.PDF) in full. Text: `samples/crma_annex_2026-10-09_extracted.txt`. Four of the 46 projects are in Poland: Retków-Grodziszcze (KGHM), Integrated Recycling Smelter (KGHM), Urban mining (TDM Electronics), and CRM4Defence (Leonardo, with three other countries). The [ministry](https://www.gov.pl/web/climate/four-projects-implemented-in-poland-with-the-status-of-strategic-projects-under-the-second-crma-call-for-proposals) counts six in Poland across both rounds.
- **HTTP 429 on the next PDF.** The March 2025 annex was refused about 5 seconds later. I did not retry. Wait 30 seconds or more between files and cache them for good.
- Press releases also come as JSON: `https://ec.europa.eu/commission/presscorner/api/documents?reference=IP/26/2113&language=en` `[tested]`. Sample: `samples/ec_presscorner_ip_26_2113.json`.

### 2.8 EU Funding and Tenders portal

`https://ec.europa.eu/info/funding-tenders/opportunities/data/referenceData/grantsTenders.json`

HTTP 200, no login, robots allow `[tested]`. It holds 11,364 calls: 261 open and 245 forthcoming. Last changed 23 December 2026.

- **It is one file of 132 MB, and it ignored a request for only the first part.** I downloaded all of it by mistake. Check `Last-Modified` first and fetch weekly at most.
- Open calls worth showing (deadline 2 February 2027): `HORIZON-CL4-2027-01-MAT-PROD-16` "Technologies for innovative processing of raw materials", and `-22` on reducing dependence on critical raw materials. Sample: `samples/eu_funding_tenders_topics_trimmed.json`.
- It lists calls, not winners.

## 3. Sources that need another route

### 3.1 ESPI/EBI company reports

**Verdict: build, for internal use.** This is a permitted route in the sense that nothing found forbids it. It is not a licensed feed.

**Rules checked before testing**

| Rule | Finding |
|---|---|
| robots.txt, both sites | Everything allowed except one old folder. No AI-agent rules `[tested]` |
| Legal notice, [GPW](https://www.gpw.pl/zastrzezenia-prawne) and [NewConnect](https://newconnect.pl/zastrzezenia-prawne) | Only a disclaimer of accuracy and "not investment advice". **Silent on automated access and on reuse** `[tested]` |
| [Market data policy](https://www.gpw.pl/dane-rynkowe) in force since 1 October 2026 | Covers pre- and post-trade data, meaning prices. Passing on even delayed prices from the website needs a licence. Company reports are not mentioned `[stated]` |
| Report pages | The ESPI report I opened ends "Copyright PAP SA - Wszelkie prawa zastrzeżone" (all rights reserved) `[tested]` |

**So the tool should:** drop the share price and change shown beside each report; store title, company, number, date, link and extracted facts; never republish full report text; ask GPW in writing to confirm. Silence is not permission. That is a judgement for the owner, not a legal opinion.

**Report list**, same form on both sites `[tested]`:

```
POST https://www.gpw.pl/ajaxindex.php        (or https://newconnect.pl/ajaxindex.php)
Content-Type: application/x-www-form-urlencoded

action=GPWEspiReportUnion&start=ajaxSearch&page=komunikaty&format=html&lang=PL&letter=&offset=0&limit=50
&categoryRaports[]=ESPI&categoryRaports[]=EBI
&typeRaports[]=RB&typeRaports[]=P&typeRaports[]=Q&typeRaports[]=O&typeRaports[]=R
&search-xs=&searchText=PLJSW0000015&date=
```

- For NewConnect set `page=spolki-komunikaty-spolek`.
- For everything on one day, leave `searchText` empty and set `date=23-12-2026`. GPW filled the 50-item limit; NewConnect returned 47.
- Page with `offset`. An offset of 15 returned the next items.
- **Report text:** `GET https://www.gpw.pl/komunikat?geru_id=502916`. The body is in `div.report-data`.
- Samples: `samples/gpw_espi_list_kghm.html`, `samples/gpw_espi_report_502916_extracted.json`.

```
22-12-2026 13:51:06 | Bieżący | ESPI | 48/2026
KGHM POLSKA MIEDŹ SPÓŁKA AKCYJNA (PLKGHM000017)
Wstępne wyniki produkcyjne i sprzedażowe Grupy KGHM Polska Miedź S.A. za listopad 2026 r.
```

**Traps, all `[tested]`**

- **Leaving out the report-type boxes can give an empty reply** (11 bytes, HTTP 200). With only `ESPI` ticked and no type, every search returned 0. Send all the boxes.
- **Search by ISIN, not by name.** `JASTRZĘBSKA` missed JSW's 2026 ESPI reports and showed only one EBI item for the year. `PLJSW0000015` found them.
- **The search does not look for words inside titles.** `UMOWY` and `kredyt` returned 0. Fetch the day's list and match keywords locally.
- The same report can appear twice under two neighbouring numbers. Remove duplicates by company, number and time.
- Report bodies carry phone numbers, emails and signatories. Strip contact details.
- The official GPW and NewConnect RSS feeds (`/rss_komunikaty`) carry exchange notices only, not company reports.

**Other routes**

| Route | Status today | Use |
|---|---|---|
| `espiebi.pap.pl` | robots.txt: `Disallow: /` for everyone `[tested]` | **Drop.** Site refused. |
| `https://biznes.pap.pl/rss` | HTTP 200, 25 items, 23 of them calendar entries `[tested]` | Not needed now. Sample: `samples/pap_biznes_rss_trimmed.xml` |
| `biznes.pap.pl` articles | Incapsula challenge `[tested]` | Do not follow links |
| Company investor pages, manual inbox | Not tested here; inbox exists | Fallback if GPW objects |

Keywords: `umowa znacząca`, `list intencyjny`, `emisja akcji`, `emisja obligacji`, `podwyższenie kapitału`, `inwestor strategiczny`, `przegląd opcji strategicznych`, `dofinansowanie`, `studium wykonalności`, `koncesja`.

### 3.2 VAT white list

Works `[tested]`. No key. The robots.txt address returns the site's own web page, so no real robots file exists.

```
GET https://wykazpodatnikowvat.mf.gov.pl/api/search/nip/6350000469?date=2026-12-28
```

```json
{"result": {"subject": {"name": "HUTA ŁAZISKA SPÓŁKA AKCYJNA", "nip": "6350000469", "statusVat": "Czynny",
  "regon": "273443800", "krs": "0000067503", "accountNumbers": ["<removed>"]}, "requestId": "..."}}
```

- **It returns the KRS number**, so it joins tenders (NIP) to the court register.
- **Limits:** 100 "search" requests a day, up to 30 companies each through `/api/search/nips/{nips}`. Going over can block access until midnight. [Ministry page](https://www.gov.pl/web/kas/api-wykazu-podatnikow-vat) `[stated]`.
- **Do not store `accountNumbers`** or any partner names. Sample, with accounts removed: `samples/vat_whitelist_nip_6350000469.json`.
- The old host `wl-api.mf.gov.pl` was to be served only until 1 December 2026 `[stated]`.

### 3.3 REGON and CEIDG

Neither was tested. The REGON host was not on the allowlist; the CEIDG host (`dane.biznes.gov.pl`) has since been allowed, but the source is not worth building.

- **REGON (GUS):** a SOAP service. Production needs a key issued by GUS. [GUS page](https://api.stat.gov.pl/Home/RegonApi?lang=en), search summary only. Limits not found. It adds activity codes and local units, which KRS and the VAT list only partly cover.
- **CEIDG:** covers sole traders. I could not find the official limits or key rules. **Skip it:** these are private individuals, and none of the target companies is one `[inferred]`.

### 3.4 Polish EU-grant data

**The 2021-2027 list works** `[tested]`. Dataset 13939, "Lista beneficjentów (projektów) Funduszy Europejskich 2021-2027". Licence CC0 1.0, updated quarterly `[stated]`. No robots.txt (404), no login.

```
GET https://api.dane.gov.pl/1.4/datasets/13939/resources?per_page=10&sort=-data_date
  -> attributes.file_url = https://api.dane.gov.pl/media/resources/20261102/Lista_projektow_FE_2021_2027_01112026.xlsx
```

- One Excel file of 41 MB, as at 1 November 2026: **36,496 projects**. Row 1 is a title, row 2 the headers, data starts at row 3.
- Fields: project name and summary, contract number, beneficiary, fund, programme, total value, EU share, location, start and end dates.
- **No tax number.** Match beneficiaries by name, and expect spelling variants: Re Alloys appears both as a limited company and as a joint-stock company.
- The contractor column is empty in every row. 1,606 rows have no beneficiary name.
- It includes sole traders. Keep only companies and public bodies.
- The address contains the date, so read it from the API each quarter. Never hard-code it.
- Samples: `samples/dane_gov_pl_dataset_13939_resources.json`, `samples/eu_grants_2021_2027_subset.json` (12 rows).

**Relevant projects** (total value / EU grant, PLN million) `[stated]`

| Beneficiary | Project | Value / grant | Ends | Contract |
|---|---|---|---|---|
| Re Alloys | Use of ferro-silicon fines, plus renewable power | 168.1 / 61.6 | Feb 2027 | FENG.01.01-IP.01-001G/23 |
| Re Alloys | Biochar instead of coal and coke in ferro-silicon furnaces | 101.3 / 35.2 | Jun 2027 | FENG.01.01-IP.01-A0SR/24 |
| Re Alloys | Plasma arc to cut power use | 39.7 / 13.2 | Nov 2029 | FENG.01.01-IP.01-A1CU/25 |
| Krakodlew | Ingot moulds for casting FeSiCr | 10.5 / 7.1 | May 2027 | FENG.01.01-IP.01-A0EZ/24 |
| Comex Polska | Mobile X-ray and optical sorter for mine heaps | 8.9 / 5.3 | Mar 2027 | FEMP.01.01-IP.01-0322/23 |
| Comex Polska | Sensor sorting of rare earth ores | 9.5 / 6.7 | Aug 2029 | FENG.01.01-IP.02-0442/25 |
| Łukasiewicz-IMN | Laboratory for recovering critical materials from waste | 67.9 / 47.5 | Jan 2029 | FENG.02.04-IP.04-0003/25 |
| STEF-POL, Rybnik | Loader to dig more colliery heap material | 1.2 / 0.6 | Jun 2025 | FESL.10.03-IP.01-040B/23 |

No project mentions chromite, chrome ore or ferro-chrome by the stems I searched.

**mapadotacji.gov.pl.** Pages load and robots.txt allows them, except `/eksport/`, which I did not touch. The terms are silent on automated access. A project page shows the same facts as the list, so skip it.

**2014-2020 list:** a 59 MB Excel file on the [ministry's page](https://www.gov.pl/web/fundusze-regiony/lista-projektow-realizowanych-z-funduszy-europejskich-2014-2020---30-czerwca-2026-roku). Not downloaded. Also on dane.gov.pl as dataset 1176.

### 3.5 Development banks and ministries

| Source | Why it returned nothing | Fix |
|---|---|---|
| EIB | The press page loads its list by script | Read `https://www.eib.org/en/sitemaps/dynamic/page/media/press/release.xml` (8,459 releases) `[tested]`. Do **not** use its RSS: robots.txt bars it. |
| EBRD | Same. The configured URL now redirects. | Read `https://www.ebrd.com/content/ebrd_dxp/uk.sitemap.news-sitemap.xml` (8,610 entries) `[tested]` |
| NFOŚiGW, both ministries | Never reached before. Pages load now. | Keep URLs, widen keywords |

- For both banks, the date in the sitemap is the last edit, not publication. An EIB item from 2020 shows November 2026. Use the year in the URL and the date on the page.
- Release pages opened normally for both banks. Samples: `samples/eib_press_sitemap_trimmed.xml`, `samples/ebrd_news_sitemap_trimmed.xml`.
- The topic words matched 0 or 1 relevant links on the ministry pages. The state assets page had a story on the EMP electric car plant that was missed. Add `elektromobiln`, `fabryk`, `hut`, `metal`, `stal`.

### 3.6 Polish business news

| Feed | Result today | Note |
|---|---|---|
| `https://xyz.pl/feed/` | 200, 10 items | Allowed. One item was on LG Energy Solution Wrocław. Only 10 items, so poll twice a day. |
| `https://notesfrompoland.com/feed/` | 200, 12 items | Allowed. English. No metals items today. |
| `https://biznes.pap.pl/rss` | 200, 25 items | Headlines only. GPW replaces it (section 3.1) |
| `https://www.rp.pl/rss/ekonomia` | **404** | Robots allow, but the URL is wrong. No valid feed address found. |
| `https://www.wnp.pl/rss/serwis_rss.xml` | Not requested | robots.txt bars ClaudeBot and four other Claude agents. **Site refused.** The best metals news site, so ask for permission. |
| Bankier.pl | Not requested | The audit got 403. Treated as a block. |
| www.pb.pl | **Untested** | Cannot be allowed in this environment |

I did not find republishing terms for these feeds. Store the title, link and date, and quote briefly.

## 4. International sources in the current code

I did not retest these today. The results are from `source_log`, runs 3 and 7 of 12 December 2026, unless noted.

| Source | Result | Verdict |
|---|---|---|
| UK Export Finance (Atom) | 200, 20 items, **retested today** | Keep, low value for Poland |
| US EXIM, SEC EDGAR | Worked | Keep, off for Poland |
| PR Newswire metals feed | Loaded, 20 items, none relevant | Off for Poland |
| Mining.com, Newsfile, GlobeNewswire | robots.txt disallows the feed | **Drop** |
| MiningNews.net, Recycling Today, JSE, US DFC | robots.txt bars Claude agents | **Drop** |
| Mining Weekly | 404 at the configured URL; the config also records a 403 challenge | **Drop** |
| Export Development Canada | Challenge page | **Drop** |
| LSE | Announcements load by script; needs a licensed feed | **Drop** |
| ASX | Commercial use needs written permission | Leave off |
| Business Wire | `feed.businesswire.com` is not on the allowlist (only `www.` is) | Low value, drop |
| TSX, TSX-V, CSE | No company has a `news_url` | Leave off |

**Mining and recycling news is a real gap.** No trade feed that both works and permits Claude agents was confirmed. `mining.com.au` and `miningbusinessafrica.co.za` are allowlisted but **untested**. My batch that included them was stopped by the session's safety check, because it also included sites that had already refused us. I did not retry them. The Commission press JSON and bank sitemaps cover part of the need.

## 5. Changes needed in the code

1. **Detect soft blocks.** Incapsula returns HTTP 200 with a tiny page. None of the markers in `cmm/http.py` match it, so the fetcher would save "Request unsuccessful. Incapsula incident ID..." as a document `[tested against the saved pages]`. Add `_incapsula_resource` and `incapsula incident` to `BLOCK_MARKERS`, and check them on HTTP 200 too. Today only `captcha` and `cf-chl` are checked there.
2. **Support POST.** `PoliteFetcher.get` cannot call TED or the GPW report list. Include the request body in the cache key.
3. **Handle BZP's 403.** It means "too fast". Keep under 30 requests a minute so it never happens.
4. **Stream with a size cap**, so a 132 MB file cannot be loaded by accident. Allow the 41 MB grant list by name.
   Treat a robots.txt reply of HTTP 202 as a refusal.
5. **Handle 429** by stopping that host for the run and honouring `Retry-After`.
6. **Do not follow PAP links.** `rss.py` fetches every matching article. Add a "headline only" option per feed.
7. **Point the CRMA and bank sources** at the annexes and sitemaps above.

## 6. Codes and keywords

**CPV codes.** Descriptions are given only where I saw them in results.

| CPV | Meaning | Where |
|---|---|---|
| 14600000 | Metal ores and alloys | TED |
| 14611000 | Iron ores ("Rudy żelaza"). Used for magnetite | TED |
| 14620000 | Alloys | TED, BZP |
| 14630000 | Slag, ash, iron waste and scrap | TED, BZP |
| 14622000 | Steel: **exclude**, mostly noise | TED |
| 09111000, 09111210, 09113000 | Coal and coal-based fuels, hard coal, coke | TED, BZP |
| 44111000 | Building materials. The refractory tender used this, so combine with `ogniotrwał*` | TED |
| 90533000, 90512000 | Used on mining-waste handling contracts | TED |

I found **no** public purchase of chrome ore or ferroalloys in Poland on TED since January 2024. I searched the full text with stems for `chromit`, `żelazostop`, `żelazochrom`, `żelazokrzem` and `żelazomangan`: 12 notices, and none was for either product, judging by title. The only relevant ones were the magnesia-chromite brick tenders. That fits private buyers who need not tender in public `[inferred]`. For those, trade data and company sources matter more.

**Second-pass tender search** `[tested]`. TED, Poland, notices since 1 January 2025:

| Term | Notices | Relevant |
|---|---|---|
| `chromit*`, `chromitow*`, `magnezytow*` | 4 each | The Łukasiewicz bricks only |
| `ruda chromu`, `piasek chromitowy`, `żelazostop*`, `żelazochrom*`, `żelazokrzem*`, `żelazomangan*`, `krzemomangan*`, `żelazowanad*`, `pięciotlenek wanadu`, `magnez metaliczny`, `stop magnezu` | 0 | None |
| `antymon*` | 12 | None: "antymonopolowy" (antitrust). Exclude `antymonopol*` |
| `wanad*` | 9 | None by title: solar and metering works |
| `ogniotrwał*` (since June 2026) | 11 | The bricks only. The rest are mostly furniture |
| `magnetyt*` | 11 | JSW and PGG |

BZP contract notices for 2026 under 14600000, 14610000, 14611000 and 14720000: none. 14620000 gave two, both laboratory or technical supplies. 14630000 gave three road-repair tenders.

**HS codes:** the table in 2.4, plus 261710, 282530, 720293, 811221, 281910, 284130, 270400, 251910, 681591, 690210, 690220, 690290, 261900, 262099, 854912, 854919. All were accepted by the API.

**Polish stems:** `chromit*`, `ogniotrwał*`, `magnezyt*`, `magnetyt*`, `żelazostop*`, `żużel`, `odpadów wydobywczych`, `hałd*`, `poflotacyjn*`, `koks*`, `antymon*`, `wanad*`. Avoid `magnez*` alone: it returned 414 notices, and the latest were mostly medical, chemical and fertiliser tenders.

## So what for the group

These came up while testing. They are pointers for the lead agent, not finished opportunities. All are from TED or the EU grant list `[stated]`, except where marked.

| Lead | Evidence | Fit |
|---|---|---|
| **JSW buys magnetite every year** (Jastrzębska Spółka Węglowa) | **Latest:** 1,814 t over 12 months, 1 bid, contract 1 July 2026 with Węglokoks, PLN 2,503,320 against an estimate of 2,492,436, about PLN 1,380 a tonne ([494958-2026](https://ted.europa.eu/en/notice/-/detail/494958-2026)). **Before:** 2,016 t, 1 bid, contract 24 February 2025 with Węglokoks, PLN 2,846,592 ([154936-2025](https://ted.europa.eu/en/notice/-/detail/154936-2025)). **Next:** advance notice of 2 December 2026 plans a contract from 11 January 2027 to 11 January 2028 ([836655-2026](https://ted.europa.eu/en/notice/-/detail/836655-2026)). | Trading arm. **Watch `efo.jsw.pl` and TED from now.** Last year's advance notice planned a 30 December start, but the tender came four months later, so dates slip `[inferred]`. Single bids suggest room for a second supplier `[inferred]`. Magnetite is not in the group's listed commodities. |
| **PGG buys magnetite too, in larger lots** (Polska Grupa Górnicza) | Heavy-medium magnetite, group 131-1. PLN 7,430,820, 1 bid, contract 21 August 2025 for 12 months ([550421-2025](https://ted.europa.eu/en/notice/-/detail/550421-2025)). PLN 7,974,175 in the previous award ([185173-2024](https://ted.europa.eu/en/notice/-/detail/185173-2024)). Both to Węglokoks. Tonnage is only in the tender documents. | Listed again in PGG's yearly advance notice of 24 April 2026 ([282103-2026](https://ted.europa.eu/en/notice/-/detail/282103-2026)). The contract term has run out and I found no new tender, so one may be due `[inferred]`. |
| **Łukasiewicz Institute of Non-Ferrous Metals buys magnesia-chromite bricks** | Shaped, fired bricks for rotary furnaces that make lead alloys. Winner every time: Hutnicze Przedsiębiorstwo Remontowe Sp. z o.o. **2024:** PLN 2,820,791, 3 bids, contract 11 June ([445572-2024](https://ted.europa.eu/en/notice/-/detail/445572-2024)). **2025:** PLN 2,760,239, 2 bids, 15 September ([691681-2025](https://ted.europa.eu/en/notice/-/detail/691681-2025)). **2026:** PLN 1,613,617, 1 bid, tender closed 6 November, contract 23 November, 10 weeks; this lot also includes concrete and fireclay products ([892263-2026](https://ted.europa.eu/en/notice/-/detail/892263-2026)). Quantity: not in the notices, only in annex 2 of the tender documents on platformazakupowa.pl. | Rare documentary proof of chromite use in Poland. Small, and finished bricks rather than ore. Now awarded, so the next chance is probably 2027 `[inferred]`. The supplier's brick source is worth asking about. |
| **PGG pays for mining-waste processing** (Polska Grupa Górnicza) | PLN 37.2m ([869229-2026](https://ted.europa.eu/en/notice/-/detail/869229-2026)) and PLN 29.1m ([681383-2026](https://ted.europa.eu/en/notice/-/detail/681383-2026)). | Possible angle for sensor sorting, through the contractors Maczki-Bór. Technical fit unproven. |
| **Re Alloys, Poland's ferro-silicon maker** | Three EU-backed projects worth PLN 309m in total (section 3.4). One replaces coal and coke fully with biochar. | Buyer or partner for reductants, and a check on coal sales to it. |
| **A sensor sorter for Polish mine heaps is already funded** | Comex Polska, PLN 5.3m grant, ends March 2027 (section 3.4) | Direct competitor or partner for the group's sensor sorting. |
| **Chrome ore imports are small** | About 7,100 t and EUR 4.2m in 2025 (Comext) | Ferroalloys, magnesia and coal are far larger flows than chrome ore. |

## Open questions and gaps

- **ESPI/EBI:** GPW's terms are silent on automated reuse. Written confirmation from GPW is the main open step.
- **Tender documents:** tonnages and specifications sit on `efo.jsw.pl`, PGG's site and platformazakupowa.pl. Not tested.
- **Sites that refused us:** espiebi.pap.pl, biznes.pap.pl (articles), midas.pgi.gov.pl, www.pgi.gov.pl, www.wnp.pl, ted.europa.eu (website only; the API works). From earlier records: Bankier, Mining.com, Newsfile, GlobeNewswire, MiningNews.net, Recycling Today, JSE, US DFC, EDC.
- **Not found:** rate limits for KRS, TED, GPW and dane.gov.pl; a valid Rzeczpospolita feed; official limits for CEIDG and REGON.
- **Not checked:** BZP notice types other than contract notices; whether the Commission site allows several PDFs in a row if spaced further apart.
- Search summaries are weaker evidence. Open the source before relying on any item marked that way.

## 7. Hostnames

Changes from the first pass:

| Host | Change |
|---|---|
| `www.gpw.pl`, `newconnect.pl`, `api.dane.gov.pl`, `wykazpodatnikowvat.mf.gov.pl` | Tested, work, kept |
| `ted.europa.eu` | Removed: bot challenge. Use `api.ted.europa.eu` |
| `cbdgmapa.pgi.gov.pl` | Removed: PGI refused us |
| `mapadotacji.gov.pl` | Removed: adds nothing |
| `biznes.pap.pl` | Removed: GPW replaces its headlines |

Optional later: `wyszukiwarkaregon.stat.gov.pl` (needs a key), and buyers' tender platforms once their rules are checked.

The list includes `api.anthropic.com` for the AI step, which I did not test.

```
api-krs.ms.gov.pl
api.anthropic.com
api.dane.gov.pl
api.ted.europa.eu
comtradeapi.un.org
ec.europa.eu
ezamowienia.gov.pl
newconnect.pl
notesfrompoland.com
single-market-economy.ec.europa.eu
www.ebrd.com
www.eib.org
www.gov.pl
www.gpw.pl
wykazpodatnikowvat.mf.gov.pl
xyz.pl
```
