# Polish mining and industrial waste sites: fit with fines recovery and ore sorting

Agent: r4-waste-heaps. Date: 28 December 2026. Data file: `research/waste_sites_poland.csv` (43 rows). Second pass: same day.

## Summary

1. **Very few Polish sites suit the group. None is ready to pursue as a deal.** No sizeable Polish chromite tailings or chromite heap was found.
2. **Most Polish tailings are sulphide or coal related.** InverSep is aimed at fine oxide minerals, so they are the wrong material.
3. **Tailings are usually too fine for sensor-based sorting**, which needs pieces of roughly 10 mm and up. At the ZGH Bolesław ponds, 55.6% is below 0.063 mm and only 11.8% is above 0.2 mm.
4. **One site merits a small sample test: the chrome chemical waste heap at Alwernia.** Papers are reported to give over 3 million t, with up to 15% Cr2O3. **The second pass could not open any of them, so these numbers are still unverified.** It also holds toxic hexavalent chromium, and nobody has shown that the chromium sits in recoverable chromite.
5. **Siechnice, the old ferrochrome slag heap, has probably been largely processed.** It held about 3.5-3.6 million t. A 2018 article says removal was near its end.
6. **Tąpadła has the right mineral but no scale:** about 3,500 t of ore mined in 1890-1943.
7. **Spent foundry chromite sand is real but small, and at least some Polish steel foundries are reported to reclaim it already.** Poland imported only 7,135 t of chromium ore of all kinds in 2025.
8. For sorting, the possible targets are coarse coal waste, old oxidised zinc dumps and magnesite. Each has an established operator, a weak data set, or both.
9. **Evidence limit:** 15 of 43 rows are now labelled `stated`. The other 28 rest at least partly on search summaries and must be checked before the director sees any number from them. The two chromium heaps, Alwernia and Siechnice, are in that group.

## How to read the evidence

- **Full document / register**: I opened and read it. These are the GIOŚ register, gov.pl pages, the court register (KRS) API, Eurostat data and, from the second pass, papers from Polish Academy of Sciences journals, KGHM pages and supplier pages.
- **Search summary only**: I saw a search tool's summary, not the page. These facts are labelled `[unverified]`, even where the source itself is a good one. Links show where to check. In a few cases the summary covered several pages, so the figure may sit on a neighbouring source.
- All sources accessed 28 December 2026.
- In the CSV, each row carries its weakest label. The exception is a `stated` row where a part is marked "search summary only" in the row itself. Fit ratings are my own judgement, `[inferred]` from mineralogy and size.
- Fit values: `test` = worth a sample; `possible` = desk study only; `low`; `none`; `unknown`.
- `tonnage` is in tonnes. It is the last reported total, and may not be what remains today. A blank `tonnage_year` means the source year was not confirmed.
- Coordinates are filled for Żelazny Most only (Wikipedia, search summary only). Town-centre coordinates were left out because they are not the site.

## Findings

### 1. What the official register shows

GIOŚ publishes a national list of closed or abandoned extractive waste facilities that harm, or may harm, the environment. The current list is dated 23 January 2026 and shows the position at 31 December 2025. It has six entries. `[stated]` [GIOŚ register](https://www.gov.pl/attachment/0d881ad3-87d1-4899-88b6-204203356460), filing/register.

| Site | Municipality or address | Tonnes | Material |
|---|---|---|---|
| Pochwacie | Jastrzębie-Zdrój | 64,271,400 | Coal mine rock, washery and flotation waste |
| Kościelniok | Pawłowice | 27,763,368 | Same |
| Hałda 7/4 Słupiec | Nowa Ruda | 15,273,106 | Coal flotation waste, rock with coal |
| Borynia-Jar, pond 6a | Świerklany | 5,134,461 | Coal mine rock, washery and flotation waste |
| Waleska | Łaziska Górne | 4,955,629.75 | Coal mine rock and washery waste |
| Jeziórko sulphur mine | Tarnobrzeg (address) | 23,561 | Sulphur filter cake |

Five of the six are coal and one is sulphur. None is a metal oxide site. This list covers only harmful closed mining sites, so it is not a full inventory. Smelter slag and chemical waste fall outside it. `[inferred]` from the register's scope.

Poland reported 155 extractive waste facilities to the EU for 2014-2017, of which 37 were closed or abandoned. `[stated]` [Report on Directive 2006/21/EC](https://www.gov.pl/attachment/47e5d4f1-a31c-4540-ada6-1d4f47c7d5aa), full document.

The wider PIG-PIB inventory is much larger: 1,382 of the largest heaps, including 788 in Lower Silesia, 187 in Małopolska and 175 in Silesia. `[unverified]` [Interia](https://biznes.interia.pl/gospodarka/news-trwaja-badania-hald-gorniczych-w-polsce-celem-surowce-krytyc,nId,7395455), search summary only.

For the Polish Sudetes, PIG-PIB's HAŁDY database covers 445 former mining and processing sites. Its authors see the best commercial potential in fine coal waste in old ponds around Wałbrzych and Nowa Ruda, not in metal oxides. `[stated]` [Sroga et al. 2018, PIG-PIB authors](https://journals.pan.pl/Content/108551/PDF/Sroga-i-inni.pdf), full document. The [open data portal](https://api.dane.gov.pl/1.4/datasets/1328) now gives 450 objects, but only links to the PIG site, which refuses automated access. `[stated]`

### 2. Chromium-bearing sites

**Alwernia, Małopolska: the only fines candidate of any size**

- Over 3 million t of chromic waste stored over about 50 years. `[unverified]` [Springer paper](https://link.springer.com/article/10.1023/A:1010393405345), search summary only. A later project page says about 2 million t of this waste type is stored in Poland. `[unverified]` [Perfekt S.A.](https://www.perfektsa.com/eng/subsidies-1), search summary only. The two figures are not reconciled.
- Up to 15% Cr2O3. `[unverified]` [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0956053X00000386), search summary only. Up to 2% Cr(VI). `[unverified]` [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0956053X02001149), search summary only.
- Some components of the chromite sinter measure 0.005-0.04 mm. `[unverified]` [Jarosiński 2006](http://www.journalssystem.com/ppmp/pdf-79351-15418?filename=Comparative+properties.pdf), search summary only. That is process sinter, not a size analysis of the heap. FineTech describes InverSep as targeting oxides below 106 microns. `[unverified]` [FineTech](https://finetechminerals.co.za/), search summary only.
- **Published separation results are poor.** Magnetic separation gave a concentrate of at least 20% Cr2O3, at a yield of about 9.5% and a recovery of about 22%. The reject still held 7.74% Cr2O3. Shaking tables reached 25-35% Cr2O3. `[unverified]` [Brożek et al. 2015](https://www.imim.pl/files/archiwum/Vol3A_2015/26.pdf), search summary only.
- These magnetic figures fit together and imply a feed of about 9% Cr2O3. `[inferred]` from yield, grade and reject. At that grade, 3 million t would hold about 270,000 t of Cr2O3. This is a ceiling on content, not a recoverable amount.
- For comparison, foundry chromite sand is specified at about 46% Cr2O3 in the Polish standard. `[unverified]` [Materials 2023](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10095795/), search summary only. No published concentrate comes close.
- Alventa S.A. is registered in Alwernia. Its sole shareholder is Alventa Invest sp. z o.o. `[stated]` [KRS 0000049603](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000049603?rejestr=P&format=json), filing/register.
- Alventa is listed as operating the industrial landfill at 30 September 2025. `[unverified]` [WIOŚ Kraków list](https://krakow.wios.gov.pl/wp-content/uploads/2025/10/Instalacje-IPPC-stan-na-30.09.2025-r.pdf), search summary only. Alventa Invest is reported to belong to the Kermas group, which makes and trades chromium. `[unverified]` [company page](http://www.alwernia.com.pl/forma-wlasnosci), search summary only. The owner therefore knows chromium well.
- Heap upkeep has been a public liability question. A parliamentary query warned that costs could fall on the municipality if the company failed. `[unverified]` [Sejm](https://orka2.sejm.gov.pl/INT7.nsf/main/5D25114A), search summary only.

**Siechnice, near Wrocław: probably too late**

- About 3.6 million t of mainly ferrochrome slag: Cr2O3 0.5-10.5%, plus metallic ferrochrome. `[unverified]` [PIG map notes](http://bazadata.pgi.gov.pl/data/mgsp/txt/mgsp0764.pdf), search summary only.
- Material was turned into aggregate, including for the Wrocław eastern bypass. `[unverified]` [Gazeta Wrocławska](https://gazetawroclawska.pl/bomba-ekologiczna-pod-wroclawiem-material-z-haldy-uzywany-jest-do-budowy-wschodniej-obwodnicy/ar/c1-15475772), search summary only.
- A 2018 article says removal was near its end. `[unverified]` [wDolnymSlasku](http://wdolnymslasku.com/2018/08/05/siechnicki-problem-rozwiazany/), search summary only. A 2019 soil report still describes processing. `[unverified]` [GIOŚ](https://www.gios.gov.pl/images/dokumenty/pms/dane_regionalne/dolnoslaskie/2019/Badania_monitoringowe_gleb_w_wojewodztwie_dolnoslaskim_w_2019_roku.pdf), search summary only. The tonnage left today was not found.
- The operator, "Local Recycling" Center sp. z o.o., is wholly owned by Phoenix Services Polska sp. z o.o. `[stated]` [KRS 0000128474](https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000128474?rejestr=P&format=json), filing/register.

**Smaller or unproven**

- **Łaziska.** The works made ferrosilicon and ferrochrome. `[unverified]` [Wikipedia](https://pl.wikipedia.org/wiki/Huta_%C5%81aziska), search summary only. Slag heap, tonnage and analysis: not found. Do not call it a ferrochrome dump.
- **Tąpadła.** About 3,500 t of ore at 20-38% Cr2O3 was mined on and off from 1890 to 1943. The paper calls this "all the resources at this location". Polish chromitites are podiform and high in aluminium. `[stated]` [Delura 2012](https://www.czasopisma.pan.pl/Content/85631/PDF/art-02-delura.pdf), full document.
- **Braszowice-Brzeźnica.** Chromite fragments lie in weathered cover and on small dumps. The author concludes that both quality and quantity are "insufficient to allow for profitable exploitation". She also cites the national minerals balance: "Polska nie posiada złóż chromitów i obecnie nie ma przesłanek możliwości ich odkrycia" (Poland has no chromite deposits and there are currently no grounds to expect their discovery). `[stated]` [Delura 2012](https://www.czasopisma.pan.pl/Content/85631/PDF/art-02-delura.pdf), full document.
- **Szklary.** The nickel slag dump contains only minor chromite, set in glass and silicates. `[unverified]` [Kierczak et al.](https://www.researchgate.net/publication/250273860_The_mineralogy_and_weathering_of_slag_produced_by_the_smelting_of_lateritic_Ni_ores_Szklary_Southwestern_Poland), search summary only. Nickel grade is disputed: about 1% in the [press](https://nettg.pl/gornictwo/80910/szklana-gora-czeka-na-zdobywce-) and about 0.25% in a [review](https://www.researchgate.net/publication/351526078_Szklary_nickel_deposit_-_a_review_and_introduction_to_attempts_in_hydrometallurgical_processing). `[unverified]`, search summary only.
- **Tannery waste.** Lubartów received about 200,000 t at 5-10% Cr2O3 in 1970-1994. `[unverified]` [study](https://agro.icm.edu.pl/agro/element/bwmeta1.element.agro-article-a78596ee-b823-4dc2-890f-fdd4d30b9da5/c/The_estimation_of.pdf), search summary only. "Cr2O3" here is a way of reporting chromium. The chromium is bound in organic waste, so it is not chromite. `[inferred]` from the tanning process. Polish research recovers it by thermal hydrolysis and membranes for reuse in tanning. `[stated]` [NCBR](https://www.gov.pl/web/ncbr/new-valorisation-pathway-for-chromium-tanned-leather-residues-by-a-combination-of-protein-extraction-chrome-recovery-and-biogas-production), full document.

### 3. Large sites that do not fit

| Site | Key facts | Why not |
|---|---|---|
| Żelazny Most (KGHM) | 652 million m3 of tailings in September 2020 `[stated]` [Łydżba et al. 2022](https://journals.pan.pl/Content/122753/PDF/art29_int.pdf). 28.7 Mt received in 2022, of which 64% was used to build and seal the site; about 2,100 ha `[stated]` [KGHM report 2022](https://raportcsr2022.kghm.com/en/our-impact-on-the-environment/circular-economy/). 63-90% below 0.06 mm `[unverified]` [2000 paper](https://yadda.icm.edu.pl/baztech/element/bwmeta1.element.baztech-article-AGHT-0006-0011/c/Inz_Miner_2000_1_03.pdf) | Copper tailings; far too fine to sort |
| ZGH Bolesław ponds | About 42 Mt by 2005, on 110 ha. 34.3% below 0.025 mm, 55.6% below 0.063 mm, 11.8% above 0.2 mm. Mainly dolomite `[stated]` [Wdowin and Gruszecka 2012](https://www.czasopisma.pan.pl/Content/85710/PDF/wdowin-gruszecka.pdf). Later total about 60 Mt `[unverified]` [paper](https://geojournals.pgi.gov.pl/pg/article/download/29823/21465/47243). Tailings re-floated since 2016-2017 `[unverified]` [ZGH, 2026](https://www.ilzsg.org/wp-content/uploads/5.MEETINGS%20PRESENTATIONS/20261015_ZGH_ILZSG.pdf) | Sulphide-carbonate; owner already reprocesses |
| Trzebionka pond | About 32 Mt `[unverified]` [thesis](https://repozytorium.biblos.pk.edu.pl/redo/resources/26546/file/suwFiles/NowakA_EkologicznoTechniczne.pdf) | Same material type |
| Miasteczko Śląskie | Slag tonnage not found | Zinc-lead slag, not chromite |
| Złoty Stok | About 1.5 Mt of waste `[unverified]` [paper](https://znigsme.min-pan.krakow.pl/pdf-121410-49777?filename=49777.pdf). Metal recovery from some heaps could pay once concentrate treatment is worked out `[stated]` [Sroga et al. 2018, PIG-PIB authors](https://journals.pan.pl/Content/108551/PDF/Sroga-i-inni.pdf) | Arsenic minerals, toxic, some protected land |
| Krobica-Gierczyn | About 5.5 Mt of ore at 0.5% Sn `[unverified]` [PIG](https://www.pgi.gov.pl/en/mineral-resources/metallic-minerals/13963-tin-ores.html) | Fine cassiterite is an oxide, but this is unmined, sub-economic ore, not waste. Metal minerals in the old dumps have no economic significance `[stated]` [Sroga et al. 2018, PIG-PIB authors](https://journals.pan.pl/Content/108551/PDF/Sroga-i-inni.pdf) |
| Górka quarry, Trzebinia | About 1 Mt of alumina and cement waste, with leachate at pH 12-14 `[stated]` [Kowalski et al. 2007](https://czasopisma.pan.pl/Content/123249/PDF/7_AE_VOL_33_3_2007_Kowalski_Protection.pdf) | Alkaline liability; no chromite reported |
| Miedzianka copper dumps | About 35 ha of old slag and tailings `[stated]` [Kierczak et al. 2010](https://journals.pan.pl/Content/122841/PDF/12_AE_VOL_36_3_2010_Kierczak_Pyrometallurgical.pdf) | Copper sulphide waste; heaps largely dismantled |
| Wieściszowice pyrite dump | "Several million" tonnes `[stated]` [Sroga et al. 2018, PIG-PIB authors](https://journals.pan.pl/Content/108551/PDF/Sroga-i-inni.pdf) | Sulphide; pollutes soil and water |
| Police phosphogypsum | 82.8 Mt in 2010 `[unverified]` [WIOŚ](https://wios.szczecin.pl/WIOSFiles/file/Informacja_o_stanie_srodowiska_w_powiecie_polickim_w_2010_roku.pdf) | Calcium sulphate |
| Wizów phosphogypsum | About 5 Mt, or 2 Mt in another source; 8,280 t rare earths `[unverified]` [2025 review](https://journals.anstar.edu.pl/index.php/sti/en/article/view/715) | Needs chemical leaching |
| Kraków steel slag | About 20 Mt, old figure `[unverified]` [Dziennik Polski](https://dziennikpolski24.pl/znikajaca-halda/ar/c3-2247610) | Already crushed for aggregate; magnets recover the scrap |

All `[unverified]` entries in this table are search summary only.

### 4. Sensor-based sorting: three desk-study ideas

- **Coal mine heaps.** Upper Silesia has more than 220 heaps, on over 4,000 ha, holding over 500 Mt. `[stated]` [Probierz et al. 2017](https://min-pan.krakow.pl/wp-content/uploads/sites/4/2017/12/03-probierz-i-in.pdf), full document. Average coal content is put at 8-15%, with up to 30% in old heaps. `[unverified]` [nettg](https://nettg.pl/gornictwo/190789/odzyskiwanie-z-hald-ma-gleboki-sens), search summary only. Haldex and the mining companies already work here. Size data was not found. Fires, land claims and policy pressure on coal are obvious risks. `[inferred]`
- **Oxidised zinc-lead ore on old mine dumps.** About 9.64 Mt holding 447,200 t zinc and 88,000 t lead. `[unverified]` [Rudy cynku i ołowiu](https://www.researchgate.net/publication/348336748_82_Rudy_cynku_i_olowiu_Zinc_and_Lead_Ores), search summary only. That is about 4.6% zinc. `[inferred]` by division. It is a prognostic estimate spread over many dumps, with no size data.
- **Magnesite at Grochów-Braszowice.** The operator already uses optical sorting. The processing dump holds over 40% MgO. `[unverified]` [Wrocław University of Technology report](https://umwd.dolnyslask.pl/fileadmin/user_upload/Gospodarka/zdjecia/2018-06-27_Raport_koncowy_UMWD.pdf), search summary only. This shows sorting works locally, but the obvious customer already has it.

### 5. Spent foundry chromite sand

**Who uses it.** Steel foundries use chromite as facing sand because it withstands more heat than quartz. The supplier Prodlew lists chromite recovery installations at:

| Location | Installed |
|---|---|
| Elbląg | 2006 |
| Ozimek (the Huta Małapanew site) | 2006-2007 |
| HSW Odlewnia, Stalowa Wola | 2011-2013 |
| Pioma, Piotrków Trybunalski (two lines) | 2013-2014 |

`[unverified]` [Prodlew references](http://www.prodlew.com.pl/sr_executions.php), search summary only. Whether each still runs was not checked. Poland had 35 steel foundries in 2024. `[unverified]` [Magazyn Przemysłowy](https://magazynprzemyslowy.pl/artykuly/odlewnictwo-i-obrobka-cieplna-metali-2026-rynek-szuka-nowej-rownowagi), search summary only.

**Proof of current use.** Huta Małapanew in Ozimek took 16 batches of fresh chromite sand from two suppliers in six months. Average grain size was 0.25-0.35 mm, at 47.8-48.5% Cr2O3. Six of the 16 batches were judged unacceptable; all six failed the limit on quartz grains. `[stated]` [Wróbel et al. 2024](https://czasopisma.pan.pl/Content/133698/AFE%204_2024_04.pdf), full document. The batch tonnage is not given.

**How much there is.** No source gives chromite sand use or waste by foundry. Trade data gives a hard ceiling. Polish imports of chromium ores and concentrates (CN 2610), which include chromite sand:

| Year | Imports, t | Value, EUR | Exports, t |
|---|---|---|---|
| 2021 | 9,265 | 3,146,296 | 13 |
| 2022 | 12,957 | 5,891,594 | 496 |
| 2023 | 11,308 | 5,684,238 | 305 |
| 2024 | 4,699 | 2,610,249 | 2,115 |
| 2025 | 7,135 | 4,185,459 | 292 |

`[stated]` [Eurostat Comext DS-045409](https://ec.europa.eu/eurostat/api/comext/dissemination/sdmx/2.1/data/DS-045409/A.PL..26100000..?startPeriod=2021&format=SDMX-CSV), register. I added the EU and non-EU totals.

- The figure covers all uses, including refractories and chemicals. Foundries are only a part. `[inferred]` from the scope of the code.
- A 2013 breakdown of Polish chromite use gives refractories 35%, chemicals 34% and ferrochrome 31%. It shows no separate foundry share. `[stated]` [Kulczycka (ed.) 2016](https://min-pan.krakow.pl/wydawnictwo/wp-content/uploads/sites/4/2020/10/Surowce-kluczowe-2016-2.pdf), full document. This suggests foundry use was small then, or was counted elsewhere. `[inferred]`
- So yearly foundry chromite losses cannot be far above 7,000-13,000 t, and are probably at most a few thousand tonnes, because other uses take a share. `[inferred]` The average 2025 import value was about EUR 587/t. `[inferred]` by division. Even all imports together were worth only EUR 4.2 million.

**Current reclamation.** Prodlew quotes at least 80% chromite recovery, and 90% at Stalowa Wola. `[unverified]`, supplier claims, search summary only. Other work is less positive:

- Chromite in circulating sand ranges from a few to several per cent. More than about 2% causes casting defects, so foundries have their own reason to remove it. A two-drum magnetic line recovers chromite with at most 2% impurities. However, such equipment is far too small to clean the whole sand circuit. Reclaimed chromite usually needs 30-60% fresh chromite added. `[stated]` [Ignaszak and Prunier 2016](https://www.czasopisma.pan.pl/Content/101915/PDF/afe-2016-0071.pdf), full document. The plant data come from a French foundry group, not from Poland.
- **Reclaimed sand keeps its grade but loses performance.** A Gliwice study found 45.67% Cr2O3 in reclaimed sand against 45.68% in fresh sand. But iron particles on the grains cut the sintering temperature from about 1,450 °C to about 800 °C. `[stated]` [Stec et al. 2017](https://journals.pan.pl/Content/102017/PDF/afe-2017-0060.pdf), full document. So the value to add is cleaning, not upgrading the chromium grade. `[inferred]`
- Tests on sand from Ozimek found mechanical reclamation only partly effective, and advised heat treatment first. A 50% share of reclaimed sand matched fresh sand in strength. `[unverified]` [Materials 2023](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10095795/), search summary only.
- One recent study found a waste furan sand with 24.99% Cr2O3 and suggested magnetic recovery. `[unverified]` [Materials](https://www.mdpi.com/1996-1944/19/23/5000), search summary only. Its country of origin was not confirmed.
- In an old foundry dump case, magnetic slag overlapped with chromite and made separation hard. `[unverified]` [Dobbins et al. 2007](https://www.saimm.co.za/Conferences/HMC2007/197-204_Dobbins.pdf), search summary only.

**Assessment.** This is a genuine chromite stream, but it is not a plant-scale feed. The only part that might suit InverSep is reclamation dust and broken grains. Spent sand is far below 10 mm, so sorting does not apply. `[inferred]`

### 6. Policy

- The government adopted the National Programme for the Exploration of Critical Raw Materials on 2 September 2026, at PLN 185.698 million for 2026-2033. `[stated]` [gov.pl](https://www.gov.pl/web/climate/the-government-has-adopted-the-programme-to-enhance-polands-energy-security), full document.
- The 2025 ministry briefing said the draft programme does **not** cover heaps: "nie objęto nim hałd odpadów jako potencjalnych źródeł surowców krytycznych" (waste heaps as potential sources of critical raw materials were not included). A database of closed heaps was planned under a separate bill. `[stated]` [MKiŚ briefing, June 2025](https://www.gov.pl/attachment/bfecbd8c-4464-46b5-9097-245b33446540), full document.
- That bill (UC83) was still in final government agreement on 13 May 2026. `[stated]` [MKiŚ letter](https://www.gov.pl/attachment/3db636f0-ab6c-48a4-a1da-508ff82cf37a), full document. Its status since then was not checked.

## So what for the group

- **FineTech / InverSep:** do not present Poland as a chromite tailings opportunity. The one sensible step is a low-cost question to Alventa: is there a recent heap assay, and can a small sample be tested?
  - **Stop at once if** most chromium is not in free chromite grains, if Cr(VI) handling makes transport or processing impractical, or if the owner will not share the liability position.
  - A route that charges a fee for cleaning up the waste may matter more than chromite sales. `[inferred]` from the low concentrate grades.
- **AST (sorting):** no Polish heap is ready. If the director wants an idea, start with a paper review of the oxidised zinc dumps.
- **Acrux Trading:** foundries look more useful as **buyers** of fresh chromite sand than as a source of waste. The named foundries make a short call list.
- **Xcelsior Capital:** nothing here supports a financing. No site has a resource statement, a flowsheet and a willing owner together.

## Open questions and gaps

**Must check first**
1. Alwernia: chromium by mineral, heap size distribution, Cr(VI), current tonnage, any remediation plan and legal liability. Start with Brożek et al. 2015, opened by hand.
2. Siechnice: tonnage left. Ask the municipality or the Lower Silesian marshal's office.
3. Foundries: yearly fresh chromite use, dust tonnage and Cr2O3 in the dust.
4. Łaziska and Miasteczko Śląskie: any slag heap tonnage or permit.

**Not found:** per-site coordinates (except Żelazny Most), many owners, particle size for most heaps, and any Polish waste dump described as a chromite resource. Voivodeship heap registers and individual environmental decisions were not opened. Coverage is therefore a selection, not a census. A blank means "not found", not "none".

**Access problems**
- `www.pgi.gov.pl` and `midas.pgi.gov.pl` returned an anti-bot challenge or a 403 error. I did not try to get round it. MIDAS and the mineral resources balance were **not** consulted.
- The web fetch tool reached no site in this session. Only hosts on the allowed list could be opened, from Bash. Springer, ScienceDirect, imim.pl, NCBI and most Polish news and local government sites were therefore not opened.
- Second-pass refusals are listed in the "Second pass" section below.
- `www.wnp.pl` bars Claude agents and curl in robots.txt. I downloaded one article (on the Siechnice heap) in the same step as that check. I deleted it unread and used nothing from it. No further wnp.pl requests were made by this agent.
- No page contained instructions aimed at an AI agent, as far as I saw.

## Second pass

Date: 28 December 2026. Aim: replace search summaries with documents actually opened.

**What changed, by priority**

| Priority | Result |
|---|---|
| 1. Alwernia | **No progress on the main numbers.** No document giving tonnage, Cr2O3 grade, mineral form, size or Cr(VI) could be opened. The owner is confirmed from the court register (first pass). A remediation plan was not found. |
| 2. Foundry chromite | Improved. Four papers opened. They confirm current use at Ozimek, the grade of reclaimed sand and its main fault. Polish tonnage and measured recovery at a Polish plant: not found. Recovery rates of 80-90% remain supplier claims. |
| 3. Siechnice and Łaziska | **No progress.** Remaining tonnage: not found. The Polish Academy of Sciences slag review covers five Silesian smelting sites, and neither is among them. A paper with "Łaziska" in its title is about power station ash. |
| 4. Largest sites | Improved. Żelazny Most, ZGH Bolesław and the Silesian coal total now rest on opened documents. |

**CSV changes.** Nine more rows are `stated`: five upgraded and four added (Miedzianka, Wieściszowice, Górka and the Silesian coal total). The ZGH Bolesław tonnage changed from about 60 Mt (search summary) to 42 Mt in 2005 (opened paper). The lower figure is older, not a correction. The coal total overlaps the single coal heaps, so do not add them together.

**Corrected wording.** The first pass said magnetic separation of chromite was "far too inefficient". The paper actually says it works on the stream it treats, but is too small to clean the whole sand circuit.

**The conclusion does not change.** The new evidence makes the Polish chromite case weaker, not stronger. Foundries want cleaner chromite sand, which supports the sales idea for Acrux Trading: six of 16 fresh batches at one foundry failed its quality test. `[inferred]` from [Wróbel et al. 2024](https://czasopisma.pan.pl/Content/133698/AFE%204_2024_04.pdf). One plant is not a market study.

**Refused or unreachable in this pass**

- `www.mdpi.com`: 403 error, even for robots.txt.
- `yadda.icm.edu.pl` and `foundry-planet.com`: robots.txt bars Claude. Not opened.
- `journals.pan.pl` page for Brożek et al. 2015, the key Alwernia separation paper: returned a browser-check puzzle instead of the paper. I did not solve it or look for another copy.
- `delibra.bg.polsl.pl`: connection reset twice.
- `circulareconomy.europa.eu`: robots.txt gives mixed rules for AI agents. I chose not to open it.
- `www.pgi.gov.pl` and `midas.pgi.gov.pl`: refused in the first pass and left alone.
- Opened with nothing useful on chromite recovery: [Sibelco](https://www.sibelco.com/en/materials/chromite) and [Cremer Erzkontor, Hamm](https://processing.erzkontor.com/en/services/grinder-plant-hamm/). Hamm (Germany) dries chrome ore sand and offers to process customers' production waste. `[stated]` `www.ha-group.com` was not opened.

**Next step.** Someone with library access should open Brożek et al. 2015 and the three Alwernia papers linked in section 2. That is a short task and decides whether the site deserves a call.
