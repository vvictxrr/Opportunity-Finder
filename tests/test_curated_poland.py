"""The real Polish files: entities.yaml, evidence.yaml and opportunities.yaml."""
from collections import Counter
from datetime import date

import pytest

from cmm import store
from cmm.config import load_config
from cmm.curated import (CuratedError, _check_details, entity_listing, load_all, load_curated, opportunity_details,
                         sync_curated, valid_isin)
from cmm.entities import index_for, regon9
from cmm.leads import load_watchlist
import mock_ai as m


@pytest.fixture(scope="module")
def poland():
    return load_all(load_config())["poland"]


@pytest.fixture(scope="module")
def loaded(tmp_path_factory):
    con, cfg = m.database(tmp_path_factory.mktemp("pl")), load_config()
    sync_curated(con, cfg)
    return con, index_for(load_watchlist(cfg), con)


# ---------------------------------------------------------------- names
@pytest.mark.parametrize("name,entity", [
    ("Orzeł Biały S.A.", "orzel-bialy"), ("Orła Białego", "orzel-bialy"), ("Orłem Białym S.A.", "orzel-bialy"),
    ("Orłowi Białemu", "orzel-bialy"), ('"ORZEŁ BIAŁY" SPÓŁKA AKCYJNA', "orzel-bialy"),
    ("Huta Łaziska", "huta-laziska"), ("Huty Łaziska S.A.", "huta-laziska"),
    ("Re Alloys", "re-alloys"), ("RE ALLOYS SPÓŁKA AKCYJNA", "re-alloys"), ("Re Alloys sp. z o.o.", "re-alloys"),
    ("KGHM", "kghm"), ("KGHM Polska Miedź S.A.", "kghm"), ("KGHM Polskiej Miedzi", "kghm"),
    ("KGHM Metraco S.A.", "kghm-metraco"), ("KGHM Metraco", "kghm-metraco"),
    ("Zakładów Magnezytowych Ropczyce", "zm-ropczyce"), ("Zakłady Magnezytowe \"Ropczyce\" S.A.", "zm-ropczyce"),
    ("Jastrzębskiej Spółki Węglowej S.A.", "jsw"), ("JSW", "jsw"), ("Polskiej Grupy Górniczej", "pgg"),
    ("Huty Małapanew", "huta-malapanew"), ("Huty Częstochowa", "huta-czestochowa"), ("Baterpolu", "baterpol"),
    ("Cognor Holding S.A.", "cognor"), ("Cognor S.A.", "cognor-sa"), ("Elemental Strategic Metals", "elemental-strategic-metals"),
    ("Elemental Battery Metals sp. z o.o.", "elemental-battery-metals"), ("Polvolt", "polvolt"),
])
def test_real_names_find_the_right_company(loaded, name, entity):
    got = loaded[1].match(name)
    assert (got.status, got.entity_id) == ("matched", entity), got


@pytest.mark.parametrize("name", ["Cognor", "Puławy", "Ropczyce", "Virtus", "Huta", "Grupa", "KGHM Metraco sp. z o.o.",
                                  "Huta Łaziska sp. z o.o."])
def test_unclear_names_are_never_matched_on_their_own(loaded, name):
    assert loaded[1].match(name).status != "matched"


def test_a_register_number_decides_between_look_alikes(loaded):
    idx = loaded[1]
    assert idx.match("Re Alloys", krs="0001270289").entity_id == "re-alloys"
    assert idx.match("Huta Łaziska", krs="0001270289").status == "review"     # name and number disagree


def test_no_two_records_share_a_name_that_matches_alone(loaded):
    # Bare "Cognor" is shared on purpose: the listed parent and the operating company.
    shared = {k for k, ids in loaded[1]._keys.items() if sum(ids.values()) > 1}
    assert shared <= {"cognor"}


# ---------------------------------------------------------------- identity
def test_no_register_number_is_used_twice(poland):
    for key, norm in (("krs", str), ("nip", str), ("regon", regon9), ("isin", str)):
        seen = Counter(norm(e[key]) for e in poland.entities if e.get(key))
        assert not [v for v, n in seen.items() if n > 1], key


def test_a_confirmed_polish_company_carries_its_register_link(poland):
    confirmed = [e for e in poland.entities if e["identity_status"] == "confirmed"]
    assert len(confirmed) > 40
    abroad = [e for e in confirmed if e.get("country", "PL") != "PL"]
    assert [e["id"] for e in abroad] == ["mkango-rare-earths"]        # confirmed from its own securities filing
    assert abroad[0]["source_url"].startswith("https://www.sec.gov/Archives/") and "not from a Polish register" in abroad[0]["notes"]
    for e in confirmed:
        if e in abroad:
            continue
        assert e["krs"] and e["nip"] and e["regon"] and e["krs"] in e["source_url"], e["id"]
        assert e["source_url"].startswith("https://api-krs.ms.gov.pl/"), e["id"]
    assert not [e["id"] for e in poland.entities if e["identity_status"] != "confirmed" and e.get("krs")]


def test_project_company_parent_and_heap_are_separate_records(poland):
    kind = {e["id"]: e["kind"] for e in poland.entities}
    assert (kind["elemental-battery-metals"], kind["polvolt"], kind["elemental-holding"]) == ("company", "project", "company")
    assert (kind["alventa"], kind["alwernia-chrome-heap"]) == ("company", "site")
    assert (kind["mkango-polska"], kind["pulawy-ree"], kind["mkango-resources"]) == ("company", "project", "company")


# ---------------------------------------------------------------- evidence
def test_every_stated_fact_has_quote_link_dates_and_level(poland):
    today = "2026-12-29"
    for e in poland.evidence:
        assert e["source_url"].startswith("https://") and e["evidence_level"] and e["accessed_date"], e["id"]
        if e["label"] == "stated":
            assert e["quote_original"] and e["quote_lang"] and e["evidence_level"] != "search_summary", e["id"]
        assert e.get("published_date") or "undated" in e["source_name"], f"{e['id']}: no date and not called undated"
        for key in ("published_date", "accessed_date", "date_start", "date_end"):
            if e.get(key):
                date.fromisoformat(e[key])
        assert (e.get("published_date") or "") <= e["accessed_date"] and e["accessed_date"] <= today, e["id"]


def test_quotes_stay_short_and_statements_have_no_dash(poland):
    for e in poland.evidence:
        assert len(e.get("quote_original") or "") <= 330, e["id"]
        assert "—" not in e["statement"], e["id"]


def test_allegations_name_the_right_company(poland):
    by = {e["id"]: e for e in poland.evidence}
    assert by["terra-prosecutor-2026"]["entity"] == "terra-recycling"
    about = [e for e in poland.evidence if e["entity"] == "elemental-battery-metals"]
    assert not [e for e in about if e["field"] == "insolvency_or_restructuring"]
    assert "Prosecutor" in by["terra-prosecutor-2026"]["statement"]


# ---------------------------------------------------------------- opportunities
def test_top_leads_and_the_not_recommended_set(poland):
    good = [o for o in poland.opportunities if not o.get("not_recommended")]
    assert len(good) == 16 and len(poland.opportunities) - len(good) == 6
    for o in good:
        d = o["details"]
        assert o["summary"] and o["first_question"] and o["evidence"] and o["businesses"], o["id"]
        assert d["type"] and d["next_step"] and d["questions"] and d["risks"] and d["unknowns"], o["id"]


def test_inputs_use_names_and_values_the_scoring_knows(poland):
    rub = load_config()["rubric"]
    choices, known = {}, {"sanctions_finding", "role", "stage", "main_risk"}

    def walk(x):
        if isinstance(x, dict):
            if isinstance(x.get("input"), str):
                known.add(x["input"])
                if "choice" in x:
                    choices.setdefault(x["input"], set()).update(str(k).lower() for k in x["choice"])
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(rub["businesses"])
    walk(rub["input_gates"])
    materials = {n for names in rub["families"].values() for n in names}
    for o in poland.opportunities:
        for name, v in (o.get("inputs") or {}).items():
            assert name in known, (o["id"], name)
            values = v["value"] if isinstance(v["value"], list) else [v["value"]]
            if name == "commodity":
                assert set(values) <= materials, (o["id"], values)
            elif name in choices:
                assert {str(x).lower() for x in values} <= choices[name], (o["id"], name, values)


def test_every_ranked_lead_names_its_main_risk_from_a_page_that_was_read(poland):
    ev = {e["id"]: e for e in poland.evidence}
    for o in poland.opportunities:
        if o.get("not_recommended") or o["id"] == "tdm-urban-mining":      # the reserve: no opened page states a risk
            continue
        refs = o["inputs"]["main_risk"]["evidence"]
        assert refs and all(ev[r]["label"] == "stated" and r in o["evidence"] for r in refs), o["id"]


def test_a_company_we_could_not_check_is_not_part_of_the_case(poland):
    by = {o["id"]: o for o in poland.opportunities}
    o = by["foundry-chromite-sand"]
    assert "Specodlew" not in o["title"] + o["summary"] and not [e for e in o["evidence"] if "specodlew" in e]
    assert any("phone" in u and "Specodlew" in u for u in o["details"]["unknowns"])
    assert "position_usd_m" not in o["inputs"]                             # no opened source gives the tonnes
    assert by["alventa-chromium"]["inputs"]["commodity"]["value"] == ["sodium dichromate"]
    assert "target_mineral" not in by["alventa-chromium"]["inputs"]        # the heap mineral is unknown


def test_a_year_of_magnetite_orders_is_not_scored_as_one_position(poland):
    o = next(o for o in poland.opportunities if o["id"] == "coal-washing-magnetite")
    assert "position_usd_m" not in o["inputs"]


def test_the_debt_of_grupa_azoty_reaches_the_plant_as_a_linked_fact(loaded):
    from cmm.scoring_links import related

    roles = related(loaded[0], "pulawy-ree")
    assert roles["grupa-azoty-pulawy"][0] == roles["grupa-azoty"][0] == "partner"
    assert roles["mkango-rare-earths"][0] == "project" and roles["mkango-resources"][0] == "parent"


def test_details_and_listing_are_stored_and_read_back(loaded):
    con, _ = loaded
    d = opportunity_details(con, "foundry-chromite-sand")
    assert d["region"] == "opolskie" and len(d["questions"]) >= 3
    assert opportunity_details(con, "no-such-thing") == {}
    assert entity_listing(con, "kghm")["isin"] == "PLKGHM000017" and entity_listing(con, "re-alloys") == {}
    assert store.get_entity(con, "kghm")["krs"] == "0000023302"


def test_details_and_isin_are_checked(tmp_path):
    assert valid_isin("PLKGHM000017") and not valid_isin("PLKGHM000018")
    assert _check_details({"lat": 50.1})                                       # lon is missing
    assert any("coordinates_source" in p for p in _check_details({"lat": 50.1, "lon": 18.0}))
    assert not _check_details({"lat": 50.1, "lon": 18.0, "coordinates_source": "https://example.org/map"})
    assert _check_details({"questions": "one text, not a list"}) and _check_details({"colour": "red"})
    (tmp_path / "entities.yaml").write_text('entities:\n- {id: x, legal_name: X, isin: PLKGHM000018}\n', encoding="utf-8")
    with pytest.raises(CuratedError, match="check digit"):
        load_curated(tmp_path)


# ---------------------------------------------------------------- the old watchlist
def test_watchlist_no_longer_confuses_re_alloys_with_huta_laziska():
    by = {l["id"]: l for l in load_watchlist(load_config())}
    assert "Re Alloys" not in by["huta-laziska"]["aliases"] and by["huta-laziska"]["context_only"]
    assert not any(s["value"] for s in by["huta-laziska"]["signals"].values())
    assert by["re-alloys"]["signals"]["buys_target_commodity"]["value"]
    assert by["kinterra-walbrzych"]["region"] == "opolskie"
