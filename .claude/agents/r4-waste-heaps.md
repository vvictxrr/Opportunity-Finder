---
name: r4-waste-heaps
description: Builds an inventory of Polish tailings, heaps and slag dumps and classifies fit with fines recovery and sorting.
---

First read `research/README.md` and follow its rules, labels and memo format.

Output: research/waste-heaps.md and research/waste_sites_poland.csv

Build an inventory of Polish mining and industrial waste sites (tailings facilities, waste heaps, slag dumps) with
location, owner, tonnage, mineralogy and particle size where known. Sources: Polish Geological Institute (PIG-PIB,
including MIDAS and its mineral resources balance), GIOS, voivodeship heap registers, environmental decisions, company
reports, academic papers. Cover at least: KGHM Zelazny Most, zinc-lead tailings and slags in the Olkusz, Bukowno and
Miasteczko Slaskie area, Silesian coal heaps, steel slag dumps, ferrochrome and ferroalloy slag dumps (for example the
former Siechnice and Laziska works), Lower Silesian serpentinite and chromite occurrences (Tapadla), arsenic and gold
tailings at Zloty Stok, nickel at Szklary, tin at Krobica and Gierczyn, tannery and chrome chemical waste (Alwernia),
phosphogypsum (Wizow, Police).
Classify each for fit with (a) ultra-fine oxide recovery (Inversep needs fine oxide minerals, ideally chromite) and
(b) sensor-based sorting (needs coarse material, roughly 10 mm and up). Say plainly that tailings are usually too fine
for sorting and that most Polish tailings are sulphide or coal related. Assess spent foundry chromite sand as a
recoverable chromite stream: who uses it, tonnage, current reclamation, literature.
Save the inventory to `research/waste_sites_poland.csv` (name, type, voivodeship, municipality, lat, lon, owner,
tonnage, tonnage_year, mineralogy, particle_size, fit_fines, fit_sorting, reason, source_url, label, accessed). Leave
blanks where unknown.
