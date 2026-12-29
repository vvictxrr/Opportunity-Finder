"""Typed read and write helpers for the shared tables (defined in cmm/db.py).

Conventions
* Every function takes the connection first. Writers commit before returning.
* Writers take keyword arguments or a dict of column names, and raise
  ValueError on an unknown column or a value outside the allowed list, so a
  typing mistake cannot be stored silently.
* Readers return plain dicts, with JSON columns already decoded.
* Dates are ISO text (YYYY-MM-DD, or shorter if only the month or year is known)."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any, Iterable

from .db import now

EVIDENCE_LEVELS = ("register_filing", "full_document", "news_article", "search_summary")
LABELS = ("stated", "inferred", "unverified")
CLAIM_STATUSES = ("accepted", "review", "rejected", "superseded")
ASSERTIONS = ("asserted", "negated", "planned", "conditional", "ended", "reported_by_others")
ORIGINS = ("ai", "rules", "curated", "register", "manual")
PIPELINE_STATUSES = ("New", "Researching", "Contacted", "Parked", "Rejected")
BUSINESSES = ("trading", "xcelsior", "finetech", "ast")
NAME_TYPES = ("legal", "former", "short", "inflected", "brand")

_JSON = {"claims": ("reasons", "sentence_ids"), "tenders": ("cpv_codes",),
         "opportunities": ("businesses", "inputs", "evidence_refs"), "match_queue": ("candidate_ids",)}

# How strong a stored document is, by the `source_type` its source module gives it.
# Anything unknown is treated as a news article, never as something stronger.
_LEVEL_BY_SOURCE_TYPE = {"filing": "register_filing", "register": "register_filing", "tender": "register_filing",
                         "company_news": "full_document", "funding": "full_document", "grant": "full_document",
                         "policy": "full_document", "filing_headline": "search_summary", "headline": "search_summary"}


def evidence_level_for(source_type: str) -> str:
    return _LEVEL_BY_SOURCE_TYPE.get((source_type or "").lower(), "news_article")


def _columns(con, table: str) -> set[str]:
    return {r[1] for r in con.execute(f"PRAGMA table_info({table})")}


def _encode(table: str, values: dict) -> dict:
    out = {}
    for k, v in values.items():
        if k in _JSON.get(table, ()) and not isinstance(v, str):
            v = json.dumps(v, ensure_ascii=False)
        elif isinstance(v, bool):
            v = int(v)
        out[k] = v
    return out


def _decode(table: str, row) -> dict:
    d = dict(row)
    for k in _JSON.get(table, ()):
        if k in d:
            d[k] = json.loads(d[k] or "null")
    return d


def _upsert(con, table: str, key: tuple[str, ...], values: dict, *, keep: tuple[str, ...] = ()) -> None:
    """Insert or update by `key`. Columns in `keep` are set on insert only."""
    unknown = set(values) - _columns(con, table)
    if unknown:
        raise ValueError(f"{table}: unknown column(s) {', '.join(sorted(unknown))}")
    v = _encode(table, values)
    cols = list(v)
    updates = [c for c in cols if c not in key and c not in keep]
    action = "UPDATE SET " + ", ".join(f"{c}=excluded.{c}" for c in updates) if updates else "NOTHING"
    try:
        con.execute(f"INSERT INTO {table}({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
                    f" ON CONFLICT({', '.join(key)}) DO {action}", [v[c] for c in cols])
    except sqlite3.IntegrityError as e:
        raise ValueError(f"{table}: {e}") from e


def _rows(con, table: str, where: dict, order: str = "rowid") -> list[dict]:
    clauses, args = [], []
    for k, v in where.items():
        if v is None:
            continue
        clauses.append(f"{k}=?")
        args.append(v)
    sql = f"SELECT * FROM {table}" + (" WHERE " + " AND ".join(clauses) if clauses else "") + f" ORDER BY {order}"
    return [_decode(table, r) for r in con.execute(sql, args)]


# ---------------------------------------------------------------- snapshots
def list_snapshots(con, document_id: int) -> list[dict]:
    """Every captured version of a document, oldest first."""
    return _rows(con, "document_snapshots", {"document_id": document_id}, "id")


def snapshot_id(con, document_id: int, sha256: str) -> int | None:
    r = con.execute("SELECT id FROM document_snapshots WHERE document_id=? AND sha256=?", (document_id, sha256)).fetchone()
    return r["id"] if r else None


# ---------------------------------------------------------------- entities
def upsert_entity(con, *, id: str, legal_name: str, names: Iterable[dict] = (), **fields: Any) -> None:
    """Create or update an entity and add its names.

    fields: kind, legal_form, country, krs, nip, regon (9 or 14 digits), lei,
    identity_status, source_url, checked_at, notes, origin.
    names: {name, type, auto_match, source_url, valid_from, valid_to}. The legal
    name is always added. `auto_match` defaults to entities.auto_matchable(name).
    An 'unverified' write never overwrites a 'confirmed' identity."""
    from .entities import auto_matchable, name_key, regon9, split_legal_form, valid_krs, valid_nip

    if fields.get("krs") and not (isinstance(fields["krs"], str) and valid_krs(fields["krs"])):
        raise ValueError(f"{id}: KRS must be 10 digits, as text: {fields['krs']!r}")
    if fields.get("nip") and not valid_nip(fields["nip"]):
        raise ValueError(f"{id}: NIP fails its check digit: {fields['nip']!r}")
    if "regon" in fields:
        regon = fields.pop("regon")
        if regon and not regon9(regon):
            raise ValueError(f"{id}: REGON fails its check digit: {regon!r}")
        fields["regon9"] = regon9(regon)
    if "krs" in fields:
        fields["krs"] = fields["krs"] or None
    if fields.get("nip"):
        fields["nip"] = "".join(c for c in fields["nip"] if c.isdigit())
    status = fields.get("identity_status", "unverified")
    old = con.execute("SELECT identity_status FROM entities WHERE id=?", (id,)).fetchone()
    at = now()
    if not (old and old["identity_status"] in ("confirmed", "rejected") and status == "unverified"):
        fields.setdefault("legal_form", split_legal_form(legal_name)[1])
        _upsert(con, "entities", ("id",), {"id": id, "legal_name": legal_name, **fields, "created_at": at, "updated_at": at},
                keep=("created_at",))
    listed = [dict(n) for n in names]
    if not any(n["name"] == legal_name for n in listed):
        listed.insert(0, {"name": legal_name, "type": "legal"})
    for n in listed:
        if n.get("auto_match") is None:
            n["auto_match"] = auto_matchable(n["name"])
        n.setdefault("type", "brand")
        _upsert(con, "entity_names", ("entity_id", "name"),
                {"entity_id": id, "name_key": name_key(n["name"]), **n, "auto_match": int(bool(n["auto_match"]))})
    con.commit()


def get_entity(con, id: str) -> dict | None:
    """The entity with its `names` list, or None."""
    r = con.execute("SELECT * FROM entities WHERE id=?", (id,)).fetchone()
    return {**dict(r), "names": _rows(con, "entity_names", {"entity_id": id})} if r else None


def list_entities(con, *, country: str | None = None, identity_status: str | None = None) -> list[dict]:
    rows = _rows(con, "entities", {"country": country, "identity_status": identity_status}, "id")
    names: dict[str, list[dict]] = {}
    for n in _rows(con, "entity_names", {}):
        names.setdefault(n["entity_id"], []).append(n)
    return [{**e, "names": names.get(e["id"], [])} for e in rows]


def link_entities(con, from_id: str, to_id: str, relation: str, *, share_pct: float | None = None,
                  source_url: str = "", as_of: str = "") -> None:
    """relation: parent_of | operates | owns_share | formerly | partner_of (from -> to)."""
    _upsert(con, "entity_links", ("from_id", "to_id", "relation"),
            {"from_id": from_id, "to_id": to_id, "relation": relation, "share_pct": share_pct,
             "source_url": source_url, "as_of": as_of})
    con.commit()


def list_links(con, entity_id: str) -> list[dict]:
    """Links in either direction."""
    return [dict(r) for r in con.execute("SELECT * FROM entity_links WHERE from_id=? OR to_id=? ORDER BY relation, to_id",
                                         (entity_id, entity_id))]


# ---------------------------------------------------------------- match queue
def queue_match(con, *, name_as_written: str, candidate_ids: list[str], reason: str, document_id: int = 0) -> None:
    """Ask a person. A name already queued for this document keeps its decision."""
    _upsert(con, "match_queue", ("document_id", "name_as_written"),
            {"document_id": document_id or 0, "name_as_written": name_as_written, "candidate_ids": candidate_ids,
             "reason": reason, "created_at": now()}, keep=("created_at",))
    con.commit()


def pending_matches(con) -> list[dict]:
    return _rows(con, "match_queue", {"decision": ""}, "id")


def decide_match(con, queue_id: int, decision: str, *, entity_id: str = "", decided_by: str) -> None:
    """decision 'same' (with entity_id) or 'different'. Moves the document's waiting claims."""
    if decision not in ("same", "different") or (decision == "same" and not entity_id):
        raise ValueError("decision must be 'same' with an entity_id, or 'different'")
    row = con.execute("SELECT * FROM match_queue WHERE id=?", (queue_id,)).fetchone()
    if row is None:
        raise ValueError(f"no match_queue row {queue_id}")
    if decision == "different":
        from .entities import new_entity_id

        entity_id = new_entity_id(row["name_as_written"])
        if con.execute("SELECT 1 FROM entities WHERE id=?", (entity_id,)).fetchone() is None:
            upsert_entity(con, id=entity_id, legal_name=row["name_as_written"], origin="scan")
    con.execute("UPDATE match_queue SET decision=?, decided_entity_id=?, decided_by=?, decided_at=? WHERE id=?",
                (decision, entity_id if decision == "same" else "", decided_by, now(), queue_id))
    con.execute("UPDATE claims SET entity_id=? WHERE document_id=? AND name_as_written=? AND entity_id=''",
                (entity_id, row["document_id"], row["name_as_written"]))
    con.commit()


def match_decision(con, document_id: int, name: str) -> dict | None:
    r = con.execute("SELECT decision, decided_entity_id FROM match_queue WHERE document_id=? AND name_as_written=?"
                    " AND decision<>''", (document_id or 0, name)).fetchone()
    return dict(r) if r else None


# ---------------------------------------------------------------- claims
def claim_uid(claim: dict) -> str:
    """Same source, company, field, words and method give the same id on every run."""
    if claim.get("evidence_ref"):
        return f"curated:{claim['evidence_ref']}"
    parts = [claim.get(k) for k in ("origin", "source_url", "document_id", "name_as_written", "field", "assertion",
                                    "value_text", "commodity", "counterparty_name", "quote_original")]
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()[:32]


def save_claim(con, claim: dict, *, commit: bool = True) -> int:
    """Insert or refresh a claim; returns its id. Required: origin, field,
    evidence_level, label, status. A status set by a person is never overwritten."""
    if claim.get("evidence_level") == "search_summary" and claim.get("label") != "unverified":
        raise ValueError("a search summary can only support an 'unverified' claim")
    c = {**claim, "claim_uid": claim.get("claim_uid") or claim_uid(claim), "created_at": now()}
    keep: tuple[str, ...] = ("created_at",)
    old = con.execute("SELECT reviewed_by FROM claims WHERE claim_uid=?", (c["claim_uid"],)).fetchone()
    if old and old["reviewed_by"]:
        keep += ("status", "label", "reasons", "reviewed_by", "reviewed_at", "entity_id")
    _upsert(con, "claims", ("claim_uid",), c, keep=keep)
    if commit:
        con.commit()
    return con.execute("SELECT id FROM claims WHERE claim_uid=?", (c["claim_uid"],)).fetchone()["id"]


def replace_document_claims(con, document_id: int, origin: str, claims: list[dict]) -> list[int]:
    """Store a document's new claims; older unreviewed ones from the same
    method become 'superseded'. All or nothing."""
    try:
        ids = [save_claim(con, c, commit=False) for c in claims]
        marks = ",".join("?" * len(ids)) or "0"
        con.execute(f"UPDATE claims SET status='superseded' WHERE document_id=? AND origin=? AND reviewed_by=''"
                    f" AND id NOT IN ({marks})", [document_id, origin, *ids])
        con.commit()
        return ids
    except Exception:
        con.rollback()
        raise


def list_claims(con, *, entity_id: str | None = None, document_id: int | None = None, field: str | None = None,
                status: str | None = "accepted", origin: str | None = None) -> list[dict]:
    """Accepted claims by default. status=None returns every status."""
    return _rows(con, "claims", {"entity_id": entity_id, "document_id": document_id, "field": field,
                                 "status": status, "origin": origin}, "id")


def review_claim(con, claim_id: int, status: str, *, reviewed_by: str, label: str | None = None) -> None:
    """Record a person's decision (accepted or rejected)."""
    if status not in ("accepted", "rejected"):
        raise ValueError("status must be 'accepted' or 'rejected'")
    if label is not None and label not in LABELS:
        raise ValueError(f"label must be one of {LABELS}")
    con.execute("UPDATE claims SET status=?, label=COALESCE(?, label), reviewed_by=?, reviewed_at=? WHERE id=?",
                (status, label, reviewed_by, now(), claim_id))
    con.commit()


# ---------------------------------------------------------------- AI calls
def record_ai_call(con, **call: Any) -> int:
    """Save one call and its cost at once, and add the cost to the run."""
    unknown = set(call) - _columns(con, "ai_calls")
    if unknown:
        raise ValueError(f"ai_calls: unknown column(s) {', '.join(sorted(unknown))}")
    call.setdefault("created_at", now())
    cols = list(call)
    rid = con.execute(f"INSERT INTO ai_calls({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                      [call[c] for c in cols]).lastrowid
    con.execute("UPDATE runs SET ai_calls=COALESCE(ai_calls,0)+1, cost_usd=COALESCE(cost_usd,0)+?,"
                " input_tokens=COALESCE(input_tokens,0)+?, output_tokens=COALESCE(output_tokens,0)+? WHERE id=?",
                (call.get("cost_usd", 0), call.get("input_tokens", 0) + call.get("cache_write_tokens", 0)
                 + call.get("cache_read_tokens", 0), call.get("output_tokens", 0), call.get("run_id")))
    con.commit()
    return rid


def ai_call_history(con, *, part_sha: str, tier: str, model: str, prompt_version: str, schema_version: str,
                    effort: str) -> list[dict]:
    """Every attempt at this exact request, oldest first."""
    return _rows(con, "ai_calls", {"part_sha": part_sha, "tier": tier, "model": model, "prompt_version": prompt_version,
                                   "schema_version": schema_version, "effort": effort}, "attempt")


def ai_spend(con, *, run_id: int | None = None, tier: str | None = None) -> float:
    return sum(r["cost_usd"] or 0 for r in _rows(con, "ai_calls", {"run_id": run_id, "tier": tier}))


# ---------------------------------------------------------------- trade and tenders
def save_trade_flows(con, rows: Iterable[dict]) -> int:
    """Upsert trade rows. Required: source, partner_basis, reporter, partner,
    flow, hs_code, period, accessed_date. comext is always 'dispatch' here,
    because Eurostat's EU partner is where the goods were sent from."""
    n = 0
    for r in rows:
        if r.get("source") == "comext" and r.get("partner_basis") != "dispatch":
            raise ValueError("comext rows must have partner_basis 'dispatch'")
        _upsert(con, "trade_flows", ("source", "partner_basis", "reporter", "partner", "flow", "hs_code", "period"), r)
        n += 1
    con.commit()
    return n


def list_trade_flows(con, *, hs_code: str | None = None, reporter: str | None = None, flow: str | None = None,
                     source: str | None = None, partner_basis: str | None = None, period: str | None = None) -> list[dict]:
    return _rows(con, "trade_flows", {"hs_code": hs_code, "reporter": reporter, "flow": flow, "source": source,
                                      "partner_basis": partner_basis, "period": period},
                 "hs_code, period, source, value_eur DESC")


def save_tender(con, **tender: Any) -> int:
    """Upsert by (source, notice_id). accessed_date is required."""
    _upsert(con, "tenders", ("source", "notice_id"), tender)
    con.commit()
    return con.execute("SELECT id FROM tenders WHERE source=? AND notice_id=?",
                       (tender["source"], tender["notice_id"])).fetchone()["id"]


def list_tenders(con, *, source: str | None = None, buyer_entity_id: str | None = None,
                 commodity: str | None = None) -> list[dict]:
    return _rows(con, "tenders", {"source": source, "buyer_entity_id": buyer_entity_id, "commodity": commodity},
                 "published_date DESC, id")


# ---------------------------------------------------------------- opportunities
def upsert_opportunity(con, *, id: str, entity_id: str, title: str, **fields: Any) -> None:
    """fields: country, businesses, summary, first_question, inputs,
    evidence_refs, not_recommended, pipeline_status, origin.
    pipeline_status is used only when the row is new; change it afterwards with
    set_pipeline_status, so that a reload never undoes the user's work."""
    bad = set(fields.get("businesses") or []) - set(BUSINESSES)
    if bad:
        raise ValueError(f"{id}: unknown business {', '.join(sorted(bad))}")
    at = now()
    is_new = con.execute("SELECT 1 FROM opportunities WHERE id=?", (id,)).fetchone() is None
    _upsert(con, "opportunities", ("id",), {"id": id, "entity_id": entity_id, "title": title, **fields,
                                            "created_at": at, "updated_at": at}, keep=("created_at", "pipeline_status"))
    if is_new:
        con.execute("INSERT INTO opportunity_status_history(opportunity_id, at, old_status, new_status, changed_by, reason)"
                    " VALUES (?,?,'',?,?,'created')",
                    (id, at, fields.get("pipeline_status", "New"), fields.get("origin", "manual")))
    con.commit()


def get_opportunity(con, id: str) -> dict | None:
    rows = _rows(con, "opportunities", {"id": id})
    return rows[0] if rows else None


def list_opportunities(con, *, pipeline_status: str | None = None, country: str | None = None) -> list[dict]:
    return _rows(con, "opportunities", {"pipeline_status": pipeline_status, "country": country}, "id")


def set_pipeline_status(con, id: str, new_status: str, *, changed_by: str = "", reason: str = "") -> None:
    if new_status not in PIPELINE_STATUSES:
        raise ValueError(f"status must be one of {PIPELINE_STATUSES}")
    row = get_opportunity(con, id)
    if row is None:
        raise ValueError(f"no opportunity {id!r}")
    if row["pipeline_status"] == new_status:
        return
    at = now()
    con.execute("UPDATE opportunities SET pipeline_status=?, updated_at=? WHERE id=?", (new_status, at, id))
    con.execute("INSERT INTO opportunity_status_history(opportunity_id, at, old_status, new_status, changed_by, reason)"
                " VALUES (?,?,?,?,?,?)", (id, at, row["pipeline_status"], new_status, changed_by, reason))
    con.commit()


def status_history(con, id: str) -> list[dict]:
    return _rows(con, "opportunity_status_history", {"opportunity_id": id}, "id")


def add_note(con, id: str, text: str, *, author: str = "") -> int:
    if not text.strip():
        raise ValueError("empty note")
    if get_opportunity(con, id) is None:
        raise ValueError(f"no opportunity {id!r}")
    rid = con.execute("INSERT INTO opportunity_notes(opportunity_id, at, author, text) VALUES (?,?,?,?)",
                      (id, now(), author, text.strip())).lastrowid
    con.commit()
    return rid


def list_notes(con, id: str) -> list[dict]:
    return _rows(con, "opportunity_notes", {"opportunity_id": id}, "id")


# ---------------------------------------------------------------- source health
_GOOD = {"ok", "cached"}


def record_source_health(con, source_id: str, *, run_id: int, label: str = "", new_documents: int = 0,
                         enabled: bool = True) -> str:
    """Summarise this run's source_log lines for one source. Returns the status:
    working | partly | empty | failing | off."""
    log = con.execute("SELECT status, detail FROM source_log WHERE run_id=? AND source_id=? ORDER BY id",
                      (run_id, source_id)).fetchall()
    good = [r for r in log if r["status"] in _GOOD]
    bad = [r for r in log if r["status"] not in _GOOD and r["status"] != "no_items"]
    nothing = sum(r["status"] == "no_items" for r in log)       # a page that opened but held nothing logs a good line too
    status = ("off" if not enabled else "failing" if bad and not good else "partly" if bad
              else "empty" if not new_documents and nothing >= len(good) else "working")
    old = con.execute("SELECT * FROM source_health WHERE source_id=?", (source_id,)).fetchone()
    at = now()
    ok = status in ("working", "partly")
    fails = (old["consecutive_failures"] if old else 0) + 1 if status == "failing" else 0
    _upsert(con, "source_health", ("source_id",), {
        "source_id": source_id, "label": label, "last_run_id": run_id, "last_attempt_at": at,
        "last_success_at": at if ok else (old["last_success_at"] if old else ""), "last_status": status,
        "last_detail": (f"{bad[-1]['status']}: {bad[-1]['detail']}" if bad else "")[:500],
        "last_new_documents": new_documents, "consecutive_failures": fails})
    con.commit()
    return status


def list_source_health(con) -> list[dict]:
    return _rows(con, "source_health", {}, "source_id")
