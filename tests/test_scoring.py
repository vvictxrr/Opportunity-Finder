from cmm.config import load_config
from cmm.extract_schema import SIGNALS
from cmm.scoring import score_lead

CFG = load_config()


def lead(**kw):
    base = {"name": "X", "commodities": [], "opportunity_types": [], "stage": "unknown", "confidence": "high",
            "signals": {k: {"value": False} for k in SIGNALS}, "named_partner": "", "context_only": False}
    base.update(kw)
    return base


def test_financing_breakdown_adds_up():
    l = lead(commodities=["lithium", "nickel"], opportunity_types=["financing"], stage="planned",
             signals={**{k: {"value": False} for k in SIGNALS}, "grant_received": {"value": True}})
    s = score_lead(l, CFG)["financing"]
    w = CFG["scoring"]["weights"]["financing"]
    expected = min(2 * w["commodity_match"], w["commodity_cap"]) + w["signal_grant_received"] + w["type_financing"] + w["stage_planned"]
    assert s["total"] == expected
    assert sum(p for _, p in s["breakdown"]) == s["total"]


def test_inferred_signal_half_weight():
    stated = lead(opportunity_types=["supply"], signals={**{k: {"value": False} for k in SIGNALS},
                                                          "buys_target_commodity": {"value": True}})
    inferred = lead(opportunity_types=["supply"], signals={**{k: {"value": False} for k in SIGNALS},
                                                            "buys_target_commodity": {"value": True, "inferred": True}})
    d = score_lead(stated, CFG)["trading"]["total"] - score_lead(inferred, CFG)["trading"]["total"]
    assert d == CFG["scoring"]["weights"]["trading"]["signal_buys_target_commodity"] * 0.5


def test_named_partner_penalised_and_flagged():
    a = lead(opportunity_types=["offtake"], commodities=["lithium"])
    b = lead(opportunity_types=["offtake"], commodities=["lithium"], named_partner="KGHM")
    sa, sb = score_lead(a, CFG), score_lead(b, CFG)
    assert sb["named_partner_flag"] and not sa["named_partner_flag"]
    assert sb["financing"]["total"] == sa["financing"]["total"] + CFG["scoring"]["penalties"]["named_partner"]


def test_context_only_never_ranks():
    l = lead(opportunity_types=["financing", "peer"], commodities=["lithium"], context_only=True, stage="planned")
    assert score_lead(l, CFG)["overall"]["total"] < 0


def test_commodity_fit_needs_relevant_role():
    # A buyer of chrome (supply) gets no financing commodity points.
    l = lead(opportunity_types=["supply"], commodities=["chrome"])
    rules = [r for r, _ in score_lead(l, CFG)["financing"]["breakdown"]]
    assert not any(r.startswith("Commodity fit") for r in rules)


def test_overall_is_best_plus_breadth():
    l = lead(opportunity_types=["supply", "offtake"], commodities=["antimony"], stage="operating")
    s = score_lead(l, CFG)
    parts = [s[p]["total"] for p in ("financing", "trading", "processing")]
    best = max(parts)
    assert s["overall"]["total"] == round(best + 0.25 * (sum(max(0, p) for p in parts) - best), 1)


def test_scores_floor_at_zero_for_non_context():
    l = lead(stage="operating", confidence="low")
    assert score_lead(l, CFG)["financing"]["total"] == 0
