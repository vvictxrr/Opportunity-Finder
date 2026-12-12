"""Accuracy guard on the curated data: every true signal must cite evidence
that exists, every evidence item and policy point needs a URL."""
import yaml

from cmm.config import resolve
from cmm.leads import load_watchlist


def test_every_signal_has_evidence():
    raw = yaml.safe_load(open(resolve("config/countries/poland/watchlist.yaml"), encoding="utf-8"))["leads"]
    for lead in raw:
        ids = {e["id"] for e in lead.get("evidence", [])}
        assert lead.get("evidence"), lead["id"]
        for key, s in (lead.get("signals") or {}).items():
            if s.get("value"):
                assert s.get("evidence"), f"{lead['id']}.{key} has no evidence"
                assert set(s["evidence"]) <= ids, f"{lead['id']}.{key} cites unknown evidence"
        for e in lead["evidence"]:
            assert e["url"].startswith("http") and e["claim"] and e["basis"], e["id"]


def test_loaded_signals_all_backed():
    for lead in load_watchlist():
        for key, s in lead["signals"].items():
            if s["value"]:
                assert s["evidence"], (lead["id"], key)


def test_policy_points_sourced():
    pol = yaml.safe_load(open(resolve("config/countries/poland/policy.yaml"), encoding="utf-8"))
    for sec in pol["sections"]:
        for p in sec["points"]:
            assert p["url"].startswith("http") and p["text"]


def test_no_group_names_in_outputs():
    # The group and its companies must not be named anywhere. Checked against a
    # list kept outside the repo, if present (BANNED_NAMES env var, comma-separated).
    import os
    banned = [b.strip().lower() for b in os.environ.get("BANNED_NAMES", "").split(",") if b.strip()]
    if not banned:
        return
    for path in ["config/countries/poland/watchlist.yaml", "config/countries/poland/policy.yaml", "config.yaml", "README.md"]:
        text = open(resolve(path), encoding="utf-8").read().lower()
        for b in banned:
            assert b not in text, f"{b} found in {path}"
