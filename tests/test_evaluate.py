from cmm.evaluate import precision_recall


def test_precision_recall_counts():
    expected = {"Elemental": {"grant_received": True}, "Virtus": {"raising_capital": True}}
    predicted = {"Elemental Battery Metals": {"grant_received": True, "raising_capital": True},
                 "Virtus": {"raising_capital": False}, "Ghost Co": {"grant_received": True}}
    r = precision_recall([(expected, predicted)])
    assert r["grant_received"] == {"tp": 1, "fp": 1, "fn": 0, "precision": 0.5, "recall": 1.0}
    assert r["raising_capital"]["fn"] == 1 and r["raising_capital"]["fp"] == 1
