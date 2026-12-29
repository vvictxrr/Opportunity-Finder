"""Curated, git-tracked country data: entities.yaml, evidence.yaml and
opportunities.yaml in each pack folder. The format is described at the top of
each file in config/countries/poland/ and in docs/ARCHITECTURE.md.

The files are the master copy. sync_curated() loads them into the database,
which is not in git. Loading twice changes nothing, and never overwrites the
user's own work (pipeline status, notes, reviewed claims)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import yaml

from . import store
from .claim_fields import SPECS
from .db import now
from .entities import regon9, valid_krs, valid_nip
from .quantities import phrase_in
from .safe import safe_url

FILES = ("entities", "evidence", "opportunities")
CONTEXT_FIELD = "context"     # evidence that supports the story but is not one of the scored fields

_ENTITY = {"id", "legal_name", "kind", "legal_form", "country", "krs", "nip", "regon", "lei", "identity_status",
           "source_url", "checked_at", "notes", "names", "links", "isin", "exchange", "ticker"}
_NAME = {"name", "type", "auto_match", "source_url", "valid_from", "valid_to"}
_LINK = {"to", "relation", "share_pct", "source_url", "as_of"}
_EVIDENCE = {"id", "entity", "field", "assertion", "statement", "label", "evidence_level", "basis", "quote_original",
             "quote_lang", "quote_english", "translation_status", "source_name", "source_url", "url_uncertain",
             "published_date", "accessed_date", "value_text", "value_normalised", "value_num", "value_unit", "value_currency",
             "value_per_year", "commodity", "counterparty_name", "counterparty", "date_text", "date_start", "date_end", "event_key"}
_OPPORTUNITY = {"id", "entity", "title", "country", "businesses", "summary", "first_question", "inputs", "evidence",
                "not_recommended", "pipeline_status", "details"}
# What the briefing and dashboard show next to an opportunity, beyond the shared table's columns.
# Read back with opportunity_details().
_DETAILS = {"type", "commodity", "region", "lat", "lon", "coordinates_source", "next_step", "questions", "risks",
            "unknowns", "checked_at",
            "hold_reason"}     # a person's judgement that keeps the lead off the main list. Scores do not change
_LISTING = ("isin", "exchange", "ticker")
_RELATIONS = ("parent_of", "operates", "owns_share", "formerly", "partner_of")


class CuratedError(ValueError):
    """Lists every problem found, one per line."""


@dataclass
class Curated:
    entities: list[dict] = field(default_factory=list)
    evidence: list[dict] = field(default_factory=list)
    opportunities: list[dict] = field(default_factory=list)


def _plain(v):
    """YAML turns 2026-06-01 into a date; the tables want text."""
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    return [_plain(x) for x in v] if isinstance(v, list) else v


def load_curated(pack_dir, known_entities=()) -> Curated:
    """Read and check one folder. `known_entities`: ids defined elsewhere, such
    as the watchlist. Raises CuratedError listing every problem."""
    out, bad = Curated(), []
    for name in FILES:
        path = Path(pack_dir) / f"{name}.yaml"
        if not path.exists():
            continue
        try:
            rows = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get(name) or []
        except yaml.YAMLError as e:
            raise CuratedError(f"{path.name}: not valid YAML: {e}") from e
        seen = set()
        for i, row in enumerate(rows, 1):
            rid = row.get("id") if isinstance(row, dict) else None
            if not rid or not isinstance(rid, str):
                bad.append(f"{path.name}: item {i} has no id")
            elif rid in seen:
                bad.append(f"{path.name}: id '{rid}' is used twice")
            else:
                seen.add(rid)
                getattr(out, name).append(_plain(row))
    ids = {e["id"] for e in out.entities} | set(known_entities)
    evidence = {e["id"]: e for e in out.evidence}
    for e in out.entities:
        bad += [f"entities.yaml: {e['id']}: {p}" for p in _check_entity(e, ids)]
    for e in out.evidence:
        bad += [f"evidence.yaml: {e['id']}: {p}" for p in _check_evidence(e, ids, evidence)]
    for o in out.opportunities:
        bad += [f"opportunities.yaml: {o['id']}: {p}" for p in _check_opportunity(o, ids, evidence)]
    if bad:
        raise CuratedError("\n".join(bad))
    return out


def _unknown(row: dict, allowed: set) -> list[str]:
    extra = set(row) - allowed
    return [f"unknown key(s): {', '.join(sorted(extra))}"] if extra else []


def _one_of(row: dict, key: str, allowed, required=False) -> list[str]:
    v = row.get(key)
    if v in (None, "") and not required:
        return []
    return [] if v in allowed else [f"{key} must be one of {', '.join(allowed)}; got {v!r}"]


def _check_url(row: dict, key: str) -> list[str]:
    return [f"{key} is not a web address"] if row.get(key) and not safe_url(row[key]) else []


def _check_entity(e: dict, ids: set) -> list[str]:
    p = _unknown(e, _ENTITY) + _check_url(e, "source_url")
    p += _one_of(e, "identity_status", ("confirmed", "unverified", "rejected"))
    p += _one_of(e, "kind", ("company", "project", "site", "public_body", "other"))
    if not e.get("legal_name"):
        p.append("legal_name is missing")
    for key, ok, what in (("krs", valid_krs, "10 digits"), ("nip", valid_nip, "a valid NIP"), ("regon", regon9, "a valid REGON")):
        v = e.get(key)
        if v and not isinstance(v, str):
            p.append(f"{key} must be in quotes, or leading zeros are lost")
        elif v and not ok(v):
            p.append(f"{key} {v!r} is not {what}")
    if e.get("isin") and not valid_isin(str(e["isin"])):
        p.append(f"isin {e['isin']!r} fails its check digit")
    if e.get("identity_status") == "confirmed" and not (e.get("source_url") and e.get("checked_at")):
        p.append("a confirmed identity needs source_url and checked_at")
    for n in e.get("names") or []:
        p += _unknown(n, _NAME) + _one_of(n, "type", store.NAME_TYPES, required=True)
        if not n.get("name"):
            p.append("a name entry has no name")
    for l in e.get("links") or []:
        p += _unknown(l, _LINK) + _one_of(l, "relation", _RELATIONS, required=True)
        if l.get("to") not in ids:
            p.append(f"link to unknown entity {l.get('to')!r}")
    return p


def valid_isin(s: str) -> bool:
    """Two letters, nine characters and a check digit (letters count as 10 to 35)."""
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", s):
        return False
    digits = [int(d) for c in s for d in str(int(c, 36))][::-1]
    return sum(d if i % 2 == 0 else sum(divmod(2 * d, 10)) for i, d in enumerate(digits)) % 10 == 0


def _check_evidence(e: dict, ids: set, evidence: dict) -> list[str]:
    p = _unknown(e, _EVIDENCE) + _check_url(e, "source_url")
    p += _one_of(e, "field", (*SPECS, CONTEXT_FIELD), required=True)
    p += _one_of(e, "assertion", store.ASSERTIONS)
    p += _one_of(e, "label", store.LABELS, required=True)
    p += _one_of(e, "evidence_level", store.EVIDENCE_LEVELS, required=True)
    p += _one_of(e, "translation_status", ("none", "machine", "human"))
    if e.get("entity") not in ids:
        p.append(f"unknown entity {e.get('entity')!r}")
    if e.get("counterparty") and e["counterparty"] not in ids:
        p.append(f"unknown counterparty {e['counterparty']!r}")
    if not e.get("statement"):
        p.append("statement is missing: one plain English sentence")
    if not e.get("source_url") or not e.get("accessed_date"):
        p.append("source_url and accessed_date are required")
    if e.get("evidence_level") == "search_summary" and e.get("label") != "unverified":
        p.append("a search summary can only be 'unverified'")
    if e.get("label") == "stated":
        if not e.get("quote_original"):
            p.append("a stated fact needs quote_original")
        elif e.get("value_text") and not phrase_in(str(e["value_text"]), e["quote_original"]):
            p.append("value_text is not in quote_original")
    if e.get("quote_original") and e.get("quote_lang", "en") != "en" and not e.get("quote_english"):
        p.append("a quote in another language needs quote_english")
    if e.get("label") == "inferred" and not e.get("basis"):
        p.append("an inference needs basis: the evidence ids it rests on")
    p += [f"basis names unknown evidence {b!r}" for b in e.get("basis") or [] if b not in evidence]
    return p


def _check_details(d) -> list[str]:
    if d is None:
        return []
    if not isinstance(d, dict):
        return ["details must be a list of keys and values"]
    p = _unknown(d, _DETAILS) + _check_url(d, "coordinates_source")
    for key in ("questions", "risks", "unknowns", "commodity"):
        v = d.get(key)
        if v is not None and not (isinstance(v, list) and all(isinstance(x, str) and x for x in v)):
            p.append(f"details.{key} must be a list of texts")
    lat, lon = d.get("lat"), d.get("lon")
    if (lat is None) != (lon is None):
        p.append("details needs both lat and lon, or neither")
    elif lat is not None:
        if not (isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and abs(lat) <= 90 and abs(lon) <= 180):
            p.append("details.lat and details.lon must be decimal degrees")
        if not d.get("coordinates_source"):
            p.append("coordinates need coordinates_source: a public page that gives them")
    return p


def _check_opportunity(o: dict, ids: set, evidence: dict) -> list[str]:
    p = _unknown(o, _OPPORTUNITY) + _one_of(o, "pipeline_status", store.PIPELINE_STATUSES)
    p += _check_details(o.get("details"))
    if o.get("entity") not in ids:
        p.append(f"unknown entity {o.get('entity')!r}")
    if not o.get("title"):
        p.append("title is missing")
    p += [f"unknown business {b!r}" for b in o.get("businesses") or [] if b not in store.BUSINESSES]
    p += [f"unknown evidence {r!r}" for r in o.get("evidence") or [] if r not in evidence]
    for name, v in (o.get("inputs") or {}).items():
        if not isinstance(v, dict) or "value" not in v or set(v) - {"value", "evidence", "note"}:
            p.append(f"input '{name}' must look like {{value: ..., evidence: [ids]}}; value null means unknown")
            continue
        p += [f"input '{name}' names unknown evidence {r!r}" for r in v.get("evidence") or [] if r not in evidence]
        if v["value"] is not None and not v.get("evidence"):
            p.append(f"input '{name}' has a value but no evidence; use null if it is not known")
    return p


# ---------------------------------------------------------------- loading into the database
def load_all(cfg: dict) -> dict[str, Curated]:
    """Every pack's curated data by pack name, checked."""
    from .leads import load_watchlist

    known = {l["id"] for l in load_watchlist(cfg)}
    return {p["slug"]: load_curated(p["dir"], known) for p in cfg["packs"].values()}


def sync_curated(con, cfg: dict, data: dict[str, Curated] | None = None) -> dict:
    """Load the files into the database. All files are checked before anything
    is written. Evidence removed from the files becomes 'superseded'; an
    opportunity removed from them is kept and reported, because it may hold notes.
    A company already stored under another id with the same KRS number is joined first."""
    from .extractor import sync_watchlist_entities
    from .leads import load_watchlist

    data = load_all(cfg) if data is None else data
    _one_record_per_krs(data)
    sync_watchlist_entities(con, load_watchlist(cfg))
    n = {"entities": 0, "evidence": 0, "opportunities": 0}
    packs = list(data.values())
    merged = _join_same_krs(con, [e for c in packs for e in c.entities])
    if merged:
        n["merged"] = merged
    for c in packs:
        for e in c.entities:
            fields = {k: v for k, v in e.items() if k not in ("names", "links", *_LISTING) and v is not None}
            store.upsert_entity(con, names=e.get("names") or [], origin="curated", **fields)
            _save_listing(con, e)
            n["entities"] += 1
    for c in packs:
        for e in c.entities:
            for l in e.get("links") or []:
                store.link_entities(con, e["id"], l["to"], l["relation"], share_pct=l.get("share_pct"),
                                    source_url=l.get("source_url") or "", as_of=l.get("as_of") or "")
    refs = set()
    for c in packs:
        for e in c.evidence:
            store.save_claim(con, _claim(e), commit=False)
            refs.add(e["id"])
            n["evidence"] += 1
    for r in con.execute("SELECT id, evidence_ref FROM claims WHERE origin='curated' AND status<>'superseded'").fetchall():
        if r["evidence_ref"] not in refs:
            con.execute("UPDATE claims SET status='superseded' WHERE id=?", (r["id"],))
    con.commit()
    kept = set()
    for c in packs:
        for o in c.opportunities:
            fields = {k: v for k, v in o.items() if k not in ("id", "entity", "title", "evidence", "details") and v is not None}
            store.upsert_opportunity(con, id=o["id"], entity_id=o["entity"], title=o["title"],
                                     evidence_refs=o.get("evidence") or [], origin="curated", **fields)
            con.execute("INSERT OR REPLACE INTO opportunity_details(opportunity_id, details) VALUES (?,?)",
                        (o["id"], json.dumps(o.get("details") or {}, ensure_ascii=False)))
            kept.add(o["id"])
            n["opportunities"] += 1
    gone = [o["id"] for o in store.list_opportunities(con) if o["origin"] == "curated" and o["id"] not in kept]
    if gone:
        n["no_longer_in_files"] = gone
    con.commit()
    return n


# ---------------------------------------------------------------- one register number, one company
# Every column that holds an entity id. Rows whose key is the entity are handled in _move_entity.
_ENTITY_COLUMNS = (("claims", "entity_id"), ("claims", "counterparty_entity_id"), ("match_queue", "decided_entity_id"),
                   ("tenders", "buyer_entity_id"), ("tenders", "winner_entity_id"), ("opportunities", "entity_id"),
                   ("krs_extracts", "entity_id"), ("vat_status", "entity_id"), ("concessions", "entity_id"))


def _one_record_per_krs(data: dict[str, Curated]) -> None:
    seen: dict[str, str] = {}
    for e in (e for c in data.values() for e in c.entities if e.get("krs")):
        if seen.setdefault(e["krs"], e["id"]) != e["id"]:
            raise CuratedError(f"entities.yaml: KRS {e['krs']} is used by {seen[e['krs']]} and {e['id']}")


def _join_same_krs(con, entities: list[dict]) -> list[str]:
    """A stored company with the register number of a curated one is the same
    company, whatever its id. Never decided by name. Returns what was joined."""
    curated, out = {e["id"] for e in entities}, []
    for e in entities:
        old = con.execute("SELECT id, legal_name FROM entities WHERE krs=? AND id<>?", (e["krs"], e["id"])).fetchone() if e.get("krs") else None
        if old is None:
            continue
        try:
            if old["id"] in curated:           # a record of its own in the files: the number was corrected there
                con.execute("UPDATE entities SET krs=NULL WHERE id=?", (old["id"],))
            else:
                _move_entity(con, old["id"], e["id"])
                con.execute("INSERT INTO entity_merges(at, old_id, new_id, krs, old_name) VALUES (?,?,?,?,?)",
                            (now(), old["id"], e["id"], e["krs"], old["legal_name"]))
                out.append(f"{old['id']} -> {e['id']} (KRS {e['krs']})")
            con.commit()
        except Exception:
            con.rollback()
            raise
    return out


def _move_entity(con, old: str, new: str) -> None:
    """Everything known about `old` now belongs to `new`. The caller commits."""
    con.execute("UPDATE entities SET krs=NULL WHERE id=?", (old,))
    if con.execute("SELECT 1 FROM entities WHERE id=?", (new,)).fetchone() is None:
        cols = [r[1] for r in con.execute("PRAGMA table_info(entities)") if r[1] != "id"]
        con.execute(f"INSERT INTO entities(id, {', '.join(cols)}) SELECT ?, {', '.join(cols)} FROM entities WHERE id=?", (new, old))
    # The curated file says what the legal name is, so the old one is kept only as another name.
    con.execute("UPDATE entity_names SET type='brand' WHERE entity_id=? AND type='legal'", (old,))
    con.execute("UPDATE OR IGNORE entity_names SET entity_id=? WHERE entity_id=?", (new, old))
    con.execute("DELETE FROM entity_names WHERE entity_id=?", (old,))
    for col in ("from_id", "to_id"):
        con.execute(f"UPDATE OR IGNORE entity_links SET {col}=? WHERE {col}=?", (new, old))
        con.execute(f"DELETE FROM entity_links WHERE {col}=?", (old,))
    con.execute("DELETE FROM entity_links WHERE from_id=to_id")
    con.execute("UPDATE claims SET event_key=? || substr(event_key, ?) WHERE substr(event_key, 1, ?)=?",
                (new, len(old) + 1, len(old) + 1, old + "|"))
    for table, col in _ENTITY_COLUMNS:
        con.execute(f"UPDATE {table} SET {col}=? WHERE {col}=?", (new, old))
    for r in con.execute("SELECT id, candidate_ids FROM match_queue").fetchall():
        ids = json.loads(r["candidate_ids"] or "[]")
        if old in ids:
            ids = list(dict.fromkeys(new if i == old else i for i in ids))
            con.execute("UPDATE match_queue SET candidate_ids=? WHERE id=?", (json.dumps(ids, ensure_ascii=False), r["id"]))
    con.execute("DELETE FROM entity_listings WHERE entity_id=?", (old,))
    con.execute("DELETE FROM entities WHERE id=?", (old,))


def _save_listing(con, e: dict) -> None:
    if any(e.get(k) for k in _LISTING):
        con.execute("INSERT OR REPLACE INTO entity_listings(entity_id, isin, exchange, ticker) VALUES (?,?,?,?)",
                    (e["id"], *(e.get(k) or "" for k in _LISTING)))
    else:
        con.execute("DELETE FROM entity_listings WHERE entity_id=?", (e["id"],))


def opportunity_details(con, opportunity_id: str) -> dict:
    """Type, commodity, region, coordinates, next step, questions, risks and unknowns. {} if none."""
    r = con.execute("SELECT details FROM opportunity_details WHERE opportunity_id=?", (opportunity_id,)).fetchone()
    return json.loads(r["details"]) if r else {}


def entity_listing(con, entity_id: str) -> dict:
    """{isin, exchange, ticker} of a listed company. {} if no listing is on file."""
    r = con.execute("SELECT isin, exchange, ticker FROM entity_listings WHERE entity_id=?", (entity_id,)).fetchone()
    return dict(r) if r else {}


def _claim(e: dict) -> dict:
    c = {k: v for k, v in e.items() if k not in ("id", "entity", "counterparty", "basis") and v is not None}
    c.setdefault("quote_lang", "en" if e.get("quote_original") else "")
    c.setdefault("event_key", f"{e['entity']}|{e['field']}|{e.get('date_start') or ''}")
    return {**c, "evidence_ref": e["id"], "entity_id": e["entity"], "counterparty_entity_id": e.get("counterparty") or "",
            "origin": "curated", "status": "accepted",
            "reasons": ["inferred from: " + ", ".join(e["basis"])] if e.get("basis") else []}
