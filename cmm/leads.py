"""Assemble the lead list: every country pack's curated watchlist, the global
watchlist (CSV) and anything the extractor found in scanned documents, each
signal with its evidence, then scored."""
from __future__ import annotations

import csv
import json
from functools import lru_cache
from pathlib import Path

import yaml

from .config import country_code, country_name, load_config, resolve
from .extract_schema import SIGNALS
from .prefilter import fold
from .scoring import score_lead


def _resolve_signals(lead: dict) -> None:
    """Accuracy rule: a signal is true only if it cites evidence that exists."""
    ev = {e["id"]: e for e in lead.get("evidence", [])}
    sigs = {}
    for key in SIGNALS:
        s = (lead.get("signals") or {}).get(key)
        if not s or not s.get("value"):
            sigs[key] = {"value": False, "evidence": []}
            continue
        refs = [ev[i] for i in s.get("evidence", []) if i in ev]
        if not refs:
            sigs[key] = {"value": False, "evidence": [], "rejected": "no evidence attached"}
            continue
        sigs[key] = {"value": True, "inferred": bool(s.get("inferred")), "amount": s.get("amount", ""),
                     "counterparty": s.get("counterparty", ""),
                     "evidence": [{"kind": "curated", **r} for r in refs]}
    lead["signals"] = sigs


def _finish(lead: dict, origin: str, cfg: dict) -> dict:
    lead.setdefault("region", lead.pop("voivodeship", "") if "voivodeship" in lead else "")
    lead["country"] = country_code(cfg, lead.get("country", ""))
    lead["country_name"] = country_name(cfg, lead["country"])
    lead.setdefault("exchange", "")
    lead.setdefault("ticker", "")
    lead.setdefault("aliases", [])
    lead.setdefault("risks", [])
    _resolve_signals(lead)
    if lead["signals"]["offtake_signed"]["value"] and not lead.get("named_partner"):
        lead["named_partner"] = lead["signals"]["offtake_signed"].get("counterparty", "")
    lead["origin"] = origin
    lead["documents"] = []
    if lead.get("lat") in (None, "") or lead.get("lon") in (None, ""):
        lat, lon, note = locate(lead.get("country", ""), lead.get("region", ""), cfg)
        lead["lat"], lead["lon"] = lat, lon
        if lat is not None:
            extra = lead.get("coords_note", "")
            lead["coords_note"] = f"{note} {extra}".strip()
    else:
        lead["lat"], lead["lon"] = float(lead["lat"]), float(lead["lon"])
    return lead


# ---------------------------------------------------------------- geography
@lru_cache(maxsize=2)
def _centroids(path: str) -> dict:
    out = {}
    p = Path(path)
    if not p.exists():
        return out
    with open(p, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out[(r["country"].upper(), fold(r["region"]))] = (float(r["lat"]), float(r["lon"]))
    return out


def locate(country: str, region: str, cfg: dict) -> tuple[float | None, float | None, str]:
    """Approximate map position from the region (state/province) or the country.
    Always labelled approximate: it is not the project's location."""
    c = _centroids(str(resolve(cfg["paths"]["region_centroids"])))
    if region and (country.upper(), fold(region)) in c:
        lat, lon = c[(country.upper(), fold(region))]
        return lat, lon, f"Approximate: centre of {region}, not the project site."
    if (country.upper(), "") in c:
        lat, lon = c[(country.upper(), "")]
        return lat, lon, f"Approximate: centre of {country_name(cfg, country)}; project site not captured."
    return None, None, ""


# ---------------------------------------------------------------- loaders
def load_pack_watchlist(pack: dict, cfg: dict) -> list[dict]:
    path = Path(pack["dir"]) / pack.get("watchlist", "watchlist.yaml")
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    leads = data.get("leads") or []
    for lead in leads:
        lead.setdefault("country", pack["code"])
        lead["pack"] = pack["slug"]
        _finish(lead, "watchlist", cfg)
    return leads


def _split(v: str, sep: str = "|") -> list[str]:
    return [x.strip() for x in (v or "").split(sep) if x.strip()]


def _bool(v) -> bool:
    return str(v).strip().lower() in ("true", "yes", "1", "y")


def load_global_watchlist(cfg: dict) -> list[dict]:
    """watchlist_global.csv (one row per company) + watchlist_global_evidence.csv
    (one row per sourced claim). Signals cite evidence ids: e.g.
    `offtake_signed:aru2,aru3; feasibility_study_completed:aru1`."""
    wl = resolve(cfg["paths"]["global_watchlist"])
    if not wl.exists():
        return []
    ev_path = resolve(cfg["paths"]["global_evidence"])
    evidence: dict[str, list[dict]] = {}
    if ev_path.exists():
        with open(ev_path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                e = {k: (v or "").strip() for k, v in r.items()}
                e["url_uncertain"] = _bool(e.get("url_uncertain"))
                evidence.setdefault(e.pop("lead_id"), []).append(e)
    leads = []
    with open(wl, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            r = {k: (v or "").strip() for k, v in r.items()}
            signals = {}
            amounts = dict(x.split("=", 1) for x in _split(r.get("signal_amounts", ""), ";") if "=" in x)
            for part in _split(r.get("signals", ""), ";"):
                key, _, ids = part.partition(":")
                key = key.strip()
                inferred = key.endswith("~")
                key = key.rstrip("~")
                signals[key] = {"value": True, "evidence": _split(ids, ","), "inferred": inferred,
                                "amount": amounts.get(key, "")}
            if "offtake_signed" in signals:
                signals["offtake_signed"]["counterparty"] = r.get("named_partner", "")
            exch, tick = r.get("exchange", ""), r.get("ticker", "")
            lead = {
                "id": r["id"], "name": r["name"], "aliases": _split(r.get("aliases", "")),
                "country": r.get("country", ""), "region": r.get("region", ""), "location": r.get("location", ""),
                "exchange": exch, "ticker": tick,
                "listing": f"{exch}: {tick}" if exch and tick else (exch or "unknown"),
                "listing_confirmed": _bool(r.get("listing_confirmed")), "listing_note": r.get("listing_note", ""),
                "project": r.get("project", ""), "what_it_does": r.get("what_it_does", ""),
                "commodities": _split(r.get("commodities", "")), "feedstock": r.get("feedstock", ""),
                "stage": r.get("stage", "unknown") or "unknown", "capacity": r.get("capacity", ""),
                "opportunity_types": _split(r.get("opportunity_types", "")),
                "context_only": _bool(r.get("context_only")), "named_partner": r.get("named_partner", ""),
                "confidence": r.get("confidence", "medium") or "medium", "signals": signals,
                "evidence": evidence.get(r["id"], []), "risks": _split(r.get("risks", "")),
                "next_step": r.get("next_step", ""), "sec_cik": r.get("sec_cik", ""), "news_url": r.get("news_url", ""),
                "lat": r.get("lat") or None, "lon": r.get("lon") or None, "coords_note": r.get("coords_note", ""),
                "mineralogy_note": r.get("mineralogy_note", ""), "pack": "global",
            }
            leads.append(_finish(lead, "watchlist", cfg))
    return leads


def load_watchlist(cfg=None, include_global: bool = True) -> list[dict]:
    cfg = cfg or load_config()
    leads = []
    for pack in cfg["packs"].values():
        leads += load_pack_watchlist(pack, cfg)
    if include_global:
        seen = {l["id"] for l in leads}
        leads += [l for l in load_global_watchlist(cfg) if l["id"] not in seen]
    return leads


def load_policy(cfg=None, country: str | None = None) -> dict:
    """Policy and funding points. With a country: that pack's points (or none).
    Without: every pack's sections, each tagged with its country."""
    cfg = cfg or load_config()
    out = {"sections": []}
    for code, pack in cfg["packs"].items():
        if country and code != country_code(cfg, country):
            continue
        path = Path(pack["dir"]) / pack.get("policy", "policy.yaml")
        if not path.exists():
            continue
        with open(path, encoding="utf-8") as f:
            pol = yaml.safe_load(f) or {}
        for sec in pol.get("sections") or []:
            sec["country"] = code
            sec["country_name"] = pack.get("name", code)
        if country:
            return pol
        out["sections"] += pol.get("sections") or []
        out.setdefault("defaults", pol.get("defaults", {}))
    return out


# ---------------------------------------------------------------- scan results
def merge_extractions(con, leads: list[dict], cfg: dict | None = None) -> list[dict]:
    """Attach the accepted claims of every current extraction to its company.

    A name is matched by entities.EntityIndex or by a person's decision, never
    by a loose comparison. Names waiting in match_queue are left out until a
    person decides. AI readings are preferred over rules for the same document."""
    from .entities import index_for, new_entity_id, resolve_in_document
    from .extractor import RULES_VERSION

    cfg = cfg or load_config()
    index = index_for(leads, con)
    by_id = {l["id"]: l for l in leads}
    rows = con.execute(
        "SELECT e.*, d.url, d.title, d.source, d.published FROM extractions e JOIN documents d ON d.id=e.document_id"
        " WHERE (e.method='ai' AND COALESCE(e.schema_version,'')<>'') OR (e.method='rules' AND e.model=?)"
        " ORDER BY e.document_id, CASE e.method WHEN 'ai' THEN 0 ELSE 1 END, e.id DESC", (RULES_VERSION,)).fetchall()
    seen_docs = set()
    for r in rows:
        if r["document_id"] in seen_docs:
            continue
        seen_docs.add(r["document_id"])
        doc = {"url": r["url"], "title": r["title"], "source": r["source"], "published": r["published"],
               "method": r["method"], "method_label": METHOD_LABELS[r["method"]]}
        for x in json.loads(r["payload"]).get("leads", []):
            m = resolve_in_document(con, index, x["name_as_written"], document_id=r["document_id"], krs=x["krs"],
                                    nip=x["nip"], queue=False)
            if m.status != "matched" and x["company"] != x["name_as_written"] and m.reason != DECIDED_DIFFERENT:
                m = index.match(x["company"], krs=x["krs"], nip=x["nip"])
            if m.status == "review":
                continue
            eid = m.entity_id or new_entity_id(x["name_as_written"] if m.reason == DECIDED_DIFFERENT else x["company"])
            target = by_id.get(eid)
            if target is None:
                if r["method"] != "ai":
                    continue  # rules only attach to known companies
                target = by_id[eid] = _scan_lead(eid, x, cfg)
                leads.append(target)
            target["documents"].append({**doc, "summary": x.get("summary", "")})
            if not target.get("named_partner") and x.get("named_trading_partner"):
                target["named_partner"] = x["named_trading_partner"]
            for key, s in (x.get("signals") or {}).items():
                if s.get("value"):
                    _attach(target["signals"].setdefault(key, {"value": False, "evidence": []}), s, doc)
    return leads


METHOD_LABELS = {"ai": "read by AI", "rules": "matched by rules, not AI"}
DECIDED_DIFFERENT = "a person said this is another company"


def _attach(slot: dict, s: dict, doc: dict) -> None:
    """Add a document's evidence to a signal. A stated fact from a document
    replaces an inference: the signal is no longer 'inferred', and its amount
    and counterparty come from the document."""
    was_inferred = slot.get("inferred") or not slot.get("value")
    slot.update(value=True, inferred=False)
    for k in ("amount", "counterparty"):
        if s.get(k) and (was_inferred or not slot.get(k)):
            slot[k] = s[k]
    slot["evidence"].append({"kind": "document", "method": doc["method"], "method_label": doc["method_label"],
                             "quote_original": s["quote_original"], "quote_english": s.get("quote_english", ""),
                             "url": doc["url"], "source": doc["source"], "title": doc["title"], "basis": "document"})


def _scan_lead(eid: str, x: dict, cfg: dict) -> dict:
    """A company first seen in a scanned document."""
    code = country_code(cfg, x["country"]) if x.get("country") else ""
    lat, lon, note = locate(code, x.get("region", ""), cfg)
    exch, tick = x.get("exchange", ""), x.get("ticker", "")
    return {
        "id": eid, "name": x["company"], "aliases": [],
        "country": code, "country_name": country_name(cfg, code) if code else "Unknown",
        "exchange": exch, "ticker": tick,
        "listing": f"{exch}: {tick}" if exch and tick else (exch or x.get("listing_status", "unknown")),
        "listing_confirmed": bool(exch and tick),
        "location": x.get("location", ""), "region": x.get("region", ""), "lat": lat, "lon": lon, "coords_note": note,
        "what_it_does": x.get("what_it_does", ""), "commodities": x.get("commodities", []),
        "feedstock": x.get("feedstock", ""), "stage": x.get("stage", "unknown"), "capacity": x.get("capacity", ""),
        "opportunity_types": x.get("opportunity_types", []), "context_only": "peer" in (x.get("opportunity_types") or []),
        "named_partner": x.get("named_trading_partner", ""), "confidence": "medium",
        "signals": {k: {"value": False, "evidence": []} for k in SIGNALS},
        "evidence": [], "risks": [], "next_step": "New from scan: review the source documents.",
        "origin": "scan", "documents": [], "summary": x.get("summary", ""), "pack": "scan"}


def build_leads(con=None, cfg=None, country: str | None = None) -> list[dict]:
    cfg = cfg or load_config()
    leads = load_watchlist(cfg)
    if con is not None:
        leads = merge_extractions(con, leads, cfg)
    if country:
        code = country_code(cfg, country)
        leads = [l for l in leads if l.get("country") == code]
    for lead in leads:
        lead["scores"] = score_lead(lead, cfg)
    leads.sort(key=lambda l: l["scores"]["overall"]["total"], reverse=True)
    return leads
