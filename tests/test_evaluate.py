from cmm.evaluate import _by_company, precision_recall


def test_precision_recall_counts():
    expected = {"Elemental Battery Metals": {"grant_received": True}, "Virtus": {"raising_capital": True}}
    predicted = {"ELEMENTAL BATTERY METALS Sp. z o.o.": {"grant_received": True, "raising_capital": True},
                 "Virtus": {"raising_capital": False}, "Ghost Co": {"grant_received": True}}
    r = precision_recall([(expected, predicted)])
    assert r["grant_received"] == {"tp": 1, "fp": 1, "fn": 0, "precision": 0.5, "recall": 1.0}
    assert r["raising_capital"]["fn"] == 1 and r["raising_capital"]["fp"] == 1


def test_part_of_a_name_is_not_a_match():
    """H3: "Elemental" used to count as "Elemental Battery Metals"."""
    r = precision_recall([({"Elemental": {"grant_received": True}}, {"Elemental Battery Metals": {"grant_received": True}})])
    assert r["grant_received"]["tp"] == 0 and r["grant_received"]["fp"] == 1 and r["grant_received"]["fn"] == 1


def test_known_aliases_do_match():
    from cmm.entities import index_for

    idx = index_for([{"id": "k", "name": "KGHM Polska Miedź S.A.", "aliases": ["KGHM"]}])
    assert _by_company(idx, {"KGHM": {"a": True}, "KGHM Polska Miedź": {"b": True}}) == {"k": {"a": True, "b": True}}
