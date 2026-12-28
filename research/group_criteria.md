# Group criteria: what makes an opportunity attractive, per business

Agent: group-strategy research agent. Date: 28 December 2026. Evidence and deal log: `group-strategy.md`.

## Summary

- Four rubrics, one per business: Acrux Trading, Xcelsior Capital, FineTech, AST. Each adds up to 100 points.
- Every criterion is marked `[stated]` or `[inferred]`, with its basis.
- **No business publishes a ticket size.** All size ranges are inferred from named deals.
- **All point weights and score bands are my proposal** `[inferred]`. No source gives weights. Tune them with the board member.
- FineTech and AST must be scored apart. One needs particles below 0.1 mm, the other needs lumps above about 10 mm.
- Unknown is not zero. Score what is known, and show how much is known.

## Findings: shared rules for the code

### Input fields

| Field | Type | Allowed values or unit |
|---|---|---|
| `commodity` | list | lower-case names, as in the tables below |
| `stage` | enum | `exploration`, `pfs`, `dfs`, `construction`, `restart`, `expansion`, `operating`, `closed_waste` |
| `past_producer` | true/false | the site has produced before |
| `trading_product` | enum | `regular`, `one_off` |
| `role` | enum | `producer`, `processor`, `recycler`, `buyer`, `waste_owner` |
| `funding_need_usd_m` | number | US$ million sought from the group, not total project cost |
| `months_to_first_sale` | number | from today |
| `offtake_status` | enum | `free`, `part_free`, `committed`, `unknown` |
| `security_available` | enum | `senior`, `junior`, `none`, `unknown` |
| `cofunding` | enum | `awarded`, `applied`, `none`, `unknown` |
| `particle_p80_um`, `top_size_mm` | number | measured size only |
| `mineral_class` | enum | `oxide`, `sulphide`, `silicate`, `carbonate`, `coal`, `metal_slag`, `unknown` |
| `density_gap` | number | target mineral density minus waste density, g/cm3 |
| `feed_grade_pct` | number | target oxide or metal, with its name |
| `tonnage_t`, `arisings_tpa` | number | tonnes in the heap; tonnes a year of new material |
| `host_solvent` | enum | `yes`, `no`, `unknown` |

### Scoring logic

1. Run the gates first. Gates G1 to G4 apply to all; deal-breakers apply to one business. `FAIL` sets that business score to 0 and shows the reason. `CAP n` limits it to n.
2. Add points for each known criterion. Half points if the input is inferred, not stated by a source. This matches `inferred_signal_factor: 0.5` in `config.yaml`.
3. `score = 100 x points earned / points available on known fields`.
4. `completeness = points available on known fields / 100`. Below 0.5, cap the score at 50 and label it "needs data".
5. Bands: 70 and over = approach now; 50 to 69 = get missing facts; below 50 = watch. `[inferred]`, my proposal.
6. If finance and trade both score 60 or more on one lead, flag it "Larvotto pattern". Basis: Acrux and Xcelsior both seek finance tied to trading rights [stated] [qa](https://acruxresources.co.za/qa-xcelsior-aims-to-derisk-minor-metals-investment/), [r23](https://acruxresources.co.za/2023-in-review-looking-forward/); full document (company or official page), 28 Dec 2026

### Gates for every business

| ID | Gate | Test | Result | Label and basis | Source, evidence, accessed |
|---|---|---|---|---|---|
| G1 | Sanctions, forced labour or conflict mineral concern | open finding | FAIL | [stated]: Xcelsior cites OECD due diligence guidance, IFC standards and modern slavery law. Making it a hard stop is [inferred] | [xc](https://xcelsiorcapital.com/); full document (company or official page), 28 Dec 2026 |
| G2 | All output already committed to another trader | `offtake_status = committed` | CAP 25 for Trading and Xcelsior | [inferred]: trading rights are the point of the deals | [xc](https://xcelsiorcapital.com/), [at](https://acruxresources.co.za/acrux-trading/); full document (company or official page), 28 Dec 2026 |
| G3 | No named owner or legal right to the material | owner unknown | CAP 40 | [inferred]: Larvotto needed a charge over all assets; hosts must supply material | [ar24](https://www.larvottoresources.com/wp-content/uploads/2025/03/61258016-1.pdf); filing/register, 28 Dec 2026; [ft](https://finetechminerals.co.za/); full document (company or official page), 28 Dec 2026 |
| G4 | Exploration only | `stage = exploration` | CAP 20 for Trading, FineTech and AST. CAP 30 for Xcelsior, tag "advisory only" | [inferred]: Rimfire is an advisory mandate, Glen Lyon a free carry | [rim](https://xcelsiorcapital.com/rimfire-appoints-xcelsior-scandium-funding-marketing-advisor/); full document (company or official page), 28 Dec 2026; [wg](https://www.westerngoldexploration.com/wp-content/uploads/WGLD_Q2_June_30_2026_MDA_vFinal.pdf); filing/register, 28 Dec 2026 |

## 1. Acrux Trading

Purpose: buy or place physical tonnes. Size means the value of stock or prepayment outstanding, not project cost.

| ID | Criterion | Test and points | Max | Label and basis | Source, evidence, accessed |
|---|---|---|---|---|---|
| T1 | Commodity | Chrome ore, manganese ore, vanadium products, antimony, magnesium = 25. Coal = 12. Ferroalloys, tungsten, titanium, molybdenum, niobium, tantalum, graphite, bismuth and other Wogen lines = 18. Other = 0 | 25 | First list and coal [stated] by Acrux Trading; other lines [stated] by Wogen. Lower coal score [inferred]: Wogen's lists omit coal | [at](https://acruxresources.co.za/acrux-trading/), [wore](https://www.wogen.com/metals-minerals/ores-concentrates/), [wfa](https://www.wogen.com/metals-minerals/ferro-alloys/), [wcm](https://www.wogen.com/metals-minerals/critical-metals/); full document (company or official page), 28 Dec 2026 |
| T2 | Deal type | Free offtake or regular supply = 20. Confirmed regular buyer = 20. One-off lot = 8 | 20 | [stated] preference for longer-term flow over opportunistic trades | [r20](https://acruxresources.co.za/2020-our-year-in-review/); full document (company or official page), 28 Dec 2026 |
| T3 | Stage and time to revenue | Selling now or within 6 months = 15. 7 to 12 = 10. 13 to 24 = 5. Over 24 = 0 | 15 | [inferred]: bank debt is short term; receivables averaged 17 days | [wl](https://find-and-update.company-information.service.gov.uk/company/06949664/filing-history); filing/register, 28 Dec 2026 |
| T4 | Working capital per position, US$m | 0.5 to 5 = 15. Above 5 to 10 = 10. Above 10 to 15 = 5. Below 0.5 = 5. Above 15 = 0 | 15 | [inferred] from Aterian (about 2.2 over six months), Magrathea (up to 10, search summary only), Larvotto 2026 (15). Joint venture sizes not public | [ater](https://www.investegate.co.uk/announcement/rns/aterian--atn/interim-results-for-six-months-ended-30-june-2026/9798643), [pre](https://www.larvottoresources.com/wp-content/uploads/2026/11/61355544.pdf); filing/register, 28 Dec 2026; [mag](https://projectblue.com/blue/news-analysis/1402/magrathea-metals-secures-offtake-and-funding-with-wogen-resources); search summary only, 28 Dec 2026 |
| T5 | Structure | Exclusive marketing = 10. Profit share or prepayment for supply = 8. Spot = 3 | 10 | [stated] deal forms at Larvotto and Aterian | [l1](https://www.larvottoresources.com/wp-content/uploads/2024/12/61241120.pdf); filing/register, 28 Dec 2026; [wat](https://www.wogen.com/articles/wogen-and-aterian-plc-join-together-in-a-profit-sharing-agreement/); full document (company or official page), 28 Dec 2026 |
| T6 | Geography | Source or buyer in Africa, Europe, Türkiye, Asia, Australia or North America with a workable route = 10. Route unclear = 4 | 10 | [stated] offices and sourcing regions; scoring [inferred] | [wabout](https://www.wogen.com/about/), [wore](https://www.wogen.com/metals-minerals/ores-concentrates/); full document (company or official page), 28 Dec 2026 |
| T7 | Product proof | Assay and specification seen = 5 | 5 | [inferred]: concentrate is paid on grade and penalties | [l1](https://www.larvottoresources.com/wp-content/uploads/2024/12/61241120.pdf); filing/register, 28 Dec 2026 |

**Risk appetite:** low to moderate. Short exposure backed by goods. [inferred] from short bank debt and quick receivables [wl](https://find-and-update.company-information.service.gov.uk/company/06949664/filing-history); filing/register, 28 Dec 2026

**Deal-breakers**

| ID | Test | Result | Label and basis |
|---|---|---|---|
| T-X1 | Bulk copper, zinc, aluminium or iron ore only | CAP 20 | [inferred]: absent from the lists in T1 |
| T-X2 | Needs South African chrome ore export, with no permit plan | CAP 60, tag "export rule risk" | [inferred] from the draft control. Not confirmed in force [itac](https://itac.org.za/government-initiates-control-measures-for-chrome-ore-exports-to-revitalise-local-industry/); full document (company or official page), 28 Dec 2026 |
| T-X3 | Buyer has its own captive mine supply of the same material | CAP 30 | [inferred]: no gap for a trader to fill |

## 2. Xcelsior Capital

Purpose: small, senior, secured money that wins long-term sales rights for Wogen.

| ID | Criterion | Test and points | Max | Label and basis | Source, evidence, accessed |
|---|---|---|---|---|---|
| X1 | Commodity | Tier 1 = 20: antimony, tungsten, vanadium, chrome, magnesium, tin, mineral sands, graphite. Tier 2 = 14: lithium, manganese, nickel, titanium, molybdenum, niobium, silicon, bismuth, indium, rare earths, tantalum, industrial minerals. Tier 3 = 8: gallium, germanium, scandium; cobalt = 14 if recycled, 8 if mined. Other = 0 | 20 | Tier 1 [stated] as on the radar, plus graphite from a done deal. Tier 2 [stated] on the site. Tier 3: named in the interview or a mandate. Tier order [inferred] | [qa](https://acruxresources.co.za/qa-xcelsior-aims-to-derisk-minor-metals-investment/), [xc](https://xcelsiorcapital.com/), [ig](https://xcelsiorcapital.com/xcelsior-cornerstones-international-graphite-placement/), [rim](https://xcelsiorcapital.com/rimfire-appoints-xcelsior-scandium-funding-marketing-advisor/); full document (company or official page), 28 Dec 2026 |
| X2 | Trading right available | Free = 20. Part free = 12. Unknown = no score, mark as missing | 20 | [stated]: finance is given in return for trading rights | [xc](https://xcelsiorcapital.com/), [qa](https://acruxresources.co.za/qa-xcelsior-aims-to-derisk-minor-metals-investment/); full document (company or official page), 28 Dec 2026 |
| X3 | Ticket, US$m | 2 to 8 = 15. 1 to under 2 = 8. Above 8 to 15 = 10, tag "Wogen or co-investor needed". Above 15 to 25 = 4, tag "syndicate". Below 1 or above 25 = 0 | 15 | [inferred]: 4.0 (Larvotto loan), 8 (its first term sheet, search summary only), 10 (Magrathea, search summary only), 15 (Wogen, Nov 2026). Xcelsior cash was only 2.2 | [l1](https://www.larvottoresources.com/wp-content/uploads/2024/12/61241120.pdf), [pre](https://www.larvottoresources.com/wp-content/uploads/2026/11/61355544.pdf), [xl](https://find-and-update.company-information.service.gov.uk/company/14516836/filing-history); filing/register, 28 Dec 2026; [mag](https://projectblue.com/blue/news-analysis/1402/magrathea-metals-secures-offtake-and-funding-with-wogen-resources); search summary only, 28 Dec 2026 |
| X4 | Stage | Use the study stage until a build or restart decision is made. Restart, construction or expansion under way = 15. Operating with a working capital need = 15. DFS = 12. PFS with past production = 10. PFS new site = 4 | 15 | Entering production, expansion and plants [stated]. PFS score [inferred]: Larvotto closed before its DFS, but on a former mine | [qa](https://acruxresources.co.za/qa-xcelsior-aims-to-derisk-minor-metals-investment/); full document (company or official page), 28 Dec 2026; [l1](https://www.larvottoresources.com/wp-content/uploads/2024/12/61241120.pdf); filing/register, 28 Dec 2026 |
| X5 | Time to first sale, months | 0 to 12 = 10. 13 to 24 = 8. 25 to 36 = 3. Over 36 = 0 | 10 | [inferred]: Larvotto took about 22 months from drawdown to first shipment. "Rapid return of capital" is [stated] | [ar24](https://www.larvottoresources.com/wp-content/uploads/2025/03/61258016-1.pdf), [q3](https://www.larvottoresources.com/wp-content/uploads/2026/10/61352918-1.pdf); filing/register, 28 Dec 2026; [xc](https://xcelsiorcapital.com/); full document (company or official page), 28 Dec 2026 |
| X6 | Security | Senior charge possible = 10. Junior = 3. None = 0 | 10 | [stated]: senior secured; Larvotto gave a charge over all assets | [qa](https://acruxresources.co.za/qa-xcelsior-aims-to-derisk-minor-metals-investment/); full document (company or official page), 28 Dec 2026; [ar24](https://www.larvottoresources.com/wp-content/uploads/2025/03/61258016-1.pdf); filing/register, 28 Dec 2026 |
| X7 | Public or larger money alongside | Awarded grant, loan or anchor investor = 5. Applied = 2 | 5 | Public-private deals an "absolute must" [stated]. Refinancing by a bond repaid Larvotto [stated] | [qa](https://acruxresources.co.za/qa-xcelsior-aims-to-derisk-minor-metals-investment/); full document (company or official page), 28 Dec 2026; [ar25](https://www.larvottoresources.com/wp-content/uploads/2026/03/61318551.pdf); filing/register, 28 Dec 2026 |
| X8 | Geography | EU, UK, Australia, Canada, USA = 5. Southern Africa, Rwanda, Türkiye = 4. Other = 2 | 5 | [inferred] from past deals and the focus on supply chains moving away from China | [qa](https://acruxresources.co.za/qa-xcelsior-aims-to-derisk-minor-metals-investment/), [ig](https://xcelsiorcapital.com/xcelsior-cornerstones-international-graphite-placement/); full document (company or official page), 28 Dec 2026; [l1](https://www.larvottoresources.com/wp-content/uploads/2024/12/61241120.pdf), [ater](https://www.investegate.co.uk/announcement/rns/aterian--atn/interim-results-for-six-months-ended-30-june-2026/9798643); filing/register, 28 Dec 2026 |

**Structure to propose** (not scored)

| Term | Suggested range | Label and basis |
|---|---|---|
| Instrument | Senior secured loan or prepayment with offtake; small equity as an extra | [stated] [qa](https://acruxresources.co.za/qa-xcelsior-aims-to-derisk-minor-metals-investment/), [ig](https://xcelsiorcapital.com/xcelsior-cornerstones-international-graphite-placement/); full document (company or official page), 28 Dec 2026 |
| Rate | 12% a year fixed was charged. Use 11% to 15% for modelling | 12% [stated] [ar24](https://www.larvottoresources.com/wp-content/uploads/2025/03/61258016-1.pdf); filing/register, 28 Dec 2026. Range [inferred] around one data point |
| Equity extra | Up to about 15% of the loan in shares | [inferred]: US$0.6m nominal on US$4.0m [ar24](https://www.larvottoresources.com/wp-content/uploads/2025/03/61258016-1.pdf); filing/register, 28 Dec 2026 |
| Loan term | 1 to 4 years; interest may roll up for up to 2 years | [stated] in two deals: 12 months and 4 years [pre](https://www.larvottoresources.com/wp-content/uploads/2026/11/61355544.pdf), [ar24](https://www.larvottoresources.com/wp-content/uploads/2025/03/61258016-1.pdf); filing/register, 28 Dec 2026 |
| Offtake term | 5 to 7 years | 7 years [stated] [l1](https://www.larvottoresources.com/wp-content/uploads/2024/12/61241120.pdf); filing/register, 28 Dec 2026. 5 years from a non-binding lithium deal [an](https://news.metal.com/newscontent/104125085-smm-analysis-anson-signs-mou-with-wogen-xcelsior-on-green-river-lithium-offtake); search summary only, 28 Dec 2026 |
| Total return | About 20% of the loan earned in 8 months at Larvotto | [inferred], own sum; one case, not a target [ar24](https://www.larvottoresources.com/wp-content/uploads/2025/03/61258016-1.pdf), [ar25](https://www.larvottoresources.com/wp-content/uploads/2026/03/61318551.pdf), [x1](https://find-and-update.company-information.service.gov.uk/company/15307351/filing-history); filing/register, 28 Dec 2026 |

**Risk appetite:** moderate to high on technical and start-up risk, low on security and market route. [inferred]: it lent before the feasibility study, but took all-asset security and a sure buyer [l1](https://www.larvottoresources.com/wp-content/uploads/2024/12/61241120.pdf), [ar24](https://www.larvottoresources.com/wp-content/uploads/2025/03/61258016-1.pdf); filing/register, 28 Dec 2026

**Deal-breakers**

| ID | Test | Result | Label and basis |
|---|---|---|---|
| X-X1 | Owner refuses any offtake or marketing right | FAIL | [inferred] from the stated model [xc](https://xcelsiorcapital.com/); full document (company or official page), 28 Dec 2026 |
| X-X2 | Existing lender holds all security and will not share | CAP 35 | [inferred] from the senior secured model [qa](https://acruxresources.co.za/qa-xcelsior-aims-to-derisk-minor-metals-investment/); full document (company or official page), 28 Dec 2026 |
| X-X3 | Case works only at crisis prices | CAP 40 | [stated] principle: underwrite on long-term fundamentals; cap [inferred] [qa](https://acruxresources.co.za/qa-xcelsior-aims-to-derisk-minor-metals-investment/); full document (company or official page), 28 Dec 2026 |
| X-X4 | Coal, oil, gas, iron ore, or gold with no critical by-product | FAIL | [inferred]: absent from its lists [xc](https://xcelsiorcapital.com/); full document (company or official page), 28 Dec 2026 |
| X-X5 | State-owned giant that borrows cheaply, for corporate funding | CAP 30 | [inferred]: a 12% loan would not compete. A single by-product stream may still suit Trading [ar24](https://www.larvottoresources.com/wp-content/uploads/2025/03/61258016-1.pdf); filing/register, 28 Dec 2026 |

## 3. FineTech Minerals

Purpose: fund and run a fines plant, and share the revenue. Needs measured data. A waste heap listing with no grade or particle size cannot pass 50.

| ID | Criterion | Test and points | Max | Label and basis | Source, evidence, accessed |
|---|---|---|---|---|---|
| F1 | Target mineral | Chromite = 25. Cassiterite = 15. Ferrochrome fines = 15. Hematite = 10. Other dense oxides (for example ilmenite, rutile, tantalite, manganese oxides) = 8, tag "untested". Other = 0 | 25 | Chromite proven in a plant [stated]. Next three tested only [stated]. Others [inferred] from the density method | [rf](https://finetechminerals.co.za/wp-content/uploads/2023/02/Rietfontein-Plant-Information-Sheet.pdf), [ftt](https://finetechminerals.co.za/technology/), [mba](https://miningbusinessafrica.co.za/fine-mineral-recovery-unlocks-untapped-value/), [ep](https://patents.google.com/patent/EP4146401B1/en); full document (company or official page), 28 Dec 2026 |
| F2 | Particle size | Most of the target mineral at 10 to 106 µm = 20. 106 to 250 µm = 5. Under 10 µm = 0. Over 250 µm = 0, check AST | 20 | 106 µm limit and +10 µm test floor [stated]. The patent mentions losses below 100 to 250 µm | [ftt](https://finetechminerals.co.za/technology/), [mba](https://miningbusinessafrica.co.za/fine-mineral-recovery-unlocks-untapped-value/), [ep](https://patents.google.com/patent/EP4146401B1/en); full document (company or official page), 28 Dec 2026 |
| F3 | Grade, chromite, % Cr2O3 | 25 or more = 15. 20 to under 25 = 10. 10 to under 20 = 4. Under 10 = 0. Other minerals: no threshold known, mark missing | 15 | [inferred] from the 27.85 plant feed and the 20 patent example | [rf](https://finetechminerals.co.za/wp-content/uploads/2023/02/Rietfontein-Plant-Information-Sheet.pdf), [ep](https://patents.google.com/patent/EP4146401B1/en); full document (company or official page), 28 Dec 2026 |
| F4 | Density gap, g/cm3 | 1.5 or more = 10. 0.8 to under 1.5 = 4. Under 0.8 = 0 | 10 | Separation by specific gravity [stated]. Cut-offs [inferred]: general mineral processing judgement, no company figure | [ep](https://patents.google.com/patent/EP4146401B1/en); full document (company or official page), 28 Dec 2026 |
| F5 | Volume | 0.8 Mt or more in place, or 160,000 t a year arising = 15. Half of that = 8. Less = 0 | 15 | [inferred]: 20 t/h x 8,000 hours = 160,000 t a year; five years = 0.8 Mt. Hours and years are my assumptions | [ft](https://finetechminerals.co.za/); full document (company or official page), 28 Dec 2026; own calculation, 28 Dec 2026 |
| F6 | Host terms | Open to revenue share or joint venture, with slurry, water and power on site = 10. Dry heap that needs re-mining = 5 | 10 | [stated] model and host duties; dry heap score [inferred] | [ft](https://finetechminerals.co.za/); full document (company or official page), 28 Dec 2026 |
| F7 | Time to revenue | Current plant arisings = 5. Old dam with permits = 3. Permits unknown = 0 | 5 | [inferred]: arisings need no excavation. Both sources are [stated] as targets | [ft](https://finetechminerals.co.za/); full document (company or official page), 28 Dec 2026 |

**Size of cheque:** plant cost is not public. Working range **US$2m to US$8m** for a plant of about 20 t/h. [inferred] by scaling Tharisa's Vulcan plant (about US$55m for about 500 t/h, search summary only): 2.2 by straight ratio, 8.0 by the usual 0.6 power rule. The technologies differ, so this is rough. [vul](https://im-mining.com/2021/10/13/tharisa-kicks-off-vulcan-ultra-fine-chrome-recovery-beneficiation-plant-commissioning/); search summary only, 28 Dec 2026

**Stage:** operating plant or existing tailings. **Geography:** no stated limit. Only South Africa is proven. [stated] interest in dumps "all over the world" [dis](https://acruxresources.co.za/can-innovative-mineral-processing-technologies-replicate-large-scale-mineral-exploration-discoveries/); full document (company or official page), 28 Dec 2026

**Risk appetite:** takes capital and process risk after test work. [stated] as "skin in the game"; the test-first condition is [inferred] from more than 320 test runs [ft](https://finetechminerals.co.za/), [ftt](https://finetechminerals.co.za/technology/); full document (company or official page), 28 Dec 2026

**Deal-breakers**

| ID | Test | Result | Label and basis |
|---|---|---|---|
| F-X1 | Target is a sulphide, a soluble salt, or metal locked inside slag glass | FAIL | [inferred]: claims cover fine oxide minerals freed from waste [ft](https://finetechminerals.co.za/), [ep](https://patents.google.com/patent/EP4146401B1/en); full document (company or official page), 28 Dec 2026 |
| F-X2 | Host wants to buy or license the technology only | CAP 20 | [stated]: it does not charge for access [ft](https://finetechminerals.co.za/); full document (company or official page), 28 Dec 2026 |
| F-X3 | Chromium known only as total Cr, not as chromite | CAP 40, tag "needs mineralogy" | [inferred]: chromium in slag or tannery waste may not be chromite |
| F-X4 | Hazardous or radioactive waste with no permit route | CAP 30 | [inferred]: general permitting risk, no company statement |
| F-F1 | Site in Poland or the UK | Flag only: "patent lapsed, check" | [stated] by Google Patents; not confirmed in national registers [ep](https://patents.google.com/patent/EP4146401B1/en); full document (company or official page), 28 Dec 2026 |

## 4. Acrux Sorting Technology (AST)

Purpose: fund, build and run a dry sorting plant for a fee or share of value.

| ID | Criterion | Test and points | Max | Label and basis | Source, evidence, accessed |
|---|---|---|---|---|---|
| A1 | Material | Coal with a sulphur or ash problem = 20. Manganese or chrome discard = 18. Gold, lithium, magnesium, fluorspar, copper, zinc, lead or magnetite ore = 14. Other ore with visible or density contrast = 6 | 20 | Coal site work and tests, and the other test list [stated]. Order [inferred] from maturity | [wes](https://acruxresources.co.za/acrux-sorting-and-wescoal-sign-coal-beneficiation-agreement/), [as2](https://www.acruxsorting.co.za/technology/), [r23](https://acruxresources.co.za/2023-in-review-looking-forward/), [dis](https://acruxresources.co.za/can-innovative-mineral-processing-technologies-replicate-large-scale-mineral-exploration-discoveries/); full document (company or official page), 28 Dec 2026 |
| A2 | Particle size, mm | Most mass at 10 to 100 = 20. Part of it, 30% to 50% = 10. Mostly under 10 = 0, check FineTech | 20 | [inferred] from general literature: 10 to 40 in one case, 25 to 100 usual. **AST publishes no figure** | [impc](https://store.smenet.org/22ocik7/429), [wiki](https://en.wikipedia.com/wiki/Sensor-based_sorting); search summary only, 28 Dec 2026 |
| A3 | Measured contrast | Bulk sort test done = 15. Assays by size or drill core contrast = 8. None = 0 | 15 | [stated]: particle-by-particle sorting against criteria; points [inferred] | [as2](https://www.acruxsorting.co.za/technology/); full document (company or official page), 28 Dec 2026 |
| A4 | Value gain | Coal: sulphur cut of 40% or more, at 80% yield or more = 15. Ore: grade up 1.5 times or more, or waste rejected 30% or more = 15. Half of that = 7 | 15 | Coal part [inferred] from claimed 40% to 70% cuts and an 88% yield test. Ore part [inferred], my working threshold with no company figure | [as1](https://www.acruxsorting.co.za/offering/), [as2](https://www.acruxsorting.co.za/technology/); full document (company or official page), 28 Dec 2026 |
| A5 | Volume | 0.5 Mt a year or more, or a heap of 2.5 Mt or more = 10. Half of that = 5. Less = 0 | 10 | [inferred], weak: no AST tonnage is public. Assumes a 5-year payback life. Replace when known | own calculation, 28 Dec 2026 |
| A6 | Host and contract | Solvent host open to a processing fee or value share = 10. Solvency unknown = no score, mark missing | 10 | Funded model [stated]. Fee is search summary only. Solvency test [inferred] from Wescoal's business rescue | [as1](https://www.acruxsorting.co.za/offering/), [wes](https://acruxresources.co.za/acrux-sorting-and-wescoal-sign-coal-beneficiation-agreement/); full document (company or official page), 28 Dec 2026; [wes2](https://salunganogroup.com/news/wescoal-signs-on-technology-to-boost-volumes-and-green-operations/), [wbr](https://www.miningweekly.com/article/wescoal-mining-enters-into-voluntary-business-rescue-2023-08-25); search summary only, 28 Dec 2026 |
| A7 | Time to revenue | Operating site = 10. Dump with rights in place = 7. Restart within 12 months = 5 | 10 | [inferred]: AST works on run-of-mine and dumps; Cononish took about 13 months | [wes](https://acruxresources.co.za/acrux-sorting-and-wescoal-sign-coal-beneficiation-agreement/), [con2](https://acruxresources.co.za/from-commissioning-to-stability-acrux-gold-advances-cononish-into-next-phase-of-production/); full document (company or official page), 28 Dec 2026 |

**Size of cheque:** cost of a sorting plant **not found**, and no sound comparable was found. Do not score it. For a mine purchase through Acrux Gold, use **US$5m to US$15m**. Upper end [stated] at Cononish; lower end [inferred], my judgement. [sgz](https://find-and-update.company-information.service.gov.uk/company/SC569264/filing-history); filing/register, 28 Dec 2026

**Structure:** funded turnkey plant; majority equity when the asset is distressed. [stated] [as1](https://www.acruxsorting.co.za/offering/), [con](https://acruxresources.co.za/acrux-sorting-technology-announces-long-term-investment-in-sgz-cononish-limited-scotland/); full document (company or official page), 28 Dec 2026

**Geography:** South Africa and Scotland proven. Europe is therefore open. [inferred] [con](https://acruxresources.co.za/acrux-sorting-technology-announces-long-term-investment-in-sgz-cononish-limited-scotland/), [wes](https://acruxresources.co.za/acrux-sorting-and-wescoal-sign-coal-beneficiation-agreement/); full document (company or official page), 28 Dec 2026

**Risk appetite:** high. It funds plants itself, and took on a failed mine with partners. [inferred] [as1](https://www.acruxsorting.co.za/offering/); full document (company or official page), 28 Dec 2026; [sgz](https://find-and-update.company-information.service.gov.uk/company/SC569264/filing-history); filing/register, 28 Dec 2026

**Deal-breakers**

| ID | Test | Result | Label and basis |
|---|---|---|---|
| A-X1 | Material is slurry, sludge, ash or fine tailings | FAIL, check FineTech | [inferred] from particle-by-particle sorting [as2](https://www.acruxsorting.co.za/technology/); full document (company or official page), 28 Dec 2026 |
| A-X2 | Host insolvent and no change of owner on offer | CAP 25 | [inferred] from Wescoal [wbr](https://www.miningweekly.com/article/wescoal-mining-enters-into-voluntary-business-rescue-2023-08-25); search summary only, 28 Dec 2026 |
| A-X3 | Host wants to buy a machine only | CAP 25 | [stated]: "We sell solutions, not a product" [as1](https://www.acruxsorting.co.za/offering/); full document (company or official page), 28 Dec 2026 |
| A-X4 | Thermal coal in the EU with a closure date within 5 years | CAP 40 | [inferred]: too little time to earn back a plant. My rule, no company statement |

**Side rule: distressed mine for Acrux Gold.** Flag, do not score, when all are true: past producer; existing permits or plant; equity need of US$5m to US$15m; restart within about 12 to 18 months; coarse ore that can be sorted. [inferred] from Cononish [sgz](https://find-and-update.company-information.service.gov.uk/company/SC569264/filing-history); filing/register, 28 Dec 2026; [con](https://acruxresources.co.za/acrux-sorting-technology-announces-long-term-investment-in-sgz-cononish-limited-scotland/), [con2](https://acruxresources.co.za/from-commissioning-to-stability-acrux-gold-advances-cononish-into-next-phase-of-production/); full document (company or official page), 28 Dec 2026

## Mapping to the current code

| `config.yaml` item | Suggested change | Basis |
|---|---|---|
| `processing` part | Split into `fines` (FineTech) and `sorting` (AST) | Opposite particle size needs, F2 and A2 |
| `commodities.financing` | Add mineral sands, scandium, gallium, germanium | X1 |
| `commodities.trading` | Add tungsten, titanium, molybdenum, niobium, tantalum, graphite, bismuth and ferroalloys, at a lower weight | T1 |
| `commodities.processing` | Add cassiterite, hematite and ferrochrome fines for `fines`; coal, manganese, gold, lithium, magnesium and fluorspar for `sorting` | F1, A1 |
| `signal_existing_debt: -5` | Keep small. Make it a cap only when the lender will not share security | X-X2 |
| `signal_grant_received` | Keep positive | X7 |
| `penalties.named_partner: -15` | Too weak when all output is committed. Use gate G2 | G2 |
| No ticket field | Add `funding_need_usd_m`, separate from project cost | X3, T4 |

## So what for the group

- Xcelsior and Trading can be scored from public news and registers. FineTech and AST mostly cannot. They need samples or site data.
- The most useful single question to a Polish company is: "Is your output free to sell, and what do you need to reach first sale?" It settles X2, X3 and X5.

## Test case

Larvotto as it stood in December 2024 should score high on Xcelsior. Antimony 20, free offtake 20, US$4.0m 15, PFS with past production 10, 22 months 8, senior security 10, no co-funding secured yet 0, Australia 5 = **88**. [inferred], from [l1](https://www.larvottoresources.com/wp-content/uploads/2024/12/61241120.pdf), [ar24](https://www.larvottoresources.com/wp-content/uploads/2025/03/61258016-1.pdf); filing/register, 28 Dec 2026. This is one case that also shaped the rubric, so it checks the arithmetic, not the judgement.

## Open questions and gaps

1. Real minimum and maximum tickets, return targets and country limits. Not public.
2. AST feed size, plant tonnage and plant cost. Not public. A2 and A5 are the weakest rules here.
3. FineTech minimum grade for minerals other than chromite. Not public.
4. Whether coal is still wanted by Acrux Trading. It is listed, but Wogen does not list it.
5. Weights and bands need a director's view.
6. Blocked sources are listed in `group-strategy.md`.
