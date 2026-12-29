"""One test or more per defect in research/audit.md that is not covered by
test_ai_extractor_mocked.py (H4 to H7) or test_pipeline_integration.py (H2)."""
import copy

import pytest

from mock_ai import claim, entity, payload
from cmm.config import load_config
from cmm.entities import index_for, is_generic
from cmm.extract_schema import commodity_supported, validate_payload
from cmm.extractor import rules_extract_document
from cmm.leads import load_watchlist
from cmm.scoring import _commodity_hits
from cmm.textextract import split_sentences


def check(text, ents, claims, lang="pl", published="2026-06-01"):
    return validate_payload(payload(ents, claims), text, lang=lang, published=published)[0]["claims"]


# ---------------------------------------------------------------- H1 facts must be in the cited words
GRANT = "Huta Zorba otrzymała dotację w wysokości 12,5 mln zł od ministerstwa. Huta Zorba działa w Polsce."


@pytest.mark.parametrize("field,ids,key,extra", [
    ("grant_received", [1], "otrzymała dotację", {"value_text": "EUR 900 mln"}),
    ("capacity", [2], "działa w Polsce", {"value_text": "500 000 t rocznie"}),
    ("country", [2], "działa w Polsce", {"value_text": "Brazylii"}),
    ("stage", [2], "działa", {"value_text": "w budowie"}),
    ("grant_received", [1], "otrzymała dotację", {"date_text": "2027 r."}),
    ("commodity", [2], "działa", {"value_text": "wanad"}),
    ("grant_received", [2], "otrzymała dotację", {}),              # the right words, the wrong sentence
    ("grant_received", [9], "otrzymała dotację", {}),
])
def test_h1_facts_not_in_the_cited_sentences_are_rejected(field, ids, key, extra):
    c = check(GRANT, [entity("Huta Zorba")], [claim(field, ids, key, **extra)])[0]
    assert c["status"] == "rejected", c["reasons"]


def test_h1_supported_fact_is_accepted_and_code_does_the_reading():
    a, b = check(GRANT, [entity("Huta Zorba")], [
        claim("grant_received", [1], "otrzymała dotację", value_text="12,5 mln zł"),
        claim("country", [2], "działa w Polsce", value_text="Polsce")])
    assert a["status"] == "accepted" and (a["value_num"], a["value_currency"]) == (12.5e6, "PLN")
    assert a["quote_original"] == "Huta Zorba otrzymała dotację w wysokości 12,5 mln zł od ministerstwa."
    assert b["status"] == "accepted" and b["value_normalised"] == "PL"


def test_h1_translation_that_changes_a_number_goes_to_review():
    c = check(GRANT, [entity("Huta Zorba")], [claim("grant_received", [1], "otrzymała dotację", value_text="12,5 mln zł",
                                                    english="Huta Zorba received a grant of PLN 125 million.")])[0]
    assert c["status"] == "review" and any("translation" in r for r in c["reasons"])


@pytest.mark.parametrize("text,field,key", [
    ("Huta Zorba nie otrzymała dotacji.", "grant_received", "otrzymała dotacji"),
    ("Huta Zorba nie kupuje chromitu.", "buys_target_commodity", "kupuje chromitu"),
    ("Umowa Huty Zorba na zakup chromitu została rozwiązana.", "buys_target_commodity", "zakup chromitu"),
])
def test_negative_sentence_never_becomes_a_fact(text, field, key):
    name = "Huty Zorba" if "Huty" in text else "Huta Zorba"
    c = check(text, [entity(name)], [claim(field, [1], key, commodity_text="chromitu" if "chromitu" in text else "")])[0]
    assert c["status"] == "review" and any("negative word" in r for r in c["reasons"])


def test_negated_claim_is_kept_but_is_not_a_lead():
    out, _ = validate_payload(payload([entity("Huta Zorba")], [claim("grant_received", [1], "nie otrzymała dotacji", status="negated")]),
                              "Huta Zorba nie otrzymała dotacji.", lang="pl")
    assert out["claims"][0]["status"] == "accepted" and out["leads"] == []


def test_making_a_metal_is_not_buying_it():
    c = check("Huta Zorba jest producentem żelazochromu.", [entity("Huta Zorba")],
              [claim("buys_target_commodity", [1], "producentem żelazochromu", commodity_text="żelazochromu")])[0]
    assert c["status"] == "review" and any("buying" in r for r in c["reasons"])


# ---------------------------------------------------------------- H2 rules
@pytest.mark.parametrize("text", ["Huta Łaziska nie zużywa wanadu ani magnezu.", "Orzeł Biały sprzedaje antymon.",
                                  "Huta Łaziska nie otrzymała dotacji."])
def test_h2_polish_keywords_create_nothing(text):
    assert rules_extract_document({"text": text}, load_watchlist())["claims"] == []


# ---------------------------------------------------------------- H3 names
@pytest.fixture(scope="module")
def index():
    return index_for(load_watchlist())


@pytest.mark.parametrize("name", ["Huta", "Grupa", "Azoty", "Polska", "Metal", "Spółka", "Zakłady"])
def test_h3_one_common_word_matches_nobody(index, name):
    assert index.match(name).status != "matched"


@pytest.mark.parametrize("name,eid", [("KGHM", "kghm"), ("KGHM Polska Miedź S.A.", "kghm"), ("KGHM Polska Miedź", "kghm")])
def test_exact_and_listed_short_names_match(index, name, eid):
    m = index.match(name)
    assert m.status == "matched" and index.entities[m.entity_id]["legal_name"].startswith("KGHM")


@pytest.mark.parametrize("name", ["KGHM Cuprum", "Elemental"])
def test_similar_names_wait_for_a_person(index, name):
    m = index.match(name)
    assert m.status == "review" and m.candidates


def test_h3_generic_company_name_is_rejected_by_the_checker():
    assert is_generic("Spółka") and is_generic("Grupa")
    c = check("Spółka otrzymała dotację.", [entity("Spółka")], [claim("grant_received", [1], "otrzymała dotację")])[0]
    assert c["status"] == "rejected"


# ---------------------------------------------------------------- M2, M6, sentences
def test_m2_tin_is_not_platinum():
    assert _commodity_hits({"commodities": ["platinum group metals"]}, ["tin"]) == []
    assert _commodity_hits({"commodities": ["chrome"]}, ["chrome ore"]) == ["chrome"]


def test_m6_commodity_words_are_whole_words():
    assert not commodity_supported("gold", "5 mln złotych")
    assert not commodity_supported("germanium", "a plant in Germany")
    assert not commodity_supported("tin", "platinum and continuing work")


def test_m1_document_evidence_replaces_an_inference():
    from cmm.leads import _attach

    slot = {"value": True, "inferred": True, "amount": "about 5m", "evidence": [{"kind": "curated"}]}
    doc = {"method": "ai", "method_label": "read by AI", "url": "u", "source": "s", "title": "t"}
    _attach(slot, {"quote_original": "q", "amount": "USD 7 million"}, doc)
    assert slot["inferred"] is False and slot["amount"] == "USD 7 million" and len(slot["evidence"]) == 2


@pytest.mark.parametrize("text,n", [
    ("Huta Łaziska przy ul. Cieszyńskiej 23 otrzymała ok. 15,5 mln zł. Umowa trwa do 2027 r.", 2),
    ("Spółka zapłaciła 3 tys. zł. Potem 4 mln zł.", 2),
    ("Umowę ze spółką podpisano w marcu 2025 r. Potem spółka zyskała.", 2),
    ("W 2025 r. Huta Zorba podpisała umowę.", 1),
])
def test_polish_abbreviations_do_not_end_a_sentence(text, n):
    assert len(split_sentences(text)) == n


# ---------------------------------------------------------------- configuration mistakes
def test_bare_no_in_yaml_is_reported_not_ignored():
    from cmm.extract_schema import has_word

    with pytest.raises(ValueError, match="quotes"):
        has_word("text", [False])
    cfg = copy.deepcopy(load_config())
    for k in ("negative_words", "purchase_words", "planned_words"):
        assert all(isinstance(w, str) for w in cfg[k]), k
