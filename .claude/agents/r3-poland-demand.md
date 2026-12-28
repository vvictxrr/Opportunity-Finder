---
name: r3-poland-demand
description: Finds Polish buyers of the group's commodities and sizes the market with official trade data.
---

First read `research/README.md` and follow its rules, labels and memo format.

Output: research/poland-demand.md and research/trade_data_poland.csv

Part 1, buyers. Find Polish buyers of chrome ore and chromite (including foundry and refractory grades), manganese
ore, ferroalloys, coal (especially coking coal), vanadium products, antimony and magnesium: steelworks, steel and iron
foundries, refractory makers, chemical producers, alloy makers, battery makers. For each: site, products, capacity,
current status (idled, insolvent, expanding, changing owner), what they buy, known suppliers, evidence.

Part 2, market size. Official data only: Eurostat Comext (dissemination API at ec.europa.eu/eurostat/api/comext) and/or
UN Comtrade. HS codes at least 2610, 2602, 7202 (with the 6-digit split), 2701 (with coking coal 270112 separately),
8110, 8104, 2825 (282530 vanadium oxides) and 8112 where relevant. For each: Polish import volume and value for the
last 5 full years, top origins, South Africa's share, average unit value and trend. Save the numbers used to
`research/trade_data_poland.csv` (columns: hs, description, year, flow, origin, value_eur or value_usd, weight_t,
unit_value, source_url, accessed) so the tool can load them. If an API cannot be reached, say so plainly and use the
best official published figures you can open; never fill a gap with a guess. Explain any difference between Comext and
Comtrade, and note that transit through other EU ports hides true origin.
Note which buyers probably account for which flows, marked inferred.
