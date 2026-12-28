# Poland: who buys our materials, and how big is the market

Agent: Poland demand agent. Date: 28 December 2026. All links accessed 28 December 2026.

Data file: `research/trade_data_poland.csv`. Script to rebuild it: `research/scripts/pull_trade_data.py`.

## Summary

- **Chrome ore: small but largely South African.** Poland imported 7,464 t in 2025 (USD 4.9m). By country of origin, 68% was South African. Eurostat shows only 1%, because it records the country the goods were sent from (Germany, the Netherlands).
- **This is a specialty market.** The average price (EUR 587/t in 2025) points to foundry, refractory and chemical grades, not bulk ore for ferrochrome `[inferred]`.
- **Ferroalloys are the largest non-coal pool.** Imports were 194,268 t and EUR 276m in 2025. South Africa's share by origin is 0.6% by weight, and falling.
- **Coking coal imports are shrinking and none was recorded as South African.** 1.26 Mt in 2025, down from 3.12 Mt in 2021. South African thermal-type coal fell from 3.4 Mt (2022) to 0.08 Mt (2025).
- **Manganese ore has almost no Polish market.** The 151,342 t of 2021 was mostly re-exported to Slovakia. 2025 imports were 1,220 t.
- **Vanadium oxide has no market** (under 1 t a year). Ferrovanadium does: 939 t, EUR 16.4m in 2025.
- **Antimony** is mainly oxide: 1,247 t, EUR 24.2m. **Magnesium:** 10,229 t, EUR 33.7m, mostly Chinese.
- **An unlisted flow:** Poland buys about 420 t a year of South African sodium dichromate, a chromium chemical.
- **Buyer status has moved.** ArcelorMittal's furnace no. 3 is reported restarted. Huta Częstochowa has state owners. Metalodlew (Kraków) is bankrupt. Re Alloys has just become a joint-stock company.
- **Weakest point:** apart from two foundries, no public document ties a named Polish company to purchases of these ores.

## How to read this memo

Labels: `[stated]` the source says it. `[inferred]` my deduction. `[unverified]` weak or old source. Evidence levels: **register** (KRS court register), **official data**, **full document**, **news article** (page read), **search summary** (I saw only a search result, not the page).

Sources used many times:

- **Comext** = Eurostat dataset DS-045409, reporter Poland, annual. Example: [HS 2610](https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409?format=JSON&freq=A&reporter=PL&product=2610&flow=1&flow=2&indicators=VALUE_IN_EUROS&indicators=QUANTITY_IN_100KG&sinceTimePeriod=2021). Change `product=` for other codes. Official data.
- **Comtrade** = UN Comtrade public API, reporter 616. Example: [HS 2610, 2025](https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=616&period=2025&cmdCode=2610&flowCode=M). Official data.
- Every figure in the trade tables is `[stated]`, official data, unless marked. The exact link for each number is in the CSV column `source_url`. Shares and unit values are my arithmetic. The 2008-2020, January-October 2026 and other-country figures are not in the CSV. They come from the same two services with a different period (`freq=M` for months) or reporter.

## Findings, part 2 first: market size

### 1. Two official sources, two different meanings of "origin"

| | Eurostat Comext | UN Comtrade (Poland) |
|---|---|---|
| Partner for goods from other EU states | Member state the goods were sent from | Country of origin |
| Partner for goods from outside the EU | Country of origin | Country of origin |
| Currency | EUR | USD |
| Best use | Who ships to Poland, 8-digit codes, exports | How much is really South African |

- Eurostat's own method note says the partner is "the country of origin for extra-EU imports and the country of consignment for intra-EU imports". `[stated]` ([Eurostat metadata](https://ec.europa.eu/eurostat/cache/metadata/en/ext_go_detail_sims.htm), full document)
- Comtrade's note for Poland 2025 says `"importPartnerCountry":"Origin"`. `[stated]` ([Comtrade metadata](https://comtradeapi.un.org/public/v1/getMetadata/C/A/HS?reporterCode=616&period=2025), official data)
- World totals match closely for most codes. Chrome ore 2025 is 7,135 t in Comext and 7,464 t in Comtrade. `[stated]` Different revision dates probably explain small gaps `[inferred]`.
- **One large mismatch I cannot explain:** antimony (8110) in 2021 is 57 t in Comext and 7,971 t in Comtrade. Of the latter, 7,889 t is "Czechia" at USD 369/t. That is far below any antimony price, so it is probably a misclassification `[inferred]`. Do not use it.
- **Transit still hides things.** Eurostat warns that trade records "may be missing" for goods passing straight through a member state. The Netherlands is the hub for chrome ore. It imported 96,997 t in 2025, of which 93,194 t from South Africa. Germany imported 117,924 t, of which 56,368 t came from the Netherlands. `[stated]` (Comext, reporters NL and DE)
- Even in Comtrade, 889 t of 2025 chrome ore is given a "Netherlands" origin. The Netherlands is not known to me as a chromite miner, so the true South African share is probably above 68% `[inferred]`.

### 2. Chrome ore (HS 2610)

| Year | Imports t | EUR m | EUR/t | South African origin t (Comtrade) | Share |
|---|---|---|---|---|---|
| 2021 | 9,265 | 3.15 | 340 | 3,316 | 35% |
| 2022 | 12,957 | 5.89 | 455 | 8,648 | 67% |
| 2023 | 11,308 | 5.68 | 503 | 6,494 | 58% |
| 2024 | 4,699 | 2.61 | 555 | 1,750 | 38% |
| 2025 | 7,135 | 4.19 | 587 | 5,062 | 68% |

Tonnes and euros: Comext. South African origin and share: Comtrade (share of its own world total).

- **Shipped from (2025, Comext):** Germany 3,867 t, Netherlands 1,690, Pakistan 583, Czechia 477, Italy 210, Türkiye 144, South Africa direct 100.
- **Origin (2025, Comtrade):** South Africa 5,062 t (USD 3.2m, USD 635/t), Netherlands 889, Pakistan 583, Czechia 477, Italy 210, Türkiye 144.
- **2026, January to October:** 6,919 t at EUR 540/t, against 5,590 t a year earlier (+24%). South Africa direct rose to 400 t.
- **Price check.** Dutch imports direct from South Africa averaged EUR 374/t in 2025. Poland pays over EUR 200/t more on average. The gap covers grade, drying, sizing, bagging, freight and trader margin `[inferred]`. It is not all margin.
- **The market used to look much bigger.** Imports were 33,063 t in 2018 and 10,996 t in 2019 (Comext). But about 16,500 t a year of the earlier total was "Czech" material at about USD 54/t, far too cheap for normal chromite `[inferred]`. South African tonnage was 6,058 t in 2015, 10,869 t in 2018 and 6,786 t in 2019 (Comtrade). So the South African niche shrank less than the headline.
- Poland re-exported 2,115 t in 2024, of which 1,591 t to Russia. This fell to 292 t in total in 2025.
- **Official forecast missed.** The draft raw materials policy expected about 35 kt of chromite use in 2025, driven by "produkcji związków chromu" (production of chromium compounds). Actual imports were about 7 kt. `[stated]` for the forecast ([draft policy, April 2021](https://www.gov.pl/attachment/8f398813-1925-4f4e-a4fa-96d2926e76be), full document)

**Probable users `[inferred]`:** steel foundries (chromite sand), then refractory makers. Chemical use is possible but looks small now. Tonnage per buyer: not found.

### 3. Chromium chemicals (added because of what the data showed)

| Sodium dichromate (284130) | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|
| Imports t (Comtrade) | 918 | 397 | 666 | 381 | 498 |
| of which South Africa t | 420 | 252 | 420 | 332 | 420 |
| South Africa USD/t | 1,100 | 1,922 | 1,400 | 1,358 | 1,435 |

- South Africa supplied 84% in 2025. Poland also exported 527 t in 2025, 517 t of it to Italy (Comext). Exports were almost nil until 2022.
- An importer of dichromate is less likely to be making it from ore. This suggests Poland no longer makes much sodium dichromate `[inferred]`.
- Chromium trioxide (281910): 470 t, EUR 1.6m in 2025. No South African origin in the top suppliers.
- Sodium dichromate is a hazardous substance under tight EU chemicals control. Take legal advice before any trade `[unverified]`: I did not check the current rules.

### 4. Manganese ore (HS 2602)

| Year | Imports t | EUR/t | From South Africa t (Comext) | Exports t |
|---|---|---|---|---|
| 2021 | 151,342 | 173 | 91,700 | 139,233 |
| 2022 | 68,662 | 234 | 45,869 | 61,644 |
| 2023 | 3,781 | 841 | 0 | 11,882 |
| 2024 | 1,930 | 834 | 0 | 2 |
| 2025 | 1,220 | 709 | 0 | 18 |

- 2021 exports went almost entirely to Slovakia (138,861 t). So Poland was a port and rail route to a Slovak user, probably the ferroalloy plant there `[inferred]`.
- What is left costs EUR 700-840/t. That is a ground or high-grade product for chemicals, batteries, glass or welding `[inferred]`.

### 5. Ferroalloys (HS 7202)

| Year | Imports t | EUR m | EUR/t | South African origin t (Comtrade) |
|---|---|---|---|---|
| 2021 | 259,549 | 375 | 1,445 | 5,614 |
| 2022 | 344,445 | 614 | 1,784 | 4,541 |
| 2023 | 346,682 | 439 | 1,266 | 2,754 |
| 2024 | 178,938 | 270 | 1,509 | 1,966 |
| 2025 | 194,268 | 276 | 1,419 | 1,121 |

6-digit split, import tonnes (Comext), with 2025 value, price and South African origin (Comtrade):

| Product | 2021 | 2022 | 2023 | 2024 | 2025 | 2025 EUR m | EUR/t | Main 2025 senders (t) | SA origin 2025 t |
|---|---|---|---|---|---|---|---|---|---|
| Ferromanganese, high carbon 720211 | 34,942 | 23,895 | 33,266 | 57,305 | 45,802 | 42.0 | 917 | Norway 30,910; India 5,249 | 867 (1.9%) |
| Ferromanganese, other 720219 | 31,388 | 19,121 | 25,083 | 23,188 | 21,303 | 25.4 | 1,193 | Norway 19,153 | 0 |
| Ferrosilicon over 55% Si 720221 | 42,633 | 43,873 | 30,220 | 26,004 | 24,665 | 30.7 | 1,244 | by origin: Norway 6,439; Egypt 4,648 | 49 |
| Ferrosilicon, other 720229 | 5,351 | 4,683 | 6,247 | 6,450 | 4,865 | 11.2 | 2,294 | see CSV | not pulled |
| Silicomanganese 720230 | 103,212 | 207,080 | 219,831 | 41,757 | 68,688 | 68.9 | 1,003 | Ukraine 24,124; Norway 23,155 | 99 |
| **Ferrochrome over 4% C 720241** | 19,793 | 21,215 | 16,101 | 7,315 | 10,626 | 16.5 | 1,551 | India 2,787; Netherlands 2,782 | 25 (0.2%) |
| Ferrochrome, low carbon 720249 | 3,126 | 2,349 | 2,114 | 1,427 | 1,729 | 3.9 | 2,254 | mostly Netherlands | 4 |
| **Ferrovanadium 720292** | 767 | 642 | 792 | 838 | 939 | 16.4 | 17,414 | Czechia 366; Netherlands 262; Germany 135 | 77 (8%) |

Also in 2025: ferromolybdenum 883 t (EUR 26.9m), ferrotitanium 1,803 t, ferroniobium 376 t (EUR 10.2m), ferronickel 1,777 t. All other 7202 codes are in the CSV.

- **South African ferrochrome has gone.** By origin it was 1,950 t (10%) in 2021, 405 t in 2022, nil in 2023 and 25 t in 2025. India, Sweden, Oman and Türkiye now lead. Zimbabwe supplied 831 t in 2025.
- **South African ferrovanadium is falling:** 127, 181, 183, 138 and 77 t for 2021-2025. Its 2022 share was 28%. Czech-origin material rose to 530 t.
- **Trading distorts silicomanganese.** Imports from Ukraine were 190,435 t in 2023, but Poland exported 161,774 t that year, 87,638 t of it to the Netherlands. Net imports in 2025 were about 46,400 t.
- **Poland is a net exporter of ferrosilicon** (66,331 t out in 2025), probably from Re Alloys `[inferred]`.
- **Poland exports ferrosilicochrome:** 6,921 t in 2025 (EUR 16.1m), 13,034 t in 2023, nearly all to Germany. It imported 2,751 t in 2025 at only EUR 316/t. The exporter must have a chromium source. That may be ore, ferrochrome or slag `[inferred]`.
- **2026, January to October:** high-carbon ferrochrome 4,117 t (9,907 t a year earlier). Silicomanganese 47,491 t (61,302 t).
- **EU ferroalloy safeguard.** Country quotas apply to ferromanganese, ferrosilicon, silicomanganese and ferrosilicomagnesium from 18 November 2025 to 17 November 2028. I saw no mention of ferrochrome. `[unverified]`, search summary only ([GMK Center](https://gmk.center/en/news/eu-introduces-quotas-to-restrict-imports-of-ferroalloys/), [Argus](https://www.argusmedia.com/en/news-and-insights/latest-market-news/2755991-eu-ferro-alloy-safeguards-take-effect)). Read the regulation before quoting South African manganese alloys.

**Probable users `[inferred]`:** ArcelorMittal, CMC, Celsa, Cognor and Huta Częstochowa for manganese and silicon alloys. Ferrochrome, ferrovanadium and ferromolybdenum go mainly to special steel (Cognor's HSJ), plate (Huta Częstochowa) and steel foundries. CMC and Celsa may also use ferrovanadium in reinforcing bar.

### 6. Coal (HS 2701)

| Year | All coal Mt | EUR m | Coking coal t (27011210) | EUR/t | SA origin, all coal, t (Comtrade) |
|---|---|---|---|---|---|
| 2021 | 12.49 | 1,254 | 3,122,704 | 165 | 0 |
| 2022 | 20.19 | 5,493 | 3,010,117 | 343 | 3,373,196 |
| 2023 | 16.99 | 3,325 | 2,164,984 | 274 | 1,390,084 |
| 2024 | 8.18 | 1,168 | 1,930,820 | 224 | 138,078 |
| 2025 | 7.53 | 860 | 1,259,820 | 158 | 77,302 |

- **Coding trap.** HS 270112 is all bituminous coal, not coking coal: 4.78 Mt in 2025. True coking coal is the 8-digit EU code 27011210. Comtrade has no such split.
- **Coking coal senders 2025:** US 566,551 t, Australia 165,520, Kazakhstan 157,608, Canada 132,849, Mozambique 119,440, Czechia 117,851. South Africa nil in all five years (Comext).
- **Poland exports more coking coal than it imports:** 2.76 Mt out in 2025, mainly to Czechia and Austria. The seller is almost certainly JSW `[inferred]`. Poland also exported 5.65 Mt of coke (EUR 1,511m).
- 2026, January to October: coking coal imports 788,632 t at EUR 180/t, against 963,014 t at EUR 157/t. Australia and Mozambique lead.
- South Africa's 2022-23 tonnage replaced Russian coal after the ban `[inferred]`. It was a one-off.

**Probable users `[inferred]`:** ArcelorMittal's Zdzieszowice coke plant, then merchant coke plants.

### 7. Antimony (HS 8110 and oxide 282580)

| | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|
| Metal and articles 8110, t | 57 | 194 | 40 | 89 | 62 |
| EUR m | 0.50 | 1.36 | 0.58 | 1.72 | 2.77 |
| Unwrought metal 811010, EUR/t | 8,528 | 12,098 | 12,203 | 19,363 | 48,711 |
| Oxides 282580, t | 1,251 | 1,231 | 1,354 | 2,311 | 1,247 |
| EUR m | 9.0 | 14.0 | 14.2 | 16.7 | 24.2 |

- Oxide is the real market. By origin in 2025: France 728 t, Belgium 279, Italy 83, Spain 60, South Korea 51.
- **Belgian and French oxide differ widely in price:** about USD 45,600/t against USD 7,350/t. The French flow is probably a lower-antimony product, not pure trioxide `[inferred]`.
- Metal origins in 2025: Thailand 19 t, Türkiye 15, Bolivia 11. South Africa nil in every year. Antimony ore imports: nil.
- Metal price eased to about EUR 25,200/t in January-October 2026 (30 t).
- The draft policy says oxide goes mainly to PET plastic production, and metal to bearing alloys. `[stated]` ([draft policy](https://www.gov.pl/attachment/8f398813-1925-4f4e-a4fa-96d2926e76be), full document). Named buyers: not found.

### 8. Magnesium (HS 8104)

| | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|
| Imports t | 9,633 | 8,780 | 9,711 | 11,341 | 10,229 |
| EUR m | 26.2 | 52.2 | 40.7 | 40.9 | 33.7 |
| EUR/t | 2,717 | 5,950 | 4,193 | 3,603 | 3,296 |

- 2025 split: alloy ingot 7,014 t (EUR 3,114/t), pure ingot 919 t (EUR 2,289/t), granules and powder 1,972 t.
- 2025 senders: China 6,557 t, Hungary 1,813, Slovakia 623, Netherlands 596. South Africa nil in every year.
- 2026, January to October: 7,349 t against 8,868 t.
- **Probable users `[inferred]`:** alloy ingot to die casters, pure ingot to aluminium alloy makers, granules to steel desulphurisation. Company names: not confirmed.

### 9. Vanadium oxide and other codes

- **Vanadium oxides and hydroxides (282530):** 0.05 to 0.24 t a year. Laboratory amounts only. No South African origin.
- Zincates and vanadates (28419030): about 51 t in 2025, mixed products. Vanadium metal (81129291): about nil, apart from 22 t in 2023.
- HS 8112 (chromium metal and other minor metals): 206 t in 2025. Chromium metal is 101 t, EUR 1.31m.
- **Manganese metal (8111):** 3,562 t, EUR 9.3m. **Manganese dioxide (282010):** 5,560 t, EUR 12.4m, from Spain and Greece mainly.

### 10. Checks I ran

| Check | Result |
|---|---|
| Comext partners add up to the world total, all codes, years, both flows | Pass (tolerance 0.1%) |
| Comext EU plus non-EU equals world | Pass, no exceptions |
| 6-digit codes add up to 7202, 8104, 8110 | Pass |
| 6-digit codes add up to 2701 | 0.2 to 0.5% short: briquettes (270120) were not pulled `[inferred]` |
| Comtrade partners add up to the world total | Pass for the codes I listed |
| Comext quantity (100 kg) divided by 10 equals Comtrade tonnes | Pass: manganese ore 2021 is 151,341.533 t in both |
| Prices are plausible | Pass, except antimony 2021 in Comtrade |
| Missing weights | Comtrade gives none for 2701 in 2023 and 8104 in 2024 (world rows). Left blank, not filled |

**Do not add Comext and Comtrade rows together.** The `description` column starts with the source name.

## Findings, part 1: buyers

### 11. Steelworks

| Company and site | Capacity and products | Status, December 2026 | Buys, suppliers | Evidence |
|---|---|---|---|---|
| **ArcelorMittal Poland**, Dąbrowa Górnicza, Zdzieszowice | Only blast-furnace steel in Poland. Coke at Zdzieszowice | Active. Furnace 3 stopped September 2025. The ministry reported PLN 60m of restart work in April 2026. Restart reported around May 2026. Chorzów mill (Huta Królewska) closing or closed | Coking coal, manganese and silicon alloys `[inferred]`. JSW coal contract for 2026, PLN 2.1bn `[unverified]` | [KRS](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000115891?rejestr=P&format=json), register: no insolvency. [Ministry](https://www.gov.pl/web/aktywa-panstwowe/wizyta-w-hucie-katowice--50-lat-produkcji-i-rozmowy-o-przyszlosci-polskiego-hutnictwa), page read. [Restart](https://gmk.center/en/news/arcelormittal-poland-has-restarted-blast-furnace-no-3-in-dabrowa-gornicza/), JSW contract: search summary |
| **ArcelorMittal Warszawa** | Electric furnace, 0.75 Mt/y `[unverified]` | Active, investing PLN 44m (2025) | Ferroalloys `[inferred]` | [xyz.pl](https://xyz.pl/branza-stalowa-liczy-na-odbicie-gigant-chce-zwiekszyc-produkcje-w-polsce/), news article. Capacity: search summary |
| **CMC Poland**, Zawiercie | Electric furnace, about 1.7 Mt/y `[unverified]`. Rebar, merchant bar | Active. No insolvency entry | Manganese, silicon and vanadium alloys `[inferred]` | [KRS](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000443829?rejestr=P&format=json), register. Capacity: [GMK](https://gmk.center/en/news/poland-reduced-steel-production-by-25-y-y-in-november/), search summary |
| **Celsa Huta Ostrowiec** | Electric furnace, 0.9 Mt/y `[unverified]` | Active. Sale explored in 2025; search reported paused in January 2026 `[unverified]` | As CMC `[inferred]` | [KRS](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000123124?rejestr=P&format=json), register: no insolvency. [Sale](https://gmk.center/en/news/celsa-considers-selling-polish-plant-huta-ostrowiec/), search summary |
| **Cognor**: Gliwice; HSJ Stalowa Wola | Gliwice about 530 kt/y; HSJ about 300 kt/y, armour and special steel `[unverified]` | Active, new Siemianowice mill. Q2 2026 net profit PLN 6.4m after seven loss quarters. Loan covenant breaches reported `[unverified]` | **Best fit for ferrochrome, ferrovanadium, ferromolybdenum `[inferred]`** | [KRS](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000211496?rejestr=P&format=json), register: no insolvency. [xyz.pl](https://xyz.pl/polski-przemysl-stalowy-odzywa-nowe-regulacje-ue-przynosza-milionowe-oszczednosci/), news article. Capacity: search summary |
| **Huta Częstochowa** | Steel shop 700 kt/y, plate mill 1.5 Mt/y. Armour plate | Restarted. Owners Węglokoks 50.1%, Military Property Agency 49.9%. 1,382 staff | Holds a PLN 100m state loan for working capital, including "zakup surowców" (raw material purchases). Manganese, chromium, vanadium alloys `[inferred]` | [xyz.pl](https://xyz.pl/dzieje-sie/weglokoks-i-agencja-mienia-wojskowego-wlascicielami-huty-czestochowa-3757), 18 May 2026, news article. KRS number: not found |
| **Węglokoks group**: Huta Łabędy, Batory plate mill | Rolling and processing | Łabędy asked the competition office to approve buying Ferrum Pipes | No evidence that they melt steel, so probably not ferroalloy buyers `[inferred]` | [wnp.pl](https://www.wnp.pl/przemysl/huta-labedy-coraz-blizej-przejecia-producenta-rur-wlasnie-wplynal-wniosek,1131114.html), news article |
| **Alchemia** | Pipes, forgings | Rurexpol pipe plant closed. Status of the Huta Batory melt shop: not found | Not found | [GMK](https://gmk.center/en/news/czestochowa-based-pipe-producer-rurexpol-has-finally-suspended-production/), search summary |

Market setting: Poland made 7.2 Mt of crude steel in 2025, using 68% of capacity. New EU steel quotas and a 50% duty started in July 2026. `[stated]` ([xyz.pl](https://xyz.pl/polski-przemysl-stalowy-odzywa-nowe-regulacje-ue-przynosza-milionowe-oszczednosci/), news article)

### 12. Foundries (chromite sand)

| Company and site | Status | Evidence of use |
|---|---|---|
| **Huta Małapanew**, Ozimek. Steel castings | Active. Sole owner RSJ Fundacja Rodzinna. 2025 accounts filed June 2026 | **Confirmed chromite sand user.** A 2024 paper tested 16 batches from two unnamed suppliers over six months, because of surface defects on castings. `[stated]` ([paper](https://czasopisma.pan.pl/Content/133698), search summary; [KRS](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000000733?rejestr=P&format=json), register) |
| **Specodlew**, Skawina. Steel castings | Active. State institute Łukasiewicz is a shareholder. 2025 accounts filed June 2026 | **Bought by tender in 2020-21.** Spec: AFS 45/50, at least 46% Cr2O3, at most 1% SiO2. `[stated]` ([tender](https://specodlew.pl/wp-content/uploads/2021/06/ZAPYTANIE_OFERTOWE_piasek_chromitowy_52.pdf), search summary; [KRS](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000153058?rejestr=P&format=json), register) |
| **PGO**, Katowice. Pioma foundry, Piotrków | Active | Chromite use `[inferred]` from heavy castings ([KRS](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000305325?rejestr=P&format=json), register) |
| **Odlewnie Polskie**, Starachowice. Iron castings | Active. The 2009 bankruptcy entry in the register is an old, closed case | Ferrosilicon and magnesium alloys more likely than chromite `[inferred]` ([KRS](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000024126?rejestr=P&format=json), register) |
| **Metalodlew**, Kraków | **Bankrupt.** Registered as "w upadłości" (in bankruptcy). The register cites a court decision of 21 August 2026; press says April. Production stopped, about 150 jobs, investor talks reported | Do not extend credit ([KRS](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000071401?rejestr=P&format=json), register; [Bankier](https://www.bankier.pl/wiadomosc/Stanela-produkcja-waza-sie-losy-150-miejsc-pracy-9178069.html), search summary) |
| **Odlewnia Rafamet**, Kuźnia Raciborska | In restructuring; plan approved by the supervisor June 2026 `[unverified]` | Do not extend credit ([money.pl](https://www.money.pl/gielda/komunikaty/7291186268546113.html), search summary) |
| **Krakodlew**, Kraków. Large iron castings | Trading; 2025 sales down 14% `[unverified]` | Chromite use not confirmed ([EMIS](https://www.emis.com/php/company-profile/PL/Krakodlew_SA_en_2014812.html), search summary) |

**Known suppliers of chromite sand in Poland:** JAP Industries (Czechia) offers South African sand, AFS 45-55, in big bags ([JAP](https://www.jap.cz/pl/produkty/pozostale-produkty/), search summary). Szar S.A., Częstochowa, distributes foundry materials including chromite sand `[unverified]`; it is active, 2025 accounts filed ([KRS](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000309711?rejestr=P&format=json), register).

### 13. Refractories, chemicals, alloys, batteries

| Company and site | Status | What it buys |
|---|---|---|
| **ZM Ropczyce**. Basic refractories | Active. 2025 revenue PLN 394.4m (-8.2%), net profit PLN 8.1m. The 2026-30 plan raises sales to non-ferrous smelters and names "bezpieczeństwo surowcowe" (raw material security) `[stated]` ([wnp.pl](https://www.wnp.pl/energia/polska-spolka-przemyslowa-z-nowa-strategia-stawia-na-wzrost-eksportu-i-robotyzacje,1016514.html), news article; [KRS](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000036048?rejestr=P&format=json), register) | Refractory chromite `[inferred]`: non-ferrous smelters commonly use magnesia-chrome brick. Tonnage and supplier: not found |
| **PCO Żarów**. Refractories | Active; family foundation holds 36,000 of 40,000 shares ([KRS](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000763040?rejestr=P&format=json), register) | Chromite use not confirmed |
| **Vesuvius Poland**, Skawina. Steel-flow refractories | Changing owner: RHI Magnesita agreed an offer for Vesuvius, 30 November 2026 `[unverified]`, search summary | Not found |
| **Alventa** (formerly Alwernia). Chromium and phosphorus chemicals | Active, owned by Alventa Invest ([KRS](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000049603?rejestr=P&format=json), register). Sold to the Kermas group, a ferrochrome owner ([forsal.pl](https://forsal.pl/artykuly/721422,ciech-sprzedal-zch-alwernia-za-134-mln-usd-na-rzecz-grupy-kermas.html), search summary) | Historic chromite user. Site papers list sodium dichromate and chromic anhydride ([gov.pl](https://www.gov.pl/attachment/e7a569fb-a74a-4f71-9e85-0c73dba43a56), full document, old). Probably the main buyer of South African dichromate `[inferred]`. Whether it still buys ore: not found |
| **Re Alloys**, Łaziska Górne. Ferrosilicon, up to 80 kt/y `[unverified]` | Active. Shareholders resolved on 25 August 2026 to convert to a joint-stock company, new KRS 0001270289, capital PLN 13.6m `[stated]` ([KRS](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0001270289?rejestr=P&format=json), register; [capacity](https://ippjournal.com/company/re-alloys), search summary) | Quartz, coal or coke. Its staff co-wrote papers on silicon-chromium alloys ([paper](https://hrcak.srce.hr/en/344960), search summary). It is the likely ferrosilicochrome exporter, so a possible buyer of chrome units `[inferred]` |
| **Energizer Poland**, Gniezno. Batteries | Active; sole owner Energizer Belgium N.V. ([KRS](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000040325?rejestr=P&format=json), register). Formerly the Panasonic plant `[unverified]` | Probable manganese dioxide buyer `[inferred]`. It would not take raw manganese ore |
| **Umicore**, Nysa. Battery cathode material | Opened 2022. 2026 status not found ([Umicore](https://www.umicore.com/en/media/newsroom/umicore-accelerates-european-e-mobility-with-nysa-gigafactory/), search summary) | Refined battery chemicals, not ore `[inferred]` |

Antimony: Anpio (Dębica) distributes antimony trioxide ([folder](https://www.targikielce.pl/storage/file/core_files/2026/5/11/188fd38217c7685d20b2f25118265696/Anpio-folder-1-compressed.pdf), search summary). Magnesium: Hydro's aluminium recycling plant in Kęty (87,500 t/y, search summary) is a logical user, but I found no proof of purchases.

### 14. Coke plants

| Company | Status | Fit |
|---|---|---|
| **JSW Koks** (Przyjaźń, Radlin, Jadwiga) | In trouble. Parent JSW lost PLN 6.25bn in 2025, JSW Koks PLN 1.9bn. Jadwiga may close in 2027. State loans. No insolvency entry in the register ([xyz.pl](https://xyz.pl/koksownie-kula-u-nogi-jsw-spolka-przedstawi-wkrotce-nowy-plan-naprawczy/), 28 August 2026, news article; [KRS](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000445684?rejestr=P&format=json), register) | Uses its own group's coal. JSW is a competitor to imports `[inferred]` |
| **Koksownia Częstochowa Nowa** (Zarmen group) | Active, private. Says coking coal cost is a problem and that it can use cheaper coals ([xyz.pl](https://xyz.pl/prywatna-koksownia-kontra-jsw-chcemy-byc-zamknieci-jako-ostatni-w-europie/), 23 October 2026, news article) | Best target for imported blend coal `[inferred]` |
| **WZK Victoria**, Wałbrzych; **Koksownia Bytom** | Named as operating in the same article. Current capacity: not found | Second-line targets |

## So what for the group

All points here are `[inferred]`.

1. **Chrome ore: a niche worth about EUR 4m a year, already mostly South African.** The task is to take over the channel from Dutch and German suppliers, not to win a new material. A full switch to our supply would be about 5,000 t a year. That is a few hundred tonnes a month, in bags or containers.
2. **Who to call first:** Huta Małapanew and Specodlew (proven users, with a published spec), Szar as distributor, then PGO and ZM Ropczyce.
3. **Małapanew's defect problem is a way in.** Its paper asks for tighter grain chemistry and fewer impurities. FineTech's cleaning know-how and lab data could support a quality offer. Foundry sand needs coarse, dry, sized grain, though. Ultra-fine chromite will not fit unless it goes to refractory or chemical use.
4. **Ferroalloys are 60 times larger by value than chrome ore.** Start with ferrovanadium and ferrochrome. South African supply has lost share in both. Cognor's HSJ and Huta Częstochowa (defence plate) are the first two names. Ask why they left South African material: price, carbon border tax or lead time.
5. **Vanadium oxide should be offered in Czechia and Austria, not Poland.** They supply Poland's ferrovanadium and may need oxide feed.
6. **Do not chase manganese ore, vanadium oxide or South African coking coal in Poland.** The data show no market.
7. **Antimony trioxide and magnesium suit Wogen's reach**, but not South African supply. The oxide pool is EUR 24m and exposed to price swings.
8. **Sodium dichromate** is an existing South Africa to Poland flow of about USD 0.6m. Find the seller before spending time on it. Safety and legal load is high.
9. **Xcelsior leads:** Re Alloys (just converted to a joint-stock company), Cognor (tight covenants) and Huta Częstochowa (needs working capital, but has state money). Metalodlew's assets are a possible distressed case. None has been shown to want outside funding.
10. **Export control risk.** If South Africa restricts chrome ore, Poland depends on it for about two thirds of its chrome ore. Secure-supply contracts are a fair selling point.

## Open questions and gaps

- **Tonnes per buyer:** not found for any company. Next step: ask Małapanew, Specodlew, PGO, Ropczyce and Szar directly.
- **Alventa:** does it still process chromite, and is it the dichromate importer? Its filed accounts would help.
- **Ferrosilicochrome:** who exports it, and from what chromium source?
- **The cheap "Czech" chrome ore** of 2015-2018 (about USD 54/t): what was it? It might have been waste or slag, which matters for the waste-heap work.
- **Current status not found:** Huta Batory melt shop, Umicore Nysa in 2026, Bytom and Victoria coke plant capacity, Huta Częstochowa's KRS number.
- **Not confirmed:** named buyers of magnesium, antimony oxide and manganese dioxide. Many steelworks capacities rest on search summaries.
- **Not researched in depth:** Polish iron foundries as a group, and lithium battery cell makers. The buyer list is not complete.
- **KRS limits.** A clean register extract means no insolvency entry on the extract date (30 November to 18 December 2026). It is not a credit check. The National Debtors Register was not searched.
- **Trade data limits.** 2025 may still be revised. January-October 2026 is provisional. Comtrade's preview service was used, with no paid key.
- **Sites that refused access** (left alone): www.pgi.gov.pl, espiebi.pap.pl, biznes.pap.pl.
- **Sites outside this session's allowed network:** min-pan.krakow.pl, czasopisma.pan.pl, bankier.pl, parkiet.com, gmk.center, steelorbis.com, bonnier.pl, eur-lex.europa.eu, pubs.usgs.gov, aleo.com, jap.cz and others. Facts from these are marked "search summary" and should be opened by a person before use.
