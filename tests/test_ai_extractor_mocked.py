"""The AI path with a fake client: checks the request shape, JSON parsing,
cost accounting and that the validator still filters the model's output.
No network, no key needed."""
import copy
import json
import types

import cmm.extractor as ex
from cmm.config import load_config
from cmm.extract_schema import SIGNALS, validate_payload

DOC = {"text": "Grupa Virtus pozyskała 15 mln zł z emisji akcji na projekt odzysku metali z hałd.",
       "title": "t", "published": "2026-05-01", "source": "test"}


def _fake_payload():
    sig = {k: {"value": False, "quote_original": "", "quote_english": "", "amount": ""} for k in SIGNALS}
    sig["raising_capital"] = {"value": True, "quote_original": "Grupa Virtus pozyskała 15 mln zł z emisji akcji",
                              "quote_english": "Grupa Virtus raised PLN 15m from a share issue", "amount": "PLN 15m"}
    sig["seeking_offtake"] = {"value": True, "quote_original": "szuka odbiorców", "quote_english": "", "amount": ""}
    return {"leads": [{"company": "Grupa Virtus", "location": "", "voivodeship": "", "listing_status": "unknown",
                       "what_it_does": "", "commodities": [], "feedstock": "", "stage": "planned", "capacity": "",
                       "named_trading_partner": "", "signals": sig, "opportunity_types": ["feedstock"], "summary": ""}]}


def test_ai_request_shape_cost_and_validation(monkeypatch):
    calls = []

    class FakeMessages:
        def create(self, **kw):
            calls.append(kw)
            return types.SimpleNamespace(
                stop_reason="end_turn",
                usage=types.SimpleNamespace(input_tokens=1000, output_tokens=500),
                content=[types.SimpleNamespace(type="text", text=json.dumps(_fake_payload()))])

    class FakeClient:
        def __init__(self, **kw):
            self.messages = FakeMessages()
            self.beta = types.SimpleNamespace(messages=FakeMessages())

    import anthropic
    monkeypatch.setattr(anthropic, "Anthropic", FakeClient)
    monkeypatch.setattr(ex, "api_key", lambda: "test")
    cfg = copy.deepcopy(load_config())
    raw, usage = ex.ai_extract_document(DOC, cfg, ex.CostGuard(5.0))
    kw = calls[0]
    assert kw["model"] == "claude-sonnet-5-5"
    assert kw["output_config"]["format"]["type"] == "json_schema"
    assert kw["fallbacks"] == "default" and kw["betas"] == ["server-side-fallback-2026-07-01"]
    assert usage["cost_usd"] == (1000 * 2.0 + 500 * 10.0) / 1e6
    payload, rejected = validate_payload(raw, DOC["text"])
    s = payload["leads"][0]["signals"]
    assert s["raising_capital"]["value"] and s["raising_capital"]["quote_english"]
    assert not s["seeking_offtake"]["value"]          # invented quote rejected
    assert any("seeking_offtake" in r for r in rejected)


def test_cost_cap_stops_calls(monkeypatch):
    monkeypatch.setattr(ex, "api_key", lambda: "test")
    guard = ex.CostGuard(0.0)
    import pytest
    with pytest.raises(RuntimeError):
        ex.ai_extract_document(DOC, copy.deepcopy(load_config()), guard)
