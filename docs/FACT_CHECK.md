# Fact check of the Polish leads

Reviewer V1, 29 December 2026. I did not collect these facts. I compared each one with its source and corrected the files in `config/countries/poland/`.

## Result

The files held 134 facts.

| Verdict | Facts | What it means |
|---|---|---|
| confirmed | 112 | Source found, quote found, statement keeps to it |
| corrected | 18 | The statement said too much, left out a condition, or had a weaker source. Fixed |
| outdated | 1 | A newer document says something else. Replaced |
| unsupported | 0 | No fact had a source that did not carry it. Two claims in the leads did, see below |
| could not open | 3 | Known only from search summaries, and labelled so |

I added 21 facts, 20 new ones and one replacement. Most of them speak against a lead. The files now hold 154 facts. No lead was added.

**How I read the sources.** "Today" means that I fetched the page or data myself on 29 December (139 facts). "Saved copy" means that I read the copy or extract that an earlier step had saved the night before (12 facts of the present files). Three were never opened.

## What changed in the leads

**Małapanew chromite**
- The paper's conclusion says deliveries improved after the suppliers saw the results. The lead left this out.
- All sixteen batches met the chemical requirements on paper. So a "guaranteed specification" was the wrong offer. Summary, first question and next step are rewritten.
- The seller, RSJ Fundacja Rodzinna, stays the main owner through PGH (about 69.06%). The ultimate owner did not change.
- Grupa Virtus is linked: about 1.66% of PGH, and one seat on its management board.
- Tonnage and batch size are still unknown.

**Mkango**
- The dates 2027 and 2028 were old. Spending is now forecast for 2028 and 2029.
- Added: no definitive feasibility study yet, no mining licence, feed needed from other mines, and about USD 5.09 million left in the merger partner's trust account.
- The merger also needs at least USD 5 million after USD 10 million is taken off, by the terms in the prospectus. The trust alone does not reach that. The prospectus named no committed investors.
- The Grupa Azoty debt papers are signed but not yet in force.
- The next step is now to watch, and to talk about sales rights only.

**Polvolt**
- In December 2025 the chief executive said the partner was for technology, and that financing was secured. In the same answer he still expected about EUR 400 million from partners and project finance. Use both halves.
- The battery metals decision was put two to three years away. The first question now asks about material sold today.
- The time to first sale was set at 36 months, which earned points. January 2030 is just over 36 months away, so the input is now 37. The low score falls from 29 to 28, and the high score from 62 to 61.

**Grupa Virtus**
- "No rights" was too strong. It has a signed agreement for one heap of about 120,000 tonnes and an outline agreement for the dump of Huta Małapanew.
- The company names nickel, cobalt and manganese as metals it aims to recover. The lead now carries them. The high score for trading falls from 100 to 65, because the material is no longer unknown.
- Still no sales, no grades and no grain sizes.

**JSW and PGG magnetite**
- The input "1 month to first sale" had no real support and is gone. The present contract runs for 12 months from 1 July 2026. The start dates in both earlier advance notices slipped, by about three and six months.
- Added: the rule on the origin of goods in the procurement act.
- PGG also gave advance notice in April 2026. We found no award.
- The low and high scores do not change.

**Metals institute (IMN)**
- Two lead tenders in 2026, about 600 tonnes each, closed without a winner. That may be an opening.
- The PLN 47.5 million grant is shared with a second institute and is for laboratories.

**Other leads:** small wording fixes only, for Huta Częstochowa, Re Alloys, Ropczyce, Grochów and the manganese alloys text.

The order of the leads does not change through these corrections.

## Claims in the leads without support, now fixed

- Magnetite: first sale in one month.
- Polvolt: the note that the prosecutors "give no names", without the rest of their answer.

## Arithmetic

- Ferrovanadium from South Africa: 181 / 642 = 28.2% in 2022, and 77 / 939 = 8.2% in 2025. Right.
- Magnetite: PLN 2,503,320 / 3.774 = about USD 0.66 million, or PLN 1,380 a tonne. Right.
- Comext weights are in units of 100 kg. Coking coal 1.26 million tonnes and silicomanganese 68,688 tonnes are right.

## To check by hand

1. **Prosecutors and Terra Recycling.** A Polish reader should read the passage in the [article of 18 November 2026](https://xyz.pl/sledztwo-trwa-grant-wstrzymany-grupa-elemental-inwestuje-3-mld-zl-co-z-kasa-z-ue-ebi-i-od-partnera/) before anyone uses it. It says "the company" is "probably" covered. It does not say which company in that sentence. Nothing is proven.
2. **Alwernia heap.** All figures come from search summaries. Someone should get the papers.
3. **IMN products.** Call or open the site by hand to see if it sells tungsten, molybdenum and vanadium products.
4. **Specodlew.** Ask by phone if it buys chromite sand.
5. **Grant list.** The official file is 41 MB, over our download limit. Six grant facts were checked against our saved extract of it. Open the [list](https://api.dane.gov.pl/media/resources/20261102/Lista_projektow_FE_2021_2027_01112026.xlsx) and compare the amounts.
6. **Biznesradar pages.** The site's robots file could not be read today, so I did not fetch them again. Four Virtus facts and the Orzeł Biały report rest on saved copies.
7. **Małapanew ownership.** Look again at [its register entry](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000000733?rejestr=P&format=json) in January.
8. **Magnetite tender.** Look for the JSW tender on TED and read its specification and any origin clause. A lawyer should say how South African goods are treated.
9. **Mkango merger, Elemental partner, Virtus plant.** Check for news before a meeting. The Virtus plant was due by the end of December 2026.
10. **Translations** are by machine. A person should read any quote before it goes to others.

## Every fact

"Lead" is the id in `opportunities.yaml`.

| Fact | Lead | Verdict | Read | Reason | Source |
|---|---|---|---|---|---|
| `malapanew-chromite-use-2024` | foundry-chromite-sand | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://czasopisma.pan.pl/Content/133698/AFE%204_2024_04.pdf) |
| `malapanew-chromite-quality-2024` | foundry-chromite-sand | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://czasopisma.pan.pl/Content/133698/AFE%204_2024_04.pdf) |
| `malapanew-chromite-spec-2024` | foundry-chromite-sand | corrected | today | The figure comes from the suppliers' certificates, not from the test. Statement and quote changed. | [source](https://czasopisma.pan.pl/Content/133698/AFE%204_2024_04.pdf) |
| `malapanew-chromite-improved-2024` | foundry-chromite-sand | added | today | Added. The paper's own conclusion, against the lead. | [source](https://czasopisma.pan.pl/Content/133698/AFE%204_2024_04.pdf) |
| `malapanew-chromite-silica-2024` | foundry-chromite-sand | added | today | Added. Shows why a certificate is not enough. | [source](https://czasopisma.pan.pl/Content/133698/AFE%204_2024_04.pdf) |
| `malapanew-owner-2026` | foundry-chromite-sand | corrected | today | Hand-back condition and the date of registration added. | [source](https://www.gpw.pl/komunikat?geru_id=499747) |
| `pgh-main-owner-2026` | foundry-chromite-sand | added | today | Added. The seller stays the main owner of the group. | [source](https://www.gpw.pl/komunikat?geru_id=499747) |
| `virtus-pgh-stake-2026` | foundry-chromite-sand, virtus-heaps | added | today | Added. Links this lead with the Virtus lead. | [source](https://www.gpw.pl/komunikat?geru_id=499747) |
| `pgh-share-issue-registered-2026` | foundry-chromite-sand | confirmed | today | Right. The full register extract shows it under entry 78. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisPelny/0000396780?rejestr=P&format=json) |
| `malapanew-register-owner-2026` | foundry-chromite-sand | added | today | Added. The register extract opened today still shows the old shareholder. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000000733?rejestr=P&format=json) |
| `pgh-next-share-issue-2026` | foundry-chromite-sand | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.gpw.pl/komunikat?geru_id=494112) |
| `malapanew-bond-debt-2026` | foundry-chromite-sand | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.gpw.pl/komunikat?geru_id=494112) |
| `malapanew-defence-plan-2026` | foundry-chromite-sand | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.gpw.pl/komunikat?geru_id=494112) |
| `specodlew-foundry-register` | not used | confirmed | today | Same as in the register extract. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000153058?rejestr=P&format=json) |
| `specodlew-chromite-summary` | not used | could not open | not opened | Only a search summary. Label 'unverified' is right. Not used by any lead. | [source](https://specodlew.pl/) |
| `metalodlew-bankruptcy-2026` | foundry-chromite-sand | confirmed | today | Same as in the register extract. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000071401?rejestr=P&format=json) |
| `pl-chrome-ore-2025` | foundry-chromite-sand | confirmed | today | Value is the same as in the data reply. | [source](https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=616&period=2025&cmdCode=261000&partnerCode=0&flowCode=M) |
| `pl-chrome-ore-za-2025` | foundry-chromite-sand | confirmed | today | Value is the same as in the data reply. | [source](https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=616&period=2025&cmdCode=261000&partnerCode=710&flowCode=M) |
| `realloys-capacity` | re-alloys-ferrochrome | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://realloys.pl/o-nas/) |
| `realloys-luma-trading` | re-alloys-ferrochrome | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://realloys.pl/oferta/) |
| `realloys-raw-materials` | re-alloys-ferrochrome | confirmed | today | Right. The words stand in separate boxes of a chart. | [source](https://realloys.pl/wp-content/uploads/2026/11/REA_Raport_ESG_2024-PL.pdf) |
| `realloys-fesicr-lc` | re-alloys-ferrochrome | confirmed | today | Right. The product page also lists high-carbon ferrochrome as something the furnaces could make. | [source](https://realloys.pl/wp-content/uploads/2026/11/REA_Raport_ESG_2024-PL.pdf) |
| `realloys-crosimax-spec` | re-alloys-ferrochrome | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://realloys.pl/2021/09/crosimax-innowacyjny-stop-krzemu-z-chromem-zelazem-aluminium-i-wapniem-jako-kompleksowy-i-efektywny-reduktor-o-zwiekszonym-potencjale-odtleniajacym/) |
| `realloys-chromium-purchase-inferred` | re-alloys-ferrochrome | confirmed | today | Our inference, and labelled so. The base facts hold. | [source](https://realloys.pl/wp-content/uploads/2026/11/REA_Raport_ESG_2024-PL.pdf) |
| `realloys-suppliers-portal` | re-alloys-ferrochrome | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://realloys.pl/strefa-dostawcy/) |
| `realloys-bgk-loan-2025` | re-alloys-ferrochrome | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://realloys.pl/2025/09/re-alloys-z-umowa-kredytu-odnawialnego-z-bgk-o-wartosci-70-mln-zl/) |
| `realloys-biochar-grant` | re-alloys-ferrochrome | confirmed | saved copy | Same as in our extract of the list. Amount is the EU money, not the project cost. | [source](https://api.dane.gov.pl/media/resources/20261102/Lista_projektow_FE_2021_2027_01112026.xlsx) |
| `realloys-coal-replacement` | re-alloys-ferrochrome | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://realloys.pl/wp-content/uploads/2026/11/REA_Raport_ESG_2024-PL.pdf) |
| `realloys-plasma-grant-2026` | re-alloys-ferrochrome | corrected | saved copy | A research institute is a partner in the project, so not all of it is Re Alloys work. | [source](https://api.dane.gov.pl/media/resources/20261102/Lista_projektow_FE_2021_2027_01112026.xlsx) |
| `cognor-share-issue-2026` | steel-ferrovanadium-ferrochrome | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.gpw.pl/komunikat?geru_id=502916) |
| `cognor-money-purpose-2026` | steel-ferrovanadium-ferrochrome | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.gpw.pl/komunikat?geru_id=502174) |
| `cognor-result-2026` | steel-ferrovanadium-ferrochrome | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/polski-przemysl-stalowy-odzywa-nowe-regulacje-ue-przynosza-milionowe-oszczednosci/) |
| `cognor-sa-steel-register` | steel-ferrovanadium-ferrochrome | confirmed | today | Same as in the register extract. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000211496?rejestr=P&format=json) |
| `czestochowa-working-capital-2026` | steel-ferrovanadium-ferrochrome | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/dzieje-sie/weglokoks-i-agencja-mienia-wojskowego-wlascicielami-huty-czestochowa-3757) |
| `czestochowa-owners-2026` | steel-ferrovanadium-ferrochrome | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/dzieje-sie/weglokoks-i-agencja-mienia-wojskowego-wlascicielami-huty-czestochowa-3757) |
| `czestochowa-plate-2026` | steel-ferrovanadium-ferrochrome | corrected | today | The source limits this to plate for the arms industry. | [source](https://xyz.pl/dzieje-sie/weglokoks-i-agencja-mienia-wojskowego-wlascicielami-huty-czestochowa-3757) |
| `pl-fev-total-2025` | steel-ferrovanadium-ferrochrome, nr-vanadium-oxide | confirmed | today | Value is the same as in the data reply. | [source](https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=616&period=2025&cmdCode=720292&partnerCode=0&flowCode=M) |
| `pl-fev-za-2025` | steel-ferrovanadium-ferrochrome | confirmed | today | Value is the same as in the data reply. | [source](https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=616&period=2025&cmdCode=720292&partnerCode=710&flowCode=M) |
| `pl-fev-total-2022` | steel-ferrovanadium-ferrochrome | confirmed | today | Value is the same as in the data reply. | [source](https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=616&period=2022&cmdCode=720292&partnerCode=0&flowCode=M) |
| `pl-fev-za-2022` | steel-ferrovanadium-ferrochrome | confirmed | today | Value is the same as in the data reply. | [source](https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=616&period=2022&cmdCode=720292&partnerCode=710&flowCode=M) |
| `pl-fecr-za-2025` | steel-ferrovanadium-ferrochrome | confirmed | today | Value is the same as in the data reply. | [source](https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=616&period=2025&cmdCode=720241&partnerCode=710&flowCode=M) |
| `cognor-alloys-inferred` | steel-ferrovanadium-ferrochrome | confirmed | today | Our inference, and labelled so. The base facts hold. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000211496?rejestr=P&format=json) |
| `czestochowa-alloys-inferred` | steel-ferrovanadium-ferrochrome | confirmed | today | Our inference, and labelled so. The base facts hold. | [source](https://xyz.pl/dzieje-sie/weglokoks-i-agencja-mienia-wojskowego-wlascicielami-huty-czestochowa-3757) |
| `polvolt-partner-2026` | polvolt-partner | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/sledztwo-trwa-grant-wstrzymany-grupa-elemental-inwestuje-3-mld-zl-co-z-kasa-z-ue-ebi-i-od-partnera/) |
| `polvolt-copper-talks-2026` | polvolt-partner | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/sledztwo-trwa-grant-wstrzymany-grupa-elemental-inwestuje-3-mld-zl-co-z-kasa-z-ue-ebi-i-od-partnera/) |
| `polvolt-start-2030` | polvolt-partner | confirmed | today | Right. January 2030 is just over 36 months away. | [source](https://xyz.pl/sledztwo-trwa-grant-wstrzymany-grupa-elemental-inwestuje-3-mld-zl-co-z-kasa-z-ue-ebi-i-od-partnera/) |
| `polvolt-black-mass-2031` | polvolt-partner | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/sledztwo-trwa-grant-wstrzymany-grupa-elemental-inwestuje-3-mld-zl-co-z-kasa-z-ue-ebi-i-od-partnera/) |
| `polvolt-grant-on-hold-2026` | polvolt-partner | confirmed | today | Right. The agreement is signed. What is held is the payment, which is made against spending. | [source](https://xyz.pl/sledztwo-trwa-grant-wstrzymany-grupa-elemental-inwestuje-3-mld-zl-co-z-kasa-z-ue-ebi-i-od-partnera/) |
| `polvolt-company-position-2026` | polvolt-partner | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/sledztwo-trwa-grant-wstrzymany-grupa-elemental-inwestuje-3-mld-zl-co-z-kasa-z-ue-ebi-i-od-partnera/) |
| `polvolt-allegations-scope-2026` | polvolt-partner | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/sledztwo-trwa-grant-wstrzymany-grupa-elemental-inwestuje-3-mld-zl-co-z-kasa-z-ue-ebi-i-od-partnera/) |
| `terra-prosecutor-2026` | polvolt-partner | corrected | today | The old text left out the sentence that 'the company' is 'probably' covered. Now quoted in full and neutral. | [source](https://xyz.pl/sledztwo-trwa-grant-wstrzymany-grupa-elemental-inwestuje-3-mld-zl-co-z-kasa-z-ue-ebi-i-od-partnera/) |
| `polvolt-no-money-paid-2026` | polvolt-partner | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/dzieje-sie/powazne-zarzuty-pod-adresem-elemental-holding-mrit-odpowiada-na-material-tvn-3430) |
| `polvolt-innovation-fund-2026` | polvolt-partner | confirmed | today | Right. Paid in stages, as milestones are met. | [source](https://xyz.pl/dzieje-sie/elemental-z-duzym-finansowaniem-od-komisji-europejskiej-ponad-600-mln-zl-na-odzysk-surowcow-1624) |
| `polvolt-eib-2026` | polvolt-partner | confirmed | today | The bank page opened today still says 'Under appraisal'. | [source](https://www.eib.org/en/projects/all/20260061) |
| `polvolt-second-stage-partner-2025` | polvolt-partner | corrected | today | Added: the decision would come only in two to three years. | [source](https://xyz.pl/poland-unpacked/elemental-group-faces-important-decisions-a-new-partner-the-stock-exchange-and-succession-interview-7884/) |
| `polvolt-technology-partner-2025` | polvolt-partner | added | today | Added. He also expected about EUR 400 million still to come, so 'financing is secured' is only half of the quote. | [source](https://xyz.pl/poland-unpacked/elemental-group-faces-important-decisions-a-new-partner-the-stock-exchange-and-succession-interview-7884/) |
| `polvolt-kinterra-stop-2026` | polvolt-partner | added | today | Added. As reported by the article. | [source](https://xyz.pl/sledztwo-trwa-grant-wstrzymany-grupa-elemental-inwestuje-3-mld-zl-co-z-kasa-z-ue-ebi-i-od-partnera/) |
| `jsw-magnetite-award-2026` | coal-washing-magnetite | confirmed | today | Same as in the notice data. | [source](https://ted.europa.eu/en/notice/-/detail/494958-2026) |
| `jsw-magnetite-supplier-2026` | coal-washing-magnetite | confirmed | today | Same as in the notice data. | [source](https://ted.europa.eu/en/notice/-/detail/494958-2026) |
| `jsw-magnetite-supplier-2025` | coal-washing-magnetite | confirmed | today | Same as in the notice data. | [source](https://ted.europa.eu/en/notice/-/detail/154936-2025) |
| `jsw-magnetite-next-2027` | coal-washing-magnetite | corrected | today | Statement now says that no tender was found by 29 December 2026. | [source](https://ted.europa.eu/en/notice/-/detail/836655-2026) |
| `jsw-magnetite-term-2026` | coal-washing-magnetite | added | today | Added. The overlap with January 2027 is our reading of the dates. | [source](https://ted.europa.eu/en/notice/-/detail/494958-2026) |
| `jsw-magnetite-slip-2025` | coal-washing-magnetite | added | today | Added. Dates compared with the award notice 494958-2026. | [source](https://ted.europa.eu/en/notice/-/detail/785132-2025) |
| `jsw-magnetite-slip-2024` | coal-washing-magnetite | added | today | Added. Dates compared with the award notice 154936-2025. | [source](https://ted.europa.eu/en/notice/-/detail/640676-2024) |
| `pl-tender-origin-rule-2026` | coal-washing-magnetite | added | today | Added. Act opened. We did not see such a clause in a JSW notice. | [source](https://api.sejm.gov.pl/eli/acts/DU/2026/793/text.pdf) |
| `pgg-magnetite-award-2025` | coal-washing-magnetite | confirmed | today | Right. No later award found in TED. | [source](https://ted.europa.eu/en/notice/-/detail/550421-2025) |
| `pgg-magnetite-notice-2026` | coal-washing-magnetite | added | today | Added. No award found after it. | [source](https://ted.europa.eu/en/notice/-/detail/282103-2026) |
| `pgg-magnetite-award-2024` | coal-washing-magnetite | confirmed | today | Same as in the notice data. | [source](https://ted.europa.eu/en/notice/-/detail/185173-2024) |
| `jsw-loss-2026` | coal-washing-magnetite | confirmed | today | Right. The figures are the company's estimate. | [source](https://www.gpw.pl/komunikat?geru_id=500829) |
| `jsw-state-loan-2026` | coal-washing-magnetite | confirmed | today | Right. Each payment has conditions, and the lender may stop paying. | [source](https://www.gpw.pl/komunikat?geru_id=500238) |
| `jsw-repair-plan-2026` | coal-washing-magnetite | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.gpw.pl/komunikat?geru_id=497790) |
| `wsg-capacity-2025` | wsg-black-mass | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/fabryka-pod-wroclawiem-gotowa-na-recycling-elektrykow-problem-w-tym-ze-jest-ich-za-malo/) |
| `wsg-seeks-feed-2025` | wsg-black-mass | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/fabryka-pod-wroclawiem-gotowa-na-recycling-elektrykow-problem-w-tym-ze-jest-ich-za-malo/) |
| `wsg-operating-2025` | wsg-black-mass | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/fabryka-pod-wroclawiem-gotowa-na-recycling-elektrykow-problem-w-tym-ze-jest-ich-za-malo/) |
| `wsg-results-2024` | wsg-black-mass | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/fabryka-pod-wroclawiem-gotowa-na-recycling-elektrykow-problem-w-tym-ze-jest-ich-za-malo/) |
| `wsg-owner-2025` | wsg-black-mass | confirmed | today | Right. The sum covers the whole site since 2001, not only the battery line. | [source](https://xyz.pl/fabryka-pod-wroclawiem-gotowa-na-recycling-elektrykow-problem-w-tym-ze-jest-ich-za-malo/) |
| `mkango-capex-2026` | mkango-pulawy | confirmed | today | Right. The company's own estimate for the larger version of the plant. | [source](https://www.sec.gov/Archives/edgar/data/2052373/000121390026116017/ea0271516-18.htm) |
| `mkango-financing-need-2026` | mkango-pulawy | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.sec.gov/Archives/edgar/data/2052373/000121390026116017/ea0271516-18.htm) |
| `mkango-no-revenue-2026` | mkango-pulawy | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.sec.gov/Archives/edgar/data/2052373/000121390026116017/ea0271516-18.htm) |
| `mkango-offtake-open-2026` | mkango-pulawy | confirmed | today | Right. It is an assumption of management in the projections. | [source](https://www.sec.gov/Archives/edgar/data/2052373/000121390026116017/ea0271516-18.htm) |
| `mkango-pfs` | mkango-pulawy | corrected | today | Added: a definitive feasibility study is still to be completed. | [source](https://www.sec.gov/Archives/edgar/data/2052373/000121390026116017/ea0271516-18.htm) |
| `mkango-spac-open-2026` | mkango-pulawy | corrected | today | Wording only: the listing is on Nasdaq. Still open on 11 December 2026, and no newer filing found. | [source](https://www.sec.gov/Archives/edgar/data/2052373/000121390026128671/ea0315230-8k425_crown.htm) |
| `mkango-trust-cash-2026` | mkango-pulawy | added | today | Added. Shows how little the merger brings by itself. | [source](https://www.sec.gov/Archives/edgar/data/0001827899/000121390026124580/ea0313690-425_mkango.htm) |
| `mkango-no-investors-2026` | mkango-pulawy | added | today | Added. True on 4 November 2026. | [source](https://www.sec.gov/Archives/edgar/data/2052373/000121390026116017/ea0271516-18.htm) |
| `mkango-outside-feed-2026` | mkango-pulawy | added | today | Added. From the projections for the larger plant. | [source](https://www.sec.gov/Archives/edgar/data/2052373/000121390026116017/ea0271516-18.htm) |
| `mkango-feed-2026` | mkango-pulawy | corrected | today | Added: no mining licence at Songwe Hill. | [source](https://www.sec.gov/Archives/edgar/data/2052373/000121390026116017/ea0271516-18.htm) |
| `mkango-lease-end-2026` | mkango-pulawy | corrected | today | Added: a change of control can also end the lease. | [source](https://www.sec.gov/Archives/edgar/data/2052373/000121390026116017/ea0271516-18.htm) |
| `mkango-spending-2028` | mkango-pulawy | added | today | Added. Replaces the March 2025 building dates. | [source](https://www.sec.gov/Archives/edgar/data/2052373/000121390026116017/ea0271516-18.htm) |
| `azoty-debt-restructured-2026` | mkango-pulawy | corrected | today | The statement read as if in force. The report says it takes effect only when conditions are met. | [source](https://www.gpw.pl/komunikat?geru_id=503260) |
| `orzel-baterpol-notice-2026` | orzel-bialy-antimony | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.gpw.pl/komunikat?geru_id=503273) |
| `orzel-baterpol-open-2026` | orzel-bialy-antimony | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.gpw.pl/komunikat?geru_id=503273) |
| `baterpol-business-2026` | orzel-bialy-antimony | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.gpw.pl/komunikat?geru_id=503273) |
| `orzel-owner-2026` | orzel-bialy-antimony | confirmed | saved copy | Quote found word for word, and the statement keeps to it. | [source](https://www.biznesradar.pl/storage/a/55/56/55566699-zal01-ob-qsr-iii-kw-2026-signed-5e2e7fe.pdf) |
| `orzel-strategy-2026` | orzel-bialy-antimony | confirmed | today | Right. The report also names the recycling of other battery types as a new direction. | [source](https://www.gpw.pl/komunikat?geru_id=491236) |
| `orzel-antimony-inferred` | orzel-bialy-antimony | confirmed | saved copy | Our inference, and labelled so. The base facts hold. | [source](https://www.biznesradar.pl/storage/a/55/56/55566699-zal01-ob-qsr-iii-kw-2026-signed-5e2e7fe.pdf) |
| `ropczyce-refractories-register` | ropczyce-chromite | confirmed | today | Same as in the register extract. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000036048?rejestr=P&format=json) |
| `ropczyce-chromite-inferred` | ropczyce-chromite | confirmed | today | Our inference, and labelled so. The base facts hold. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000036048?rejestr=P&format=json) |
| `ropczyce-delisting-2026` | ropczyce-chromite | confirmed | today | Right. The court ruling behind it is not final. | [source](https://www.gpw.pl/komunikat?geru_id=496132) |
| `ropczyce-injunction-lifted-2026` | ropczyce-chromite | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.gpw.pl/komunikat?geru_id=501464) |
| `imn-chrome-bricks-2026` | ropczyce-chromite, imn-metals | confirmed | today | Same as in the notice data. | [source](https://ted.europa.eu/en/notice/-/detail/892263-2026) |
| `grochow-optical-sorting-2026` | grochow-sorting | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.gov.pl/attachment/14db6b04-fc15-4d6c-af58-6afd38a793a4) |
| `grochow-shutdown-2026` | grochow-sorting | confirmed | today | Right. Belts and part of a wall burnt. The notice names no damaged sorter. | [source](https://www.gov.pl/attachment/14db6b04-fc15-4d6c-af58-6afd38a793a4) |
| `comex-mobile-sorter-grant` | comex-sorting-partner | confirmed | saved copy | Same as in our extract of the list. Amount is the EU money, not the project cost. | [source](https://api.dane.gov.pl/media/resources/20261102/Lista_projektow_FE_2021_2027_01112026.xlsx) |
| `comex-ree-grant-2026` | comex-sorting-partner | confirmed | saved copy | Same as in our extract of the list. Amount is the EU money, not the project cost. | [source](https://api.dane.gov.pl/media/resources/20261102/Lista_projektow_FE_2021_2027_01112026.xlsx) |
| `alventa-acid-grant-2026` | alventa-chromium | confirmed | saved copy | Same as in our extract of the list. Amount is the EU money, not the project cost. | [source](https://api.dane.gov.pl/media/resources/20261102/Lista_projektow_FE_2021_2027_01112026.xlsx) |
| `alventa-chemicals-register` | alventa-chromium | confirmed | today | Same as in the register extract. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000049603?rejestr=P&format=json) |
| `pl-dichromate-za-2025` | alventa-chromium | confirmed | today | Value is the same as in the data reply. | [source](https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=616&period=2025&cmdCode=284130&partnerCode=710&flowCode=M) |
| `alventa-dichromate-inferred` | alventa-chromium | confirmed | today | Our inference, and labelled so. The base facts hold. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000049603?rejestr=P&format=json) |
| `alwernia-heap-summary` | alventa-chromium, nr-waste-heap-fines | could not open | not opened | Only a search summary. Every heap figure stays unverified. | [source](https://link.springer.com/article/10.1023/A:1010393405345) |
| `virtus-partners-2026` | virtus-heaps | confirmed | saved copy | Quote found word for word, and the statement keeps to it. | [source](https://www.biznesradar.pl/a/151174,grupa-virtus-sa-58-2026-przyjecie-aktualizacji-strategii-grupy-virtus-s-a-w-zakresie-rozwoju-dzialalnosci-w-sektorze-surowcow-kr) |
| `virtus-no-rights-2026` | virtus-heaps | confirmed | saved copy | Right for the strategy. It does have a contract for one heap. | [source](https://www.biznesradar.pl/a/151174,grupa-virtus-sa-58-2026-przyjecie-aktualizacji-strategii-grupy-virtus-s-a-w-zakresie-rozwoju-dzialalnosci-w-sektorze-surowcow-kr) |
| `virtus-canada-nothing-signed-2026` | virtus-heaps | confirmed | saved copy | Right. It concerns the Canadian company only. | [source](https://www.biznesradar.pl/a/164092,grupa-virtus-sa-59-2026-utworzenie-spolki-zaleznej-virtus-canada-operations-ltd-i-rozwoj-dzialalnosci-na-rynku-kanadyjskim-w-zak) |
| `virtus-no-revenue-2026` | virtus-heaps | confirmed | saved copy | Quote found word for word, and the statement keeps to it. | [source](https://www.biznesradar.pl/a/171216,grupa-virtus-sa-raport-okresowy-kwartalny-3-2026-q) |
| `virtus-raise-2026` | virtus-heaps | confirmed | today | Right. 10 million shares at PLN 1.50 makes PLN 15 million. | [source](https://xyz.pl/?p=198954) |
| `virtus-heap-tonnage-2026` | virtus-heaps | corrected | today | Source changed from a press article to the company's own report. It holds a signed agreement with a private land owner. | [source](https://www.gpw.pl/komunikat?geru_id=485611) |
| `virtus-heap-tonnage-conflict-2026` | virtus-heaps | corrected | today | Softened. The 150 tonnes was said before the agreement, and may concern other heaps. | [source](https://xyz.pl/grupa-virtus-rusza-z-projektem-odzysku-surowcow-krytycznych-haldy-na-slasku-moga-stac-sie-kopalnia-metali/) |
| `virtus-target-metals-2026` | virtus-heaps | added | today | Added. Names nickel, cobalt and manganese as aims, not as results. | [source](https://xyz.pl/?p=198954) |
| `virtus-lab-metals-2026` | virtus-heaps | added | today | Added. The chief executive's claim. No grades given. | [source](https://xyz.pl/grupa-virtus-rusza-z-projektem-odzysku-surowcow-krytycznych-haldy-na-slasku-moga-stac-sie-kopalnia-metali/) |
| `virtus-malapanew-dump-2026` | virtus-heaps | added | today | Added. An outline agreement with conditions. It gives 12 months of exclusive talks. | [source](https://www.gpw.pl/komunikat?geru_id=486856) |
| `virtus-plant-order-2026` | virtus-heaps | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.gpw.pl/komunikat?geru_id=493675) |
| `fenix-tin-register` | fenix-tin | confirmed | today | Same as in the register extract. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000158739?rejestr=P&format=json) |
| `fenix-owners-register` | fenix-tin | confirmed | today | Same as in the register extract. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000158739?rejestr=P&format=json) |
| `imn-lead-tender-2026` | imn-metals | corrected | today | Tonnage added. The outcome was missing, see the next two rows. | [source](https://ted.europa.eu/en/notice/-/detail/328927-2026) |
| `imn-lead-no-winner-2026` | imn-metals | added | today | Added. Closed without a winner. The reason is not given in the fields we read. | [source](https://ted.europa.eu/en/notice/-/detail/430862-2026) |
| `imn-scrap-no-winner-2026` | imn-metals | added | today | Added. Closed without a winner. The reason is not given in the fields we read. | [source](https://ted.europa.eu/en/notice/-/detail/601977-2026) |
| `imn-crm-recycling-grant-2026` | imn-metals | corrected | saved copy | The grant is shared with a second institute and pays for laboratory equipment. | [source](https://api.dane.gov.pl/media/resources/20261102/Lista_projektow_FE_2021_2027_01112026.xlsx) |
| `imn-products-summary` | imn-metals | could not open | not opened | Only a search summary. Label 'unverified' is right. | [source](https://imn.lukasiewicz.gov.pl/) |
| `tdm-crma-2026` | tdm-urban-mining | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.gov.pl/web/climate/four-projects-implemented-in-poland-with-the-status-of-strategic-projects-under-the-second-crma-call-for-proposals) |
| `leonardo-crma-2026` | not used | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.gov.pl/web/climate/four-projects-implemented-in-poland-with-the-status-of-strategic-projects-under-the-second-crma-call-for-proposals) |
| `kghm-crma-2026` | nr-kghm-finance | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.gov.pl/web/climate/four-projects-implemented-in-poland-with-the-status-of-strategic-projects-under-the-second-crma-call-for-proposals) |
| `kinterra-opole-2026` | not used | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/mialy-byc-konkrety-o-fabryce-pcam-w-opolu-fundusz-kinterra-kupil-dzialke-i-analizuje/) |
| `kinterra-jv-talks-2026` | not used | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/mialy-byc-konkrety-o-fabryce-pcam-w-opolu-fundusz-kinterra-kupil-dzialke-i-analizuje/) |
| `pl-chromite-rock-2012` | nr-waste-heap-fines | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.czasopisma.pan.pl/Content/85631/PDF/art-02-delura.pdf) |
| `waste-heaps-suicidal-2025` | nr-waste-heap-fines | confirmed | today | Right. The talk was about rare earths from heaps or ash. | [source](https://xyz.pl/poland-unpacked/elemental-group-faces-important-decisions-a-new-partner-the-stock-exchange-and-succession-interview-7884/) |
| `pl-mn-ore-2025` | nr-manganese-ore | corrected | today | The data service marks this weight as an estimate. Now said. | [source](https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=616&period=2025&cmdCode=260200&partnerCode=0&flowCode=M) |
| `pl-mn-ore-2022` | nr-manganese-ore | confirmed | today | Value is the same as in the data reply. | [source](https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=616&period=2022&cmdCode=260200&partnerCode=0&flowCode=M) |
| `pl-v-oxide-2025` | nr-vanadium-oxide | corrected | today | The data service marks this weight as an estimate. Now said. | [source](https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=616&period=2025&cmdCode=282530&partnerCode=0&flowCode=M) |
| `pl-coking-coal-2025` | nr-sa-coking-coal | confirmed | today | Value is the same as in the data reply. | [source](https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409?format=JSON&freq=A&reporter=PL&product=27011210&flow=1&indicators=QUANTITY_IN_100KG&time=2025) |
| `jsw-amp-coal-2026` | nr-sa-coking-coal | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.jsw.pl/en/press-office/news/article/jsw-and-arcelormittal-poland-sign-a-pln-21-billion-contract) |
| `pl-simn-senders-2025` | nr-bulk-manganese-alloys | confirmed | today | Value is the same as in the data reply. | [source](https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409?format=JSON&freq=A&reporter=PL&product=720230&flow=1&indicators=QUANTITY_IN_100KG&time=2025) |
| `eu-ferroalloy-safeguard-2025` | re-alloys-ferrochrome, nr-bulk-manganese-alloys | confirmed | today | Right. It also covers ferrosilicomagnesium. | [source](https://www.steelorbis.com/steel-news/latest-news/eu-adopts-definitive-trq-safeguard-on-ferroalloy-imports-1420317.htm) |
| `mkango-rare-earths-identity` | mkango-pulawy | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.sec.gov/Archives/edgar/data/2052373/000121390026116017/ea0271516-18.htm) |
| `mkango-resources-identity` | mkango-pulawy | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.sec.gov/Archives/edgar/data/2052373/000121390026116017/ea0271516-18.htm) |
| `mkango-land-azoty` | mkango-pulawy | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://www.sec.gov/Archives/edgar/data/2052373/000121390026116017/ea0271516-18.htm) |
| `mkango-parent-offtake-right-2026` | mkango-pulawy | confirmed | today | Right. The agreement exists only in agreed form. | [source](https://www.sec.gov/Archives/edgar/data/2052373/000121390026116017/ea0271516-18.htm) |
| `fx-pln-usd-2026-07-01` | coal-washing-magnetite | confirmed | today | Right. 4.2958 / 1.1383 = 3.774. | [source](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/ert_bil_eur_d?format=JSON&statinfo=AVG&unit=NAC&currency=PLN&currency=USD&sinceTimePeriod=2026-06-30&untilTimePeriod=2026-07-02) |
| `realloys-country` | re-alloys-ferrochrome | confirmed | today | Same as in the register extract. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0001270289?rejestr=P&format=json) |
| `polvolt-country` | polvolt-partner | confirmed | today | Same as in the register extract. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0001071136?rejestr=P&format=json) |
| `wsg-country` | wsg-black-mass | confirmed | today | Same as in the register extract. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000343625?rejestr=P&format=json) |
| `fenix-country` | fenix-tin | confirmed | today | Same as in the register extract. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000158739?rejestr=P&format=json) |
| `virtus-country` | virtus-heaps | confirmed | today | Same as in the register extract. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000290409?rejestr=P&format=json) |
| `tdm-country` | tdm-urban-mining | confirmed | today | Same as in the register extract. | [source](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000421128?rejestr=P&format=json) |
| `wsg-feed-shortage-2025` | wsg-black-mass | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/fabryka-pod-wroclawiem-gotowa-na-recycling-elektrykow-problem-w-tym-ze-jest-ich-za-malo/) |
| `wsg-outlook-2026` | wsg-black-mass | confirmed | today | Quote found word for word, and the statement keeps to it. | [source](https://xyz.pl/fabryka-pod-wroclawiem-gotowa-na-recycling-elektrykow-problem-w-tym-ze-jest-ich-za-malo/) |
| `mkango-build-2027` | mkango-pulawy | outdated | saved copy | March 2025 plan to build in 2027 and 2028. Removed. The prospectus of November 2026 has spending in 2028 and 2029. | [source](https://www.biznesradar.pl/a/134301,mkango-zbuduje-rafinerie-metali-ziem-rzadkich-na-terenie-grupy-azoty) |
