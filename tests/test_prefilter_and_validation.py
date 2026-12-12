from cmm.extract_schema import quote_in_text, validate_payload, SIGNALS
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


def _lead(**sig):
    signals = {k: {"value": False, "quote_original": "", "quote_english": "", "amount": ""} for k in SIGNALS}
    signals.update(sig)
    return {"company": "Elemental Battery Metals", "location": "Zawiercie", "voivodeship": "śląskie",
            "listing_status": "private", "what_it_does": "", "commodities": ["lithium", "nickel", "cobalt", "tungsten"],
            "feedstock": "", "stage": "planned", "capacity": "", "named_trading_partner": "", "signals": signals,
            "opportunity_types": ["financing", "nonsense"], "summary": ""}


def test_quote_must_be_verbatim():
    assert quote_in_text("Dotacja wynosi 150,692 mln euro", DOC)
    assert quote_in_text("dotacja   wynosi 150,692 MLN euro", DOC)  # whitespace / case tolerant
    assert not quote_in_text("Dotacja wynosi 200 mln euro", DOC)
    assert not quote_in_text("short", DOC)


def test_validator_rejects_unsupported_signal_and_commodity():
    good = {"value": True, "quote_original": "Dotacja wynosi 150,692 mln euro i pochodzi z Funduszu Innowacyjnego.",
            "quote_english": "The grant is EUR 150.692m from the Innovation Fund.", "amount": "EUR 150.692m"}
    invented = {"value": True, "quote_original": "Spółka szuka odbiorcy na całą produkcję.", "quote_english": "", "amount": ""}
    no_quote = {"value": True, "quote_original": "", "quote_english": "", "amount": ""}
    payload = {"leads": [_lead(grant_received=good, seeking_offtake=invented, raising_capital=no_quote)]}
    out, rejected = validate_payload(payload, DOC)
    s = out["leads"][0]["signals"]
    assert s["grant_received"]["value"] is True
    assert s["seeking_offtake"]["value"] is False
    assert s["raising_capital"]["value"] is False
    assert "tungsten" not in out["leads"][0]["commodities"]
    assert set(out["leads"][0]["commodities"]) == {"lithium", "nickel", "cobalt"}
    assert out["leads"][0]["opportunity_types"] == ["financing"]
    assert len(rejected) == 3


def test_validator_drops_company_not_in_document():
    payload = {"leads": [dict(_lead(), company="Invented Metals Corp")]}
    out, rejected = validate_payload(payload, DOC)
    assert out["leads"] == [] and "not found" in rejected[0]


def test_rules_extractor_quotes_exact_sentence():
    wl = [{"name": "Elemental Battery Metals", "aliases": ["Polvolt"]}]
    raw = rules_extract_document({"text": DOC}, wl)
    out, _ = validate_payload(raw, DOC)
    g = out["leads"][0]["signals"]["grant_received"]
    assert g["value"] and g["quote_original"] in DOC
