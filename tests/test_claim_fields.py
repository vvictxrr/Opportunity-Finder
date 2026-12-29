"""The recycler and buyer fields, in Polish and English."""
import pytest

import mock_ai as m
from cmm.claim_fields import FIELD_SPECS
from cmm.config import load_config
from cmm.extract_schema import field_words, validate_payload

ACME, HUTA = "Acme Metals", "Huta Zorza"
CASES = [      # field, sentence, key phrase, extra
    ("tender_issued", "Acme Metals issued a tender for magnetite.", "issued a tender", {}),
    ("tender_issued", "Huta Zorza ogłosiła przetarg na magnetyt.", "ogłosiła przetarg", {}),
    ("insolvency_or_restructuring", "Acme Metals entered liquidation.", "entered liquidation", {}),
    ("insolvency_or_restructuring", "Sąd ogłosił upadłość spółki Huta Zorza.", "ogłosił upadłość", {}),
    ("development_bank_funding", "Acme Metals signed a loan of EUR 20 million with the EBRD.", "signed a loan", {"value_text": "EUR 20 million"}),
    ("development_bank_funding", "Huta Zorza podpisała z BGK umowę kredytu na 20 mln zł.", "umowę kredytu", {"value_text": "20 mln zł"}),
    ("expansion_plan", "Acme Metals will build a new plant.", "build a new plant", {}),
    ("expansion_plan", "Huta Zorza rozbudowuje instalację.", "rozbudowuje instalację", {}),
    ("financing_need", "Acme Metals needs USD 5 million of working capital.", "needs USD 5 million", {"value_text": "USD 5 million"}),
    ("financing_need", "Huta Zorza poszukuje finansowania.", "poszukuje finansowania", {}),
    ("feedstock_secured", "Acme Metals has a contract for scrap.", "contract for scrap", {}),
    ("feedstock_secured", "Huta Zorza zapewniła sobie dostawy złomu.", "zapewniła sobie dostawy", {}),
    ("recovered_product_offtake", "Acme Metals agreed to sell its recovered nickel.", "sell its recovered nickel", {}),
    ("recovered_product_offtake", "Huta Zorza ma odbiorcę odzyskanego niklu.", "ma odbiorcę", {}),
    ("commodity_purchased", "Huta Zorza kupuje nikiel.", "kupuje nikiel", {"commodity_text": "nikiel"}),
    ("purchase_volume", "Acme Metals buys 5000 tonnes of nickel per year.", "buys 5000 tonnes",
     {"value_text": "5000 tonnes", "commodity_text": "nickel"}),
]


def check(field, text, key, extra, entities=None, **kw):
    lang = "pl" if HUTA in text else "en"
    ents = entities or [m.entity(HUTA if lang == "pl" else ACME)]
    out, _ = validate_payload(m.payload(ents, [m.claim(field, [1], key, **extra, **kw)]), text, lang=lang)
    return out["claims"][0]


@pytest.mark.parametrize("field,text,key,extra", CASES)
def test_plain_statements_pass_in_both_languages(field, text, key, extra):
    c = check(field, text, key, extra)
    assert c["status"] == "accepted", c["reasons"]


@pytest.mark.parametrize("field,text,key", [
    ("tender_issued", "Acme Metals sells magnetite.", "sells magnetite"),
    ("insolvency_or_restructuring", "Huta Zorza zwiększyła sprzedaż.", "zwiększyła sprzedaż"),
    ("development_bank_funding", "Acme Metals signed a loan with a local lender.", "signed a loan")])
def test_a_field_without_its_word_goes_to_review(field, text, key):
    assert check(field, text, key, {})["status"] == "review"


def test_supplier_without_a_name_goes_to_review_and_with_one_passes():
    text = "Huta Zorza kupuje rudę od Traxys, stały dostawca to Traxys, dostawy trwają."
    ents = [m.entity(HUTA), m.entity("Traxys", "e2")]
    c = check("current_supplier", text, "stały dostawca to Traxys", {}, ents)
    assert c["status"] == "review" and "the other company is not named" in c["reasons"]
    c = check("current_supplier", text, "stały dostawca to Traxys", {}, ents, counterparty_ref="e2")
    assert c["status"] == "accepted" and c["counterparty_name"] == "Traxys"


def test_negated_insolvency_word_goes_to_review():
    assert check("insolvency_or_restructuring", "Huta Zorza nie ogłosiła upadłości.", "ogłosiła upadłości", {})["status"] == "review"


def test_every_word_list_exists_in_english_and_polish():
    cfg = load_config()
    for spec in FIELD_SPECS:
        if spec.needs_words:
            assert cfg["field_words_en"][spec.needs_words] and cfg["packs"]["PL"]["field_words"][spec.needs_words]
            assert all(isinstance(w, str) for w in field_words(spec.needs_words, cfg))


def test_prompt_has_the_rules_and_four_polish_examples():
    from cmm.extractor import system_prompt

    p = system_prompt()
    for part in ("An empty list is a correct answer", "Naming a metal is not buying it", "nie otrzymała dotacji", "producentem żelazochromu",
                 "wygasła w 2024 r.", "1,2 mld zł"):
        assert part in p
    for spec in FIELD_SPECS:
        assert f"- {spec.name}: " in p
