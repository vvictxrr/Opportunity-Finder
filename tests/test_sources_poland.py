"""The Poland source modules, on replies saved in research/samples. Nothing goes online."""
import copy
import json
from datetime import date

import pytest

from cmm import db, store
from cmm.config import load_config, resolve
from cmm.http import FetchResult
from cmm.sources import (bzp, comext, comtrade, concessions, crma, eu_grants, gpw, krs, registers, sitemap_news, ted, trade_common, trade_file,
                         vat)
from cmm.sources.base import strip_contacts
from cmm.sources.tender_common import add_period, quantity, tonnes_in

SAMPLES = resolve("research/samples")


def raw(name):
    return (SAMPLES / name).read_bytes()


def sample(name):
    return json.loads(raw(name))


def source(sid):
    pack = load_config()["packs"]["PL"]
    return copy.deepcopy(next(s for s in pack["sources"] if s["id"] == sid)) | {"country": "PL"}


@pytest.fixture
def con(tmp_path):
    c = db.connect(str(tmp_path / "t.sqlite"))
    yield c
    c.close()


@pytest.fixture
def cfg():
    return copy.deepcopy(load_config())


class Web:
    """Stands in for the fetcher. `answer(method, url, body)` gives bytes, a FetchResult or None (404)."""
    def __init__(self, answer):
        self.answer, self.asked = answer, []

    def _go(self, method, url, body, clean=None, to_file=False, **_):
        self.asked.append((method, url, body))
        a = self.answer(method, url, body)
        if isinstance(a, FetchResult):
            return a
        if a is None:
            return FetchResult(url, "http_error", 404, detail="HTTP 404")
        a = a if isinstance(a, bytes) else a.encode() if isinstance(a, str) else json.dumps(a).encode()
        return FetchResult(url, "ok", 200, clean(a) if clean else a)

    def get(self, url, **o):
        return self._go("GET", url, None, **o)

    def post(self, url, *, json_body=None, form=None, **o):
        return self._go("POST", url, json_body or form, **o)


def log(con):
    return [(r["status"], r["detail"]) for r in con.execute("SELECT status, detail FROM source_log ORDER BY id")]


def run(module, con, web, cfg, src):
    return module.collect(con, web, 1, cfg, src)


# ---------------------------------------------------------------- tenders: shared
@pytest.mark.parametrize("text,words,value", [("magnetyt w ilości 1 814 t", "1 814 t", 1814), ("2 200 000 Mg odpadów", "2 200 000 Mg", 2_200_000),
                                              ("12,5 tys. ton", "12,5 tys. ton", 12_500), ("1.234 t", "1.234 t", None)])
def test_tonnes(text, words, value):
    assert tonnes_in(text) == [(words, value)]


def test_milligrams_and_rates_are_not_tonnes():
    assert tonnes_in("50 mg/l, 30 t/h, 12 ton/dobę") == []


def test_quantity_is_only_a_number_when_clear():
    assert quantity("Magnetyt 100 t", []) == ("100 t", 100)
    assert quantity("Koks", ["Część 1: 1900 ton", "Część 2: 70 ton"]) == ("1900 ton; 70 ton", 1970)
    assert quantity("Koks", ["Część 1: 1900 ton", "Część 2"])[1] is None
    assert quantity("Dostawa", [], "Pojazd o masie 20 t") == ("20 t", None)
    assert quantity("Dostawa", [], "w ilości 20 t") == ("20 t", 20)


def test_add_period_keeps_to_the_calendar():
    assert add_period("2026-07-01", 12, "MONTH") == "2027-07-01"
    assert add_period("2026-01-31", 1, "MONTH") == "2026-02-28"
    assert add_period("2026-11-23", 10, "WEEK") == "2027-02-01"
    assert add_period("2026-01-01", 1, "CENTURY") == ""


def test_contacts_are_removed_and_tax_numbers_kept():
    t = strip_contacts("NIP 6350000469, tel. 32 123 45 67, biuro@firma.example, 2026-12-14")
    assert "6350000469" in t and "2026-12-14" in t and "123 45" not in t and "@" not in t


# ---------------------------------------------------------------- TED
def ted_rows():
    src = source("pl_ted")
    rows = [ted.parse_notice(n, src["commodities"], country="PL", accessed="2026-12-28")
            for n in sample("ted_notice_detail_magnetite_refractories.json")["notices"]]
    return {r["notice_id"]: r for r in rows}


def test_ted_award_notice():
    r = ted_rows()["494958-2026"]
    assert (r["commodity"], r["quantity_t"], r["estimated_value"], r["award_value"], r["currency"]) == ("magnetite", 1814, 2492436, 2503320, "PLN")
    assert (r["winner_name"], r["bids_received"], r["contract_start"], r["contract_end"]) == ("WĘGLOKOKS S.A.", 1, "2026-07-01", "2027-07-01")
    assert json.loads(r["raw_json"])["contract_end_basis"].startswith("worked out")


def test_ted_open_and_planned_notices():
    rows = ted_rows()
    r = rows["296346-2026"]
    assert (r["deadline"], r["award_value"], r["winner_name"], r["contract_end"]) == ("2026-06-02", None, "", "")
    r = rows["836655-2026"]
    assert (r["contract_start"], r["contract_end"]) == ("2027-01-11", "2028-01-11")
    assert json.loads(r["raw_json"])["contract_end_basis"] == "stated"


def test_ted_chromite_bricks_are_not_called_chrome_ore():
    r = ted_rows()["892263-2026"]
    assert r["commodity"] == "magnesia-chromite bricks" and json.loads(r["raw_json"])["other_commodities"] == ["refractories"]


def test_buyer_name_or_address_does_not_make_a_tender_relevant():
    from cmm.sources.tender_common import commodities_for
    words = source("pl_ted")["commodities"]
    assert commodities_for("Usługa utrzymania czystości w budynkach Centrum Materiałów Ogniotrwałych w Gliwicach", "", words) == []
    assert commodities_for("Dostawa piasku chromitowego", "", words) == ["chrome"]
    assert commodities_for("Dostawy materiałów ogniotrwałych", "", words) == ["refractories"]


def test_ted_scrap_and_steel_notices_are_left_out():
    src = source("pl_ted")
    notices = sample("ted_search_cpv_14600000_poland.json")["response"]["notices"]
    kept = [n["publication-number"] for n in notices if ted.parse_notice(n, src["commodities"], country="PL", accessed="x")]
    assert set(kept) == {"836655-2026", "837347-2026"}


def test_ted_query_uses_one_search_per_word():
    q = ted.build_query("POL", "2024-01-01", {"ted_words": ["magnetyt*", "ruda chromu"], "cpv": ["14620000"]})
    assert "publication-date >= 20240101" in q
    assert '(FT ~ (magnetyt*) OR FT ~ "ruda chromu" OR classification-cpv IN (14620000))' in q


def test_ted_follows_pages_and_saves_once(con, cfg):
    notices = sample("ted_notice_detail_magnetite_refractories.json")["notices"]

    def answer(method, url, body):
        if body["query"] == src["control_query"]:
            return {"totalNoticeCount": 1, "notices": []}
        if "magnetyt" not in body["query"]:
            return {"totalNoticeCount": 0, "notices": []}
        return ({"totalNoticeCount": 6, "notices": notices[3:]} if "iterationNextToken" in body
                else {"totalNoticeCount": 6, "notices": notices[:3], "iterationNextToken": "t"})
    src = source("pl_ted")
    for _ in range(2):
        run(ted, con, Web(answer), cfg, src)
    assert len(store.list_tenders(con, source="ted")) == 6
    assert ("ok", "magnetite: 6 notices found, 6 read, 6 relevant") in log(con)


def test_ted_stops_if_the_control_search_finds_nothing(con, cfg):
    web = Web(lambda *a: {"totalNoticeCount": 0, "notices": []})
    run(ted, con, web, cfg, source("pl_ted"))
    assert len(web.asked) == 1 and log(con)[0][0] == "error"


# ---------------------------------------------------------------- BZP
PAGE = """<html><style>p{}</style><p>SEKCJA IV</p><p>4.5.1.) Krótki opis przedmiotu zamówienia Dostawa magnetytu, tel. 32 123 45 67,
 jan@firma.example</p><p>6.1.) Liczba otrzymanych ofert lub wniosków: 2</p><p>7.1.) Imię: ktoś</p>
 <p>8.1.) Data zawarcia umowy: 2026-06-26</p><p>8.2.) Wartość umowy/umowy ramowej: 574&nbsp;000,00 PLN</p><p>8.3.) Okres realizacji zamówienia
 albo umowy ramowej: %s 2026-07-14 Biuletyn Zamówień Publicznych Ogłoszenie o wyniku postępowania</p></html>"""


def bzp_notice(period, **more):
    return {"noticeType": "TenderResultNotice", "noticeNumber": "2026/BZP 00000001/01", "publicationDate": "2026-07-14T06:59:58Z",
            "orderObject": "Dostawa magnetytu 300 Mg", "cpvCode": "14611000-3 (Rudy)", "organizationName": "Kopalnia testowa",
            "organizationNationalId": "6350000469", "tenderId": "ocds-1", "htmlBody": PAGE % period, "objectId": "a1",
            "contractors": [{"contractorName": "Dostawca Sp. z o.o.", "contractorNationalId": "6340017095"}], **more}


@pytest.mark.parametrize("period,start,end", [("12 miesiące", "2026-06-26", "2027-06-26"),
                                              ("od 2026-07-01 do 2026-12-31", "2026-07-01", "2026-12-31")])
def test_bzp_result_notice(period, start, end):
    n = json.loads(bzp.clean(json.dumps([bzp_notice(period)]).encode()))[0]
    assert "htmlBody" not in n and "@" not in str(n) and "123 45" not in str(n) and "ktoś" not in str(n)
    r = bzp.parse_notice(n, source("pl_bzp")["commodities"], accessed="2026-12-28")
    assert (r["commodity"], r["quantity_t"], r["award_value"], r["currency"], r["bids_received"]) == ("magnetite", 300, 574000, "PLN", 2)
    assert (r["winner_name"], r["winner_nip"], r["contract_start"], r["contract_end"]) == ("Dostawca Sp. z o.o.", "6340017095", start, end)


def test_bzp_heating_coal_is_left_out():
    com = source("pl_bzp")["commodities"]
    notices = json.loads(bzp.clean(raw("bzp_notices_cpv_09111000.json")))
    assert notices and all(bzp.parse_notice(n, com, accessed="x") is None for n in notices)


def test_bzp_pages_and_exact_codes(con, cfg):
    full = [bzp_notice("12 miesiące", noticeNumber=f"n{i}", objectId=f"o{i}") for i in range(2)]
    other = bzp_notice("12 miesiące", noticeNumber="other", cpvCode="31461100-0 (Baterie)")      # the digits fit, the code does not
    src = source("pl_bzp") | {"cpv": ["14611000"], "notice_types": ["TenderResultNotice"], "page_size": 2}
    web = Web(lambda method, url, body: [other] if "SearchAfter=o1" in url else full)
    run(bzp, con, web, cfg, src)
    assert len(web.asked) == 2 and {t["notice_id"] for t in store.list_tenders(con)} == {"n0", "n1"}
    assert log(con) == [("ok", "TenderResultNotice 14611000: 3 read, 2 with this code, 2 relevant")]


# ---------------------------------------------------------------- trade
def test_comext_values_and_basis():
    rows = comext.parse(sample("comext_chrome_ore_annual.json"), url="u", years=[2025], accessed="x")
    by = {r["partner"]: r for r in rows}
    assert set(by) == {"DE", "TR", "WORLD", "ZA"}
    assert (by["DE"]["quantity_t"], by["DE"]["value_eur"], by["DE"]["value_usd"]) == (3867.025, 2206443, None)
    assert {r["partner_basis"] for r in rows} == {"dispatch"}
    assert comext.world_gaps(rows)                     # the sample holds three partners only, so it must not add up


def test_comtrade_values_and_basis():
    js = sample("comtrade_preview_pl_261000_2024.json")
    rows = comtrade.parse(js, url="u", reporter="PL", accessed="x")
    za = next(r for r in rows if r["partner"] == "ZA")
    assert (za["quantity_t"], za["value_usd"], za["value_eur"], za["partner_basis"]) == (1750.202, 938836, None, "origin")
    repeat = dict(js["data"][1], motCode=2100)
    assert len(comtrade.parse({"data": js["data"] + [repeat]}, url="u", reporter="PL", accessed="x")) == len(rows)


def test_comtrade_zero_weight_means_unknown():
    r = dict(sample("comtrade_preview_pl_261000_2024.json")["data"][1], netWgt=0)
    assert comtrade.parse({"data": [r]}, url="u", reporter="PL", accessed="x")[0]["quantity_t"] is None


def test_saved_trade_file_loads_and_never_replaces_newer_rows(con, cfg):
    src = source("pl_trade_saved")
    run(trade_file, con, None, cfg, src)
    n = con.execute("SELECT COUNT(*) FROM trade_flows").fetchone()[0]
    assert n > 9000 and log(con)[-1] == ("ok", f"{n} rows loaded, 0 already there")
    assert {tuple(r) for r in con.execute("SELECT DISTINCT source, partner_basis FROM trade_flows")} == {("comext", "dispatch"), ("comtrade", "origin")}
    con.execute("UPDATE trade_flows SET accessed_date='2099-01-01', value_eur=1 WHERE source='comext'")
    run(trade_file, con, None, cfg, src)
    assert con.execute("SELECT COUNT(*) FROM trade_flows WHERE source='comext' AND value_eur<>1").fetchone()[0] == 0


def test_partner_codes_agree_between_sources():
    assert trade_common.from_comtrade_code(710) == trade_common.from_comext_code("ZA") == "ZA"
    assert trade_common.from_comtrade_code(0) == "WORLD" and trade_common.from_comtrade_code(490) == "TW"


def test_a_year_is_full_from_april():
    assert trade_common.complete_years(2, date(2026, 3, 31)) == [2023, 2024]
    assert trade_common.complete_years(2, date(2026, 4, 1)) == [2024, 2025]


# ---------------------------------------------------------------- registers
def test_krs_extract(con, cfg):
    web = Web(lambda method, url, body: raw("krs_odpis_aktualny_0000067503.json") if "0000067503" in url else None)
    run(krs, con, web, cfg, source("pl_krs") | {"krs_numbers": ["0000067503"]})
    e = registers.krs_extract(con, krs="0000067503")
    assert (e["name"], e["nip"], e["regon"]) == ("HUTA ŁAZISKA SPÓŁKA AKCYJNA", "6350000469", "27344380000000")
    assert e["address"] == "CIESZYŃSKA 23, 43-170 ŁAZISKA GÓRNE" and e["activities"][0]["code"] == "24.10.Z"
    assert e["board"] == {"PREZES ZARZĄDU": 1, "CZŁONEK ZARZĄDU": 1, "RADA NADZORCZA": 3}
    assert [(p["kind"], p["opened"], p["closed"]) for p in e["proceedings"]] == [("bankruptcy", "2007-01-19", "2021-04-12"),
                                                                                ("arrangement", "2002-12-03", "")]
    claims = {c["date_start"]: c for c in store.list_claims(con, field="insolvency_or_restructuring", status=None, origin="register")}
    assert claims["2007-01-19"]["assertion"] == "ended"
    assert claims["2002-12-03"]["status"] == "review"           # old, and no end recorded: a person decides
    krs.save_proceedings(con, e)                                # read again: updated, not doubled
    assert len(store.list_claims(con, field="insolvency_or_restructuring", status=None, origin="register")) == 2


def test_krs_extract_of_an_unlisted_company_makes_no_company_record(con, cfg):
    js = sample("krs_odpis_aktualny_0000067503.json")
    js["odpis"]["naglowekA"]["numerKRS"] = "0000000001"
    web = Web(lambda method, url, body: js if "0000000001" in url else None)
    run(krs, con, web, cfg, source("pl_krs") | {"krs_numbers": ["0000000001"]})
    assert registers.krs_extract(con, krs="0000000001")["entity_id"] == ""
    assert not con.execute("SELECT 1 FROM entities WHERE krs='0000000001'").fetchone()
    store.upsert_entity(con, id="later", legal_name="Later S.A.", krs="0000000001", country="PL")       # added by a person afterwards
    run(krs, con, web, cfg, source("pl_krs"))
    assert registers.krs_extract(con, krs="0000000001")["entity_id"] == "later"
    assert len(store.list_claims(con, entity_id="later", status=None)) == 2


def test_krs_keeps_no_names_even_masked():
    text = krs.clean(raw("krs_odpis_aktualny_0000067503.json")).decode()
    assert "nazwisko" not in json.dumps(json.loads(text)["odpis"]["dane"]["dzial2"]) and "NOTARIUSZ" not in text.upper()


def test_krs_uses_the_latest_period_not_the_latest_filing():
    js = sample("krs_odpis_aktualny_0000067503.json")
    js["odpis"]["dane"]["dzial3"]["wzmiankiOZlozonychDokumentach"]["wzmiankaOZlozeniuRocznegoSprawozdaniaFinansowego"] = [
        {"dataZlozenia": "01.07.2026", "zaOkresOdDo": "OD 01.01.2025 DO 31.12.2025"},
        {"dataZlozenia": "01.09.2026", "zaOkresOdDo": "OD 01.01.2019 DO 31.12.2019"}]
    r = krs.parse(js, url="u", accessed="x")
    assert (r["accounts_period"], r["accounts_filed_on"]) == ("OD 01.01.2025 DO 31.12.2025", "2026-07-01")


def test_vat_drops_accounts_and_people(con, cfg):
    reply = sample("vat_whitelist_nip_6350000469.json")
    kept = vat.clean(json.dumps(reply).encode()).decode()
    assert "accountNumbers" not in kept and "representatives" not in kept and "0000067503" in kept
    store.save_tender(con, source="ted", notice_id="x", title="t", buyer_nip="6350000469", published_date="2026-01-01",
                      source_url="https://ted.europa.eu/x", accessed_date="2026-12-28")
    src = source("pl_vat") | {"max_per_run": 90}
    run(vat, con, Web(lambda method, url, body: reply if "6350000469" in url else {"result": {"subject": None}}), cfg, src)
    v = registers.vat_status(con, nip="6350000469")
    assert (v["krs"], v["status"], v["removed_on"]) == ("0000067503", "Czynny", "")


def test_vat_asks_once_when_the_site_refuses(con, cfg):
    for i, nip in enumerate(("6350000469", "6340017095")):
        store.save_tender(con, source="ted", notice_id=str(i), title="t", buyer_nip=nip, published_date="2026-01-01",
                          source_url="https://ted.europa.eu/x", accessed_date="2026-12-28")
    web = Web(lambda method, url, body: FetchResult(url, "blocked", 200, detail="block page"))
    run(vat, con, web, cfg, source("pl_vat"))
    assert len(web.asked) == 1 and log(con)[-1][0] == "blocked"


def test_concessions_follow_the_newest_links(con, cfg):
    src = source("pl_concessions")
    pages = {src["index_url"]: '<a href="/r25">rok 2025</a><a href="/r26">rok 2026</a>',
             "https://www.gov.pl/r26": '<a href="/pa">październik 2026</a><a href="/li">listopad 2026</a>',
             "https://www.gov.pl/li": '<a href="/attachment/1">mapa.pdf</a><a href="/attachment/2">shp.zip</a>',
             "https://www.gov.pl/attachment/2": raw("gov_pl_koncesje_2026-11-30_subset.zip")}
    ids = run(concessions, con, Web(lambda method, url, body: pages.get(url)), cfg, src)
    rows = registers.list_concessions(con)
    assert len(rows) == 44 and {r["last_seen"] for r in rows} == {"2026-11-30"}
    assert len(ids) == sum(r["kind"] == "licence" for r in rows)
    r = next(r for r in rows if r["number"] == "7/2013/p")
    assert (r["mineral"], r["operator"], r["decision_date"]) == ("rudy miedzi", "KGHM Polska Miedź S.A.", "2016-06-19")
    assert "Mining licences are not in this source" in log(con)[-1][1]
    assert not store.list_claims(con, field="stage", origin="register")


# ---------------------------------------------------------------- GPW
def test_gpw_list_without_prices():
    items = gpw.parse_list(raw("gpw_espi_list_kghm.html").decode("utf-8"), "https://www.gpw.pl/")
    assert len(items) == 3
    assert (items[0]["isin"], items[0]["published"], items[0]["number"]) == ("PLKGHM000017", "2026-12-22", "48/2026")
    assert items[0]["url"] == "https://www.gpw.pl/komunikat?geru_id=503075"
    assert len(gpw.dedupe(items + [dict(items[0], id="503076")])) == 3


REPORT = """<div class="report-data"><p>Treść raportu:</p><p>Zarząd informuje o zawarciu umowy na dostawy magnetytu na rok 2027 o wartości 3 mln zł.</p>
<p>INFORMACJE O PODMIOCIE</p><p>tel. 32 123 45 67 biuro@firma.example</p><p>PODPISY OSÓB REPREZENTUJĄCYCH SPÓŁKĘ</p><p>Jan Przykładowy</p></div>"""


def test_gpw_report_text_drops_contacts_and_signatures():
    t = gpw.report_text(REPORT)
    assert "magnetytu" in t and "Przykładowy" not in t and "@" not in t


def test_gpw_adds_listed_companies_from_the_pack(con):
    store.upsert_entity(con, id="n", legal_name="Nowa S.A.", country="PL")
    con.execute("INSERT INTO entity_listings(entity_id, isin, exchange, ticker) VALUES ('n','PLNOWA000011','NewConnect','')")
    got = gpw.companies(con, {"country": "PL", "companies": [{"name": "JSW", "isin": "PLJSW0000015"}]})
    assert [(c["isin"], c.get("market", "gpw")) for c in got] == [("PLJSW0000015", "gpw"), ("PLNOWA000011", "newconnect")]


def test_gpw_skips_formalities(con, cfg):
    def item(n, title):
        return (f'<li><span class="date">{date.today():%d-%m-%Y} 10:00:00 | Bieżący | ESPI | {n}/2026</span>'
                f'<a href="komunikat?geru_id={n}">TEST S.A. (PLTEST000011)</a><p>{title}</p></li>')
    listing = "<ul>" + item(1, "Zawarcie umowy") + item(2, "Powołanie Członka Zarządu") + item(3, "") + "</ul>"
    src = source("pl_gpw") | {"companies": [{"name": "Test", "isin": "PLTEST000011"}], "market_days": 0}
    ids = run(gpw, con, Web(lambda method, url, body: listing if method == "POST" else REPORT), cfg, src)
    assert len(ids) == 1
    assert ("ok", "Test: 3 reports listed, 1 chosen, 1 new") in log(con)


# ---------------------------------------------------------------- grants, projects, news
def grant_rows(extra=()):
    rows = sample("eu_grants_2021_2027_subset.json")["rows"]
    header = [h.replace("(PLN)", "(PLN)").replace("Total project value", "Total\u00a0project value") for h in rows[0]]      # as in the real file
    return [["Lista projektów"] + [None] * 18, header] + [list(r.values()) for r in rows] + list(extra)


def test_eu_grants_keep_relevant_projects_only():
    src = source("pl_eu_grants")
    blank = [None] * 19
    noise = blank.copy()
    noise[0], noise[1], noise[3] = "Termomodernizacja szkoły", "Instalacja PV i wanadowych baterii przepływowych", "Gmina Test"
    trader = blank.copy()
    trader[0], trader[3] = "Odzysk metali ziem rzadkich", "Jan Przykładowy Przedsiębiorstwo Handlowe"
    got = list(eu_grants.relevant(grant_rows([noise, trader]), src["project_words"], src["exclude_words"]))
    names = [g["beneficiary"] for g in got]
    assert names.count("Re Alloys spółka z ograniczoną odpowiedzialnością") == 2 and "Krakodlew S.A." in names
    assert "Gmina Test" not in names and not any("Przykładowy" in n for n in names)
    assert all(g["value"] and g["grant"] for g in got)


def test_eu_grants_reads_the_real_file_type(con, cfg, tmp_path):
    from openpyxl import Workbook

    book = Workbook()
    for r in grant_rows():
        book.active.append(r)
    f = tmp_path / "list.xlsx"
    book.save(f)

    def answer(method, url, body):
        if url.endswith(".xlsx"):
            return FetchResult(url, "ok", 200, path=f)
        return raw("dane_gov_pl_dataset_13939_resources.json")
    ids = run(eu_grants, con, Web(answer), cfg, source("pl_eu_grants"))
    assert len(ids) >= 8 and log(con)[-1][0] == "ok" and "list of 2026-11-02" in log(con)[-1][1]


def test_eu_grants_missing_column_is_reported():
    with pytest.raises(ValueError, match="project value"):
        eu_grants.header_map([h for h in grant_rows()[1] if "value" not in h])


def test_crma_projects_in_poland():
    found = crma.projects(raw("crma_annex_2026-10-09_extracted.txt").decode("utf-8"))
    assert [n for n, _ in found] == list(range(1, 47))
    assert [n for n, t in found if crma.in_country(t, "Poland")] == [8, 12, 30, 42]
    assert not crma.in_country("X is an ongoing project in Spain. It is run by Poland Metals.", "Poland")


EBRD = """<html><title>EBRD supports greener copper mining</title><h1>EBRD supports greener copper mining</h1><p>05 Oct 2026</p><div class="text-block__details">
<p>%s</p></div><p class="related-content__date">22 Dec 2026</p></html>""" % ("The EBRD lends money to a copper mine and smelter in Poland. " * 8)


def test_dev_bank_news(con, cfg):
    src = source("pl_dev_banks")
    page = Web(lambda method, url, body: raw("eib_press_sitemap_trimmed.xml") if "eib.org/en/sitemaps" in url
               else b"<urlset></urlset>" if url.endswith("sitemap.xml") else EBRD)
    for s in src["sitemaps"]:
        s["body_selector"] = "div.text-block__details"
    ids = run(sitemap_news, con, page, cfg, src)
    d = con.execute("SELECT * FROM documents WHERE id=?", (ids[0],)).fetchone()
    assert d["published"] == "2026-10-05" and "copper mine" in d["text"] and "22 Dec" not in d["text"]
    assert any("poland" in url for _, url, _ in page.asked) and not any("empresas-espanolas" in url for _, url, _ in page.asked)


def test_dev_bank_date_only_from_under_the_headline():
    assert sitemap_news.published_on("<h1>Title</h1>" + "x" * 3000 + "22 Dec 2026") == ""
    assert sitemap_news.published_on("<h1>T</h1><span>3 September 2026</span>") == "2026-09-03"


def test_every_poland_source_has_a_module():
    from cmm.pipeline import MODULES
    for s in load_config()["packs"]["PL"]["sources"]:
        assert s["module"] in MODULES
