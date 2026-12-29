"""Transparent points-based scoring, separately for each part of the group,
plus an overall score. Weights live in config.yaml -> scoring. Every rule that
fires is recorded in the breakdown so the total can be audited line by line."""
from __future__ import annotations

from .config import load_config

PARTS = ("financing", "trading", "processing")


def _sig(lead: dict, key: str) -> tuple[bool, bool]:
    s = (lead.get("signals") or {}).get(key) or {}
    return bool(s.get("value")), bool(s.get("inferred"))


def _commodity_hits(lead: dict, wanted: list[str]) -> list[str]:
    """Whole words only: "chrome" matches "chrome ore", "tin" does not match "platinum"."""
    have = {c.lower() for c in lead.get("commodities") or []}
    wanted_sets = [set(w.lower().split()) for w in wanted]
    return sorted({c for c in have if any(set(c.split()) <= w or w <= set(c.split()) for w in wanted_sets)})


def score_part(lead: dict, part: str, cfg: dict) -> dict:
    sc = cfg["scoring"]
    w = sc["weights"][part]
    factor = float(sc.get("inferred_signal_factor", 0.5))
    rows: list[tuple[str, float]] = []

    # Commodity fit only counts where the lead's role matters to this part:
    # a producer/offtake for financing, a buyer/seller for trading, a waste
    # source for processing.
    relevant = {"financing": {"financing", "offtake"}, "trading": {"supply", "offtake"},
                "processing": {"feedstock"}}[part]
    hits = _commodity_hits(lead, sc["commodities"][part]) if relevant & set(lead.get("opportunity_types") or []) else []
    if hits and "commodity_match" in w:
        pts = min(len(hits) * w["commodity_match"], w.get("commodity_cap", 10 ** 6))
        rows.append((f"Commodity fit: {', '.join(hits)}", pts))

    signal_rules = {
        "financing": [("raising_capital", "signal_raising_capital", "Raising capital"),
                      ("funding_gap", "signal_funding_gap", "Funding gap stated"),
                      ("grant_received", "signal_grant_received", "Grant received (co-finance needed)"),
                      ("seeking_offtake", "signal_seeking_offtake", "Seeking offtake/trading partner"),
                      ("seeking_investor", "signal_seeking_investor", "Seeking strategic investor/partner"),
                      ("production_within_24m", "signal_production_24m", "Production within 24 months"),
                      ("feasibility_study_completed", "signal_feasibility_completed", "Feasibility study (PFS/DFS) completed"),
                      ("existing_debt_or_prepayment", "signal_existing_debt", "Existing debt/prepayment ranks ahead")],
        "trading": [("buys_target_commodity", "signal_buys_target_commodity", "Buys JV commodities"),
                    ("seeking_offtake", "signal_seeking_offtake", "Seeking offtake/trading partner")],
        "processing": [("seeking_feedstock", "signal_seeking_feedstock", "Seeking feedstock")],
    }[part]
    for key, wkey, label in signal_rules:
        val, inferred = _sig(lead, key)
        if val and wkey in w:
            pts = w[wkey] * (factor if inferred else 1)
            rows.append((label + (" (inferred, half weight)" if inferred else ""), pts))

    have = set(lead.get("opportunity_types") or [])
    for t in ("financing", "offtake", "supply", "feedstock", "peer"):  # fixed order for the breakdown
        if t not in have:
            continue
        k = f"type_{t}"
        if k in w:
            rows.append((f"Opportunity type: {t}", w[k]))

    stage = lead.get("stage") or "unknown"
    if f"stage_{stage}" in w and w[f"stage_{stage}"]:
        rows.append((f"Stage: {stage}", w[f"stage_{stage}"]))

    if part == "processing" and "chromite" in (lead.get("feedstock", "") + " " + lead.get("mineralogy_note", "")).lower() \
            and "not chromite" not in lead.get("mineralogy_note", "").lower():
        rows.append(("Chromite/chrome-bearing material stated", w["chromite_mineralogy_bonus"]))

    positive = sum(p for _, p in rows)
    if positive > 0 or lead.get("context_only"):
        rows.extend(_penalties(lead, sc))
    total = sum(p for _, p in rows)
    if total < 0 and not lead.get("context_only"):
        rows.append(("Floor at zero (no fit for this part)", -total))
        total = 0.0
    return {"total": round(total, 1), "breakdown": [(r, round(p, 1)) for r, p in rows]}


def _penalties(lead: dict, sc: dict) -> list[tuple[str, float]]:
    pen = sc["penalties"]
    rows = []
    if lead.get("named_partner"):
        rows.append((f"Named trading/offtake partner: {lead['named_partner']}", pen["named_partner"]))
    elif ((lead.get("signals") or {}).get("offtake_signed") or {}).get("value") and "offtake_signed_unnamed" in pen:
        rows.append(("Offtake already signed (buyer not named)", pen["offtake_signed_unnamed"]))
    if lead.get("context_only"):
        rows.append(("Context/peer only, not a lead", pen["context_only"]))
    conf = lead.get("confidence", "medium")
    if f"confidence_{conf}" in pen:
        rows.append((f"Confidence: {conf}", pen[f"confidence_{conf}"]))
    return rows


def score_lead(lead: dict, cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    parts = {p: score_part(lead, p, cfg) for p in PARTS}
    totals = {p: parts[p]["total"] for p in PARTS}
    best = max(PARTS, key=lambda p: totals[p])
    breadth = float(cfg["scoring"]["overall"]["breadth_factor"])
    others = sum(max(0.0, totals[p]) for p in PARTS if p != best)
    overall = round(totals[best] + breadth * others, 1)
    return {
        **parts,
        "overall": {"total": overall, "best_fit": best,
                    "breakdown": [(f"Best part: {cfg['scoring']['group_parts'][best]}", totals[best]),
                                  (f"Breadth: {breadth} x other parts' positive scores", round(breadth * others, 1))]},
        "fits": [p for p in PARTS if totals[p] >= 30],
        "named_partner_flag": bool(lead.get("named_partner"))
        or bool(((lead.get("signals") or {}).get("offtake_signed") or {}).get("value")),
    }
