# Status of the data sources

Checked on 29 December 2026 with a real scan of the Poland pack on a scratch copy of the database.
Some pages came from the cache of test runs made the same day. Limits, terms and tested requests are
in [research/data_sources.md](../research/data_sources.md).

To run it: `py -m cmm.pipeline scan --pack poland`. To see what is on: `py -m cmm.pipeline sources`.

## Working

| Source | Result of the scan | Keep in mind |
|---|---|---|
| `pl_trade_saved`: saved trade file | 9,396 trade rows | Works offline. Never replaces newer rows. |
| `pl_comext`: Eurostat | 54 products read. With the saved file: 7,511 rows, 2021 to 2025 | Partner is the country of **dispatch**. In EUR. |
| `pl_comtrade`: UN | 46 requests read. With the saved file: 1,893 rows, 2021 to 2025 | Partner is the country of **origin**. In USD. Never add it to Comext. |
| `pl_krs`: court register | 56 companies, 9 insolvency, arrangement or liquidation entries | Numbers come from `entities.yaml`. No people's names are kept, only roles and counts. An old entry with no recorded end goes to review. |
| `pl_ted`: EU-level tenders since 2024 | 80 tenders: 54 mining waste, 16 magnetite, 6 chrome-bearing refractories, 4 other refractories. 22 have an award value, 8 a clear tonnage, 31 an end date | Found nothing relevant for vanadium, antimony, magnesium, manganese or coking coal. Tenders for bricks that contain chromite are named "magnesia-chromite bricks", not chrome. No chrome ore or chromite sand tender was found. |
| `pl_bzp`: smaller Polish tenders, last 365 days | 700 notices read, **0 relevant** | Works, but the service has no word search, only product codes. For waste tips (90533000) only the newest 200 notices of each type are read. |
| `pl_gpw`: company reports (GPW, NewConnect) | 70 reports from 11 of the 12 companies followed | **Internal use only.** See below. |
| `pl_eu_grants`: EU-funded projects 2021-2027 | 57 projects, 13 of them of companies we follow | One 41 MB file each quarter, read as a stream. Sole traders are skipped. |
| `pl_concessions`: exploration licences | 88 licences and 11 applications of 30 November 2026 | **Exploration only.** Mining licences are published as PDF maps and are not read. A company missing here may still be mining. |
| `pl_crma`: EU strategic projects | 3 of 4 lists read, 4 projects in Poland | See "Failing" for the fourth list. |
| `pl_dev_banks`, `dev_banks`: EIB and EBRD | 4 documents about Poland | Read through the sitemaps, because the news pages load by script. |
| `pl_grants`: ministries, environment fund | 7 documents | Extra Polish words are in `topic_words`. |
| `pl_news`: Notes from Poland, xyz.pl | 1 document | xyz.pl shows only 10 items, so scan often. |
| `dev_finance`: US EXIM, UK Export Finance (global) | Read in a separate test; `dev_banks` found 19 documents there | |

## Failing or refusing us

| Source | What happens | What we do |
|---|---|---|
| `pl_vat`: VAT list | Single lookups worked on 28 December. On 29 December the site answered with a block page | Logged, tried once per scan, then left alone. KRS gives the tax numbers of followed companies anyway. |
| First CRMA list, C(2025) 1904 | The link leads to `webgate.ec.europa.eu`, which the network of the test machine does not allow | May work on another machine. Otherwise save the PDF by hand into `data/inbox`. |

### Dropped from the Poland pack

PAP ESPI/EBI, PAP Biznes, Bankier.pl, Puls Biznesu, wnp.pl, Rzeczpospolita, MIDAS and PGI. Each refuses
automated visits or has no working feed. We do not look for a way around that.

### Switched off, code kept (`config.yaml`)

`lse`, `canada`, `jse`, `newswires`, `intl_news`. The reason is written next to each one. The pages of US DFC
and Export Development Canada were removed from `dev_finance`.

## Needs a person

1. **GPW and NewConnect.** Their terms do not mention automated reading or reuse. Ask GPW in writing to confirm that
   internal use is fine. Until then show short quotes with a link, never whole reports or share prices.
2. **VAT list.** For a tax number that matters, use the ministry's web form by hand.
3. **Reports that are only an attached file** (some NewConnect ones). The scan log gives the link. Save the file into `data/inbox`.
4. **Mining licences.** Check the ministry's PDF maps by hand.
5. **REGON.** Not built. It needs a key from GUS.
6. **EU Funding and Tenders portal** (open calls). Not built.

## Notes for developers

- Trade partners have one code list for both sources: `cmm/sources/partners.csv`. Country codes, `WORLD`, two EU totals, and
  `UN<number>` for groups without a country code. The UN's "Other Asia, nes" is stored as `TW`.
- A trade year counts as complete from 1 April of the next year.
- A tender's end date is either stated or worked out from the signing date and the period. `raw_json.contract_end_basis` says which.
- A tonnage is saved as a number only if it is clear. The words are always in `quantity_text`.
- Search words are in the country's `pack.yaml`; products, size limit and waiting times are in `config/sources.yaml`.
- Read the register tables with `cmm/sources/registers.py`.
