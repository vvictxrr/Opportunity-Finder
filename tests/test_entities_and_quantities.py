from datetime import date

import pytest

from cmm.entities import EntityIndex, find_identifiers, index_for, name_key, valid_nip
from cmm.quantities import number_readings, parse_date, parse_quantities, phrase_in


def idx():
    return index_for([{"id": "z", "name": "Zakłady Zorblax S.A.", "country": "PL", "krs": "0000999999"},
                      {"id": "q", "name": "Quuxmet Fikcja sp. z o.o."}])


def test_numbers_come_first_and_conflicts_wait():
    assert idx().match("Some Other Name", krs="0000999999").how == "krs"
    assert idx().match("Zakłady Zorblax", krs="0000000001").status == "review"          # same name, different number


@pytest.mark.parametrize("name,status", [
    ("Zakłady Zorblax", "matched"), ("ZAKŁADY ZORBLAX Spółka Akcyjna", "matched"),
    ("Zakłady Zorblax sp. z o.o.", "review"),       # another legal form can be another company
    ("Zorblax", "review"), ("Quuxmet", "review"), ("Zakłady", "none"), ("Unrelated Mining", "none")])
def test_matching_order(name, status):
    assert idx().match(name).status == status


def test_two_companies_with_one_name_wait():
    i = EntityIndex([{"id": x, "names": [{"name": "Zorblax Metal", "auto_match": True}]} for x in "ab"])
    assert i.match("Zorblax Metal").status == "review"


def test_name_key_and_check_digits():
    assert name_key("KGHM Polska Miedź Spółka Akcyjna") == name_key("KGHM POLSKA MIEDŹ S.A.")
    assert valid_nip("526-000-12-46") and not valid_nip("5260001247")
    assert find_identifiers("KRS 0000999999")["krs"] == {"0000999999"}


@pytest.mark.parametrize("text,lang,value,currency", [
    ("1,2 mld zł", "pl", 1.2e9, "PLN"), ("15,5 mln euro", "pl", 15.5e6, "EUR"), ("US$1,200,000", "en", 1.2e6, "USD"),
    ("40 000 zł", "pl", 40000, "PLN")])
def test_amounts(text, lang, value, currency):
    q = parse_quantities(text, lang)[0]
    assert (q.value, q.currency) == (pytest.approx(value), currency)


def test_unclear_number_is_not_guessed():
    assert len(number_readings("1.200")) == 2


def test_phrases_are_whole_words_and_whole_numbers():
    assert phrase_in("15 mln", "dostała 15 mln zł") and not phrase_in("5 mln", "dostała 15 mln zł")
    assert not phrase_in("tin", "platinum")


@pytest.mark.parametrize("text,start,end", [
    ("w III kwartale 2027 r.", date(2027, 7, 1), date(2027, 9, 30)), ("Q1 2027", date(2027, 1, 1), date(2027, 3, 31)),
    ("2026-10-05T10:00:00Z", date(2026, 10, 5), date(2026, 10, 5)), ("5 marca 2026", date(2026, 3, 5), date(2026, 3, 5)),
    ("Tue, 03 Mar 2026 10:00:00 GMT", date(2026, 3, 3), date(2026, 3, 3)), ("w 2027 r.", date(2027, 1, 1), date(2027, 12, 31))])
def test_dates(text, start, end):
    assert parse_date(text) == (start, end)
