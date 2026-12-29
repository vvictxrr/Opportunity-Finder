import json

from cmm.score_model import BusinessScore, CriterionScore, GateResult, OpportunityScore


def test_score_object_survives_json():
    c = CriterionScore("commodity_fit", "Commodity fit", 20, 0, 20, False, 1.0, "Not known.")
    b = BusinessScore("trading", 0, 20, [c], [GateResult("identity", "Identity", "hold", reason="KRS not confirmed")])
    s = OpportunityScore("o", "e", 0, 20, "trading", [b], False, ["KRS not confirmed"], "", ["tonnage"], [])
    assert json.loads(json.dumps(s.to_dict()))["businesses"][0]["criteria"][0]["known"] is False
