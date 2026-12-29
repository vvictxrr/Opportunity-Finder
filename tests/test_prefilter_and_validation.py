from mock_ai import claim, entity, payload
from cmm.extract_schema import quote_in_text, validate_payload
from cmm.prefilter import fold, keyword_hits, mentions_poland, passes
from cmm.extractor import rules_extract_document


def test_fold_handles_polish():
    assert fold("Hałda Łódź Żółć") == "halda lodz zolc"


def test_prefilter_polish_terms_and_inflection():
    ok, hits = passes("Spółka otrzymała dotację na recykling baterii i odzysk czarnej masy.")
    assert ok
    assert "recykling" in hits and "odzysk" in hits


def test_prefilter_english():
    ok, hits = passes("The company is seeking an offtake partner for its black mass and tailings.")
    assert ok and "offtake" in hits and "black mass" in hits


def test_prefilter_rejects_irrelevant():
    ok, _ = passes("Bank centralny pozostawił stopy procentowe bez zmian.")
    assert not ok


def test_no_false_hit_on_short_stems():
    # 'litu' (lithium) must not match unrelated words such as 'polityka'
    assert "litu" not in keyword_hits("Polityka monetarna i literatura.")


def test_mentions_poland():
    assert mentions_poland("A new plant in Zawiercie")
    assert not mentions_poland("A new plant in Nevada")


DOC = ("Elemental Battery Metals podpisała umowę o dofinansowanie z Komisją Europejską. "
       "Dotacja wynosi 150,692 mln euro i pochodzi z Funduszu Innowacyjnego. Projekt Polvolt obejmuje odzysk litu, niklu i kobaltu.")


def test_quote_must_be_verbatim():
    assert quote_in_text("Dotacja wynosi 150,692 mln euro", DOC)
    assert quote_in_text("dotacja   wynosi 150,692 MLN euro", DOC)  # whitespace / case tolerant
    assert not quote_in_text("Dotacja wynosi 200 mln euro", DOC)
    assert not quote_in_text("short", DOC)


EBM = entity("Elemental Battery Metals")


def test_validator_rejects_unsupported_signal_and_commodity():
    raw = payload([EBM], [
        claim("grant_received", [1, 2], "Dotacja wynosi", value_text="150,692 mln euro",
              english="Elemental Battery Metals signed a grant agreement with the European Commission. "
                      "The grant is EUR 150.692 million and comes from the Innovation Fund."),
        claim("seeking_offtake", [2], "szuka odbiorcy na całą produkcję"),          # invented words
        claim("raising_capital", [], ""),                                            # no sentence
        claim("commodity", [3], "odzysk litu", value_text="litu, niklu i kobaltu"),
        claim("commodity", [3], "odzysk litu", value_text="wolframu")])              # tungsten is not there
    out, notes = validate_payload(raw, DOC, lang="pl")
    assert [c["status"] for c in out["claims"]] == ["accepted", "rejected", "rejected", "accepted", "rejected"]
    # Sentence 3 names no company. The last one named before it is taken, unless the reply lists another in between:
    # tests/test_checker_eval.py.
    lead = out["leads"][0]
    assert lead["signals"]["grant_received"]["value"] and lead["signals"]["grant_received"]["amount"] == "150,692 mln euro"
    assert not lead["signals"]["seeking_offtake"]["value"] and not lead["signals"]["raising_capital"]["value"]
    assert out["claims"][3]["commodity"] == "lithium, nickel, cobalt"
    assert lead["opportunity_types"] == [] and len(notes) >= 3


def test_validator_drops_company_not_in_document():
    out, notes = validate_payload(payload([entity("Invented Metals Corp")], [claim("grant_received", [1], "umowę o dofinansowanie")]),
                                  DOC, lang="pl")
    assert out["leads"] == [] and "not found" in notes[0]


EN_DOC = "Elemental Battery Metals received a grant of EUR 150.7 million. It will recover lithium."


def test_rules_extractor_quotes_exact_sentence():
    wl = [{"id": "elemental", "name": "Elemental Battery Metals", "aliases": ["Polvolt"]}]
    raw = rules_extract_document({"text": EN_DOC, "lang": "en"}, wl)
    out, _ = validate_payload(raw, EN_DOC, lang="en")
    g = out["leads"][0]["signals"]["grant_received"]
    assert g["value"] and g["quote_original"] in EN_DOC and g["amount"] == "EUR 150.7 million"


def test_rules_never_read_polish():
    wl = [{"id": "elemental", "name": "Elemental Battery Metals", "aliases": ["Polvolt"]}]
    assert rules_extract_document({"text": DOC}, wl)["claims"] == []
