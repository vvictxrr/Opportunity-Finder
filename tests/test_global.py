"""Global extension: packs, the global watchlist, new signals and stages, the
no-key path, the cost cap and the robots.txt AI-agent rule."""
import csv
import shutil
import urllib.robotparser

import pytest
import yaml

from mock_ai import claim, entity, payload
from cmm import extractor
from cmm.ai import CostCapReached, CostGuard
from cmm.config import NO_KEY_MESSAGE, ROOT, load_config, resolve
from cmm.extract_schema import SIGNALS, STAGES, validate_payload
from cmm.leads import load_global_watchlist, load_watchlist
from cmm.scoring import score_lead

_load = getattr(load_config, "__wrapped__", load_config)


# ---------------------------------------------------------------- data integrity
def test_global_watchlist_size_and_fields():
    cfg = load_config()
    leads = load_global_watchlist(cfg)
    assert len(leads) >= 40
    for l in leads:
        assert l["country"] and l["exchange"], l["id"]
        assert l["stage"] in STAGES, (l["id"], l["stage"])
        assert l["evidence"], l["id"]
        assert l["lat"] is not None, l["id"]


def test_global_signals_cite_existing_evidence():
    ev_ids = {}
    with open(resolve("config/global/watchlist_global_evidence.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            assert r["url"].startswith("http") and r["claim"] and r["basis"] and r["captured"], r["id"]
            ev_ids.setdefault(r["lead_id"], set()).add(r["id"])
    with open(resolve("config/global/watchlist_global.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            for part in filter(None, (p.strip() for p in r["signals"].split(";"))):
                key, _, ids = part.partition(":")
                assert key.rstrip("~") in SIGNALS, (r["id"], key)
                cited = {i.strip() for i in ids.split(",") if i.strip()}
                assert cited and cited <= ev_ids.get(r["id"], set()), (r["id"], key, cited)


def test_every_record_has_country_exchange_ticker_fields():
    for l in load_watchlist():
        assert "country" in l and "exchange" in l and "ticker" in l, l["id"]
        assert l["country"], l["id"]


def test_every_pack_is_well_formed():
    cfg = load_config()
    for code, pack in cfg["packs"].items():
        assert pack["name"] and pack["code"] == code
        for src in pack.get("sources") or []:
            assert src["id"] and src["module"], (code, src)
        pol = resolve(f"{pack['dir']}/{pack.get('policy', 'policy.yaml')}")
        if pol.exists():
            for sec in (yaml.safe_load(open(pol, encoding="utf-8")) or {}).get("sections") or []:
                for p in sec["points"]:
                    assert p["url"].startswith("http") and p["text"]


def test_adding_a_pack_is_picked_up(tmp_path):
    countries = tmp_path / "countries"
    shutil.copytree(ROOT / "config" / "countries" / "poland", countries / "poland")
    (countries / "testland").mkdir()
    (countries / "testland" / "pack.yaml").write_text(yaml.safe_dump({
        "code": "TL", "name": "Testland", "adjective": "Testish", "enabled": True, "language": "en",
        "prefilter_terms": ["testium"], "sources": [{"id": "tl_news", "module": "rss", "label": "Testland news",
                                                     "feeds": []}]}), encoding="utf-8")
    cfg = yaml.safe_load(open(ROOT / "config.yaml", encoding="utf-8"))
    cfg["paths"]["countries_dir"] = str(countries)
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    loaded = _load(str(cfg_file))
    assert {"PL", "TL"} <= set(loaded["packs"])
    from cmm.config import all_sources
    ids = {s["id"] for s in all_sources(loaded)}
    assert "tl_news" in ids and "pl_news" in ids


# ---------------------------------------------------------------- signals and stages
def test_new_signals_need_quotes_and_counterparty_in_text():
    text = ("Acme Vanadium Ltd announced its definitive feasibility study is complete. The company signed a binding "
            "offtake agreement with Wogen for 50% of output.")
    raw = payload([entity("Acme Vanadium Ltd"), entity("Wogen", "e2")], [
        claim("feasibility_study_completed", [1], "definitive feasibility study is complete"),
        claim("stage", [1], "definitive feasibility study", value_text="definitive feasibility study"),
        claim("offtake_signed", [2], "signed a binding offtake agreement", counterparty_ref="e2"),
        claim("existing_debt_or_prepayment", [2], "secured a loan from a bank")])
    out, notes = validate_payload(raw, text)
    sig = out["leads"][0]["signals"]
    assert sig["feasibility_study_completed"]["value"]
    assert sig["offtake_signed"]["value"] and sig["offtake_signed"]["counterparty"] == "Wogen"
    assert not sig["existing_debt_or_prepayment"]["value"]      # words not in text
    assert out["leads"][0]["stage"] == "dfs"
    assert notes


def test_counterparty_not_in_text_is_dropped():
    text = "Beta Mining signed an offtake agreement for its manganese."
    raw = payload([entity("Beta Mining"), entity("Glencore", "e2")],
                  [claim("offtake_signed", [1], "signed an offtake agreement", counterparty_ref="e2")])
    out, _ = validate_payload(raw, text)
    assert out["claims"][0]["counterparty_name"] == "" and out["claims"][0]["status"] == "review"


def test_stage_scores_and_feasibility_weight():
    cfg = load_config()
    base = {"id": "x", "name": "X", "commodities": ["vanadium"], "opportunity_types": ["financing"],
            "confidence": "high", "signals": {}}
    s_expl = score_lead({**base, "stage": "exploration"}, cfg)["financing"]["total"]
    s_dfs = score_lead({**base, "stage": "dfs"}, cfg)["financing"]["total"]
    assert s_dfs > s_expl
    with_fs = {**base, "stage": "dfs", "signals": {"feasibility_study_completed": {"value": True, "evidence": [1]}}}
    assert score_lead(with_fs, cfg)["financing"]["total"] > s_dfs


# ---------------------------------------------------------------- key handling and cost cap
def test_no_key_message_explains_how(monkeypatch):
    assert "ANTHROPIC_API_KEY" in NO_KEY_MESSAGE and "extract" in NO_KEY_MESSAGE


def test_no_key_skips_ai_and_runs_rules(monkeypatch, tmp_path):
    from cmm import db
    monkeypatch.setattr(extractor, "api_key", lambda: None)
    con = db.connect(str(tmp_path / "t.sqlite"))
    run = con.execute("INSERT INTO runs(started_at, dry_run) VALUES (?, 0)", (db.now(),)).lastrowid
    db.upsert_document(con, source="test", source_type="test", url="http://example.com/a", title="t",
                       published="", lang="en", sha256="x",
                       text="Australian Vanadium is seeking offtake partners for its vanadium.", country="AU")
    con.execute("UPDATE documents SET prefilter_pass=1")
    msgs = []
    stats = extractor.extract_pending(con, run, load_watchlist(), log=msgs.append)
    assert stats["ai_skipped"] == "no API key" and stats["method"] == "rules"
    assert any("ANTHROPIC_API_KEY" in m for m in msgs)


def test_cost_guard_refuses_past_cap():
    cfg = load_config()
    g = CostGuard(0.05, cfg)
    g.reserve(g.worst_case("claude-haiku-5-5", 1000, 2000))
    g.spent = 0.04
    with pytest.raises(CostCapReached):
        g.reserve(g.worst_case("claude-haiku-5-5", 200_000, 2000))


def test_default_cost_caps_are_five_dollars_and_the_final_check_is_off():
    cfg = load_config()["ai"]
    assert cfg["caps_usd"] == {"scan": 5.0, "final": 5.0}
    assert cfg["tiers"]["final"]["enabled"] is False
    assert all(t["model"] in cfg["prices"] for t in cfg["tiers"].values())


# ---------------------------------------------------------------- robots.txt AI rule
def _fetcher_with_robots(lines, url_base="https://example.org"):
    from cmm.http import PoliteFetcher
    f = PoliteFetcher(load_config())
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(lines)
    low = urllib.robotparser.RobotFileParser()
    low.parse([x.lower() for x in lines])
    f._robots[url_base] = rp
    f._robots_lower[url_base] = low
    return f


def test_robots_ai_agent_rule_is_honoured():
    f = _fetcher_with_robots(["User-agent: ClaudeBot", "Disallow: /", "", "User-agent: *", "Allow: /"])
    ok, status, _ = f.robots_verdict("https://example.org/news/1")
    assert not ok and status == "robots_disallowed_ai"


def test_robots_case_insensitive_path():
    f = _fetcher_with_robots(["User-agent: *", "Disallow: /EN/News-Room/"])
    ok, status, _ = f.robots_verdict("https://example.org/en/news-room/item")
    assert not ok and status == "robots_disallowed"


def test_robots_plain_allow():
    f = _fetcher_with_robots(["User-agent: *", "Disallow: /private/"])
    assert f.robots_verdict("https://example.org/news/1")[0]
