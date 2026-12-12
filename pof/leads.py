"""Assemble the lead list: the curated watchlist plus anything the extractor
found in scanned documents, each signal with its evidence, then scored."""
from __future__ import annotations

import json

import yaml

from .config import load_config, resolve
from .extract_schema import SIGNALS
from .prefilter import fold
from .scoring import score_lead


def load_watchlist(cfg=None) -> list[dict]:
    cfg = cfg or load_config()
    with open(resolve(cfg["paths"]["watchlist"]), encoding="utf-8") as f:
        data = yaml.safe_load(f)
    leads = data["leads"]
    for lead in leads:
        ev = {e["id"]: e for e in lead.get("evidence", [])}
        sigs = {}
        for key in SIGNALS:
            s = (lead.get("signals") or {}).get(key)
            if not s or not s.get("value"):
                sigs[key] = {"value": False, "evidence": []}
                continue
            refs = [ev[i] for i in s.get("evidence", []) if i in ev]
            if not refs:  # accuracy rule: no evidence, no signal
                sigs[key] = {"value": False, "evidence": [], "rejected": "no evidence attached"}
                continue
            sigs[key] = {"value": True, "inferred": bool(s.get("inferred")), "amount": s.get("amount", ""),
                         "evidence": [{"kind": "curated", **r} for r in refs]}
        lead["signals"] = sigs
        lead["origin"] = "watchlist"
        lead["documents"] = []
    return leads


def load_policy(cfg=None) -> dict:
    cfg = cfg or load_config()
    with open(resolve(cfg["paths"]["policy"]), encoding="utf-8") as f:
        return yaml.safe_load(f)


def _match(name: str, watchlist: list[dict]) -> dict | None:
    f = fold(name)
    for w in watchlist:
        for alias in [w["name"]] + w.get("aliases", []):
            a = fold(alias)
            if len(a) > 3 and (a in f or f in a):
                return w
    return None


def merge_extractions(con, leads: list[dict]) -> list[dict]:
    """Attach validated extraction results. Prefers AI extractions when both exist."""
    rows = con.execute(
        "SELECT e.*, d.url, d.title, d.source, d.published FROM extractions e JOIN documents d ON d.id=e.document_id"
        " ORDER BY CASE e.method WHEN 'ai' THEN 0 ELSE 1 END").fetchall()
    seen_docs = set()
    for r in rows:
        if (r["document_id"], r["method"]) in seen_docs:
            continue
        if r["method"] == "rules" and (r["document_id"], "ai") in seen_docs:
            continue
        seen_docs.add((r["document_id"], r["method"]))
        doc = {"url": r["url"], "title": r["title"], "source": r["source"], "published": r["published"],
               "method": r["method"]}
        for x in json.loads(r["payload"]).get("leads", []):
            target = _match(x["company"], leads)
            if target is None:
                if r["method"] != "ai":
                    continue  # rules only attach to known companies
                target = {
                    "id": "scan-" + fold(x["company"]).replace(" ", "-")[:40], "name": x["company"], "aliases": [],
                    "listing": x.get("listing_status", "unknown"), "listing_confirmed": False,
                    "location": x.get("location", ""), "voivodeship": x.get("voivodeship", ""), "lat": None, "lon": None,
                    "what_it_does": x.get("what_it_does", ""), "commodities": x.get("commodities", []),
                    "feedstock": x.get("feedstock", ""), "stage": x.get("stage", "unknown"),
                    "capacity": x.get("capacity", ""), "opportunity_types": x.get("opportunity_types", []),
                    "context_only": "peer" in (x.get("opportunity_types") or []),
                    "named_partner": x.get("named_trading_partner", ""), "confidence": "medium",
                    "signals": {k: {"value": False, "evidence": []} for k in SIGNALS},
                    "evidence": [], "risks": [], "next_step": "New from scan: review the source documents.",
                    "origin": "scan", "documents": [], "summary": x.get("summary", ""),
                }
                leads.append(target)
            target["documents"].append({**doc, "summary": x.get("summary", "")})
            if not target.get("named_partner") and x.get("named_trading_partner"):
                target["named_partner"] = x["named_trading_partner"]
            for key, s in (x.get("signals") or {}).items():
                if not s.get("value"):
                    continue
                slot = target["signals"].setdefault(key, {"value": False, "evidence": []})
                slot["value"] = True
                slot.setdefault("inferred", False)
                if s.get("amount") and not slot.get("amount"):
                    slot["amount"] = s["amount"]
                slot["evidence"].append({"kind": "document", "method": r["method"], "quote_original": s["quote_original"],
                                         "quote_english": s.get("quote_english", ""), "url": r["url"],
                                         "source": r["source"], "title": r["title"], "basis": "document"})
    return leads


def build_leads(con=None, cfg=None) -> list[dict]:
    cfg = cfg or load_config()
    leads = load_watchlist(cfg)
    if con is not None:
        leads = merge_extractions(con, leads)
    for lead in leads:
        lead["scores"] = score_lead(lead, cfg)
    leads.sort(key=lambda l: l["scores"]["overall"]["total"], reverse=True)
    return leads
