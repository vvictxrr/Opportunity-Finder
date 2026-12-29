"""How much a named buyer could use: capacity x published consumption.

An estimate is made only if both numbers have a source that was opened. If not,
the answer is 'not estimated' and why. Inputs are in config/market.yaml."""
from __future__ import annotations

import math

from ..config import load_config

RANGE = ("low", "base", "high")


def _problem(item: dict | None, what: str) -> str:
    """Why this input cannot be used, or ''."""
    if not item:
        return f"no {what} found"
    if item.get("opened") is not True:
        return f"the {what} was seen only in a search summary or a blocked page, not opened"
    for key in ("source_url", "source_name", "accessed_date", "unit"):
        if not item.get(key):
            return f"the {what} has no {key}"
    values = [item.get(k) for k in RANGE]
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0 for v in values):
        return f"the {what} is not a set of positive numbers"
    if values != sorted(values):
        return f"the {what} range is not in order (low, base, high)"
    return ""


def _not_estimated(hs: str, entry: dict, why: str) -> dict:
    return {"status": "not estimated", "label": "not estimated", "hs_code": hs, "commodity": entry.get("commodity", ""),
            "buyer": entry.get("buyer", ""), "why": why, "low": None, "base": None, "high": None, "unit": "t a year",
            "formula": "", "inputs": [], "would_change_it": entry.get("next_step", ""), "caution": entry.get("caution", ""),
            "claim_ids": []}


def _estimate(hs: str, entry: dict) -> dict:
    cap, use = entry.get("capacity"), entry.get("intensity")
    problems = [p for p in (_problem(cap, "capacity"), _problem(use, "consumption per tonne")) if p]
    if problems:
        extra = entry.get("why", "")
        return _not_estimated(hs, entry, "; ".join(problems) + "." + (f" {extra}" if extra else ""))
    low, base, high = (cap[k] * use[k] for k in RANGE)
    return {
        "status": "estimate", "label": "estimate", "claim_label": "inferred", "hs_code": hs,
        "commodity": entry["commodity"], "buyer": entry["buyer"], "why": "",
        "low": low, "base": base, "high": high, "unit": "t a year",
        "formula": f"{cap['unit']} x {use['unit']}: {cap['base']:,.0f} x {use['base']:.10g} = {base:,.0f} t a year",
        "inputs": [dict({k: i.get(k, "") for k in (*RANGE, "unit", "source_name", "source_url", "published_date",
                                                   "accessed_date", "quote", "note")}, name=n)
                   for n, i in (("capacity", cap), ("consumption per tonne", use))],
        "would_change_it": entry.get("would_change_it", ""), "caution": entry.get("caution", ""), "claim_ids": [],
    }


def buyer_estimates(con, hs_code: str, cfg: dict | None = None) -> list[dict]:
    """One result per buyer or commodity listed for this customs code. Never empty.

    `con` is part of the agreed interface. It is not used yet: capacities come
    from the config file until capacity claims are in the database."""
    hs = str(hs_code).strip()
    entries = (cfg or load_config()).get("market", {}).get("estimates") or []
    hits = [e for e in entries if hs in [str(c) for c in e["hs_codes"]]]
    if not hits:
        return [_not_estimated(hs, {}, "no buyer capacity and no consumption per tonne have been collected for this code.")]
    return [_estimate(hs, e) for e in hits]
