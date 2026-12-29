"""Save the user's own work to a file, and load it into another copy of the tool.

The database is not in git. If it is lost, everything else can be built again,
but not this: status, notes, and the decisions from the Review page.

Loading adds and never deletes. If both sides changed a status, the newer change wins."""
from __future__ import annotations

import json
from datetime import datetime

from .. import store
from ..db import now

FORMAT = "opportunity-finder-user-data"
VERSION = 1
MAX_BYTES = 20_000_000


def export(con) -> str:
    docs = {r["id"]: r["url"] for r in con.execute("SELECT id, url FROM documents")}
    data = {"format": FORMAT, "version": VERSION, "exported_at": now(), "opportunities": [], "claims": [], "names": []}
    for o in store.list_opportunities(con):
        data["opportunities"].append({
            "id": o["id"], "title": o["title"], "status": o["pipeline_status"],
            "history": [{k: h[k] for k in ("at", "old_status", "new_status", "changed_by", "reason")} for h in store.status_history(con, o["id"])],
            "notes": [{k: n[k] for k in ("at", "author", "text")} for n in store.list_notes(con, o["id"])]})
    for c in store.list_claims(con, status=None):
        if c["reviewed_by"]:
            data["claims"].append({k: c[k] for k in ("claim_uid", "statement", "status", "label", "reviewed_by", "reviewed_at")})
    for m in con.execute("SELECT * FROM match_queue WHERE decision<>'' ORDER BY id"):
        data["names"].append({"document_url": docs.get(m["document_id"], ""), "name": m["name_as_written"], "decision": m["decision"],
                              "entity_id": m["decided_entity_id"], "decided_by": m["decided_by"], "decided_at": m["decided_at"]})
    return json.dumps(data, ensure_ascii=False, indent=1)


def _time(v) -> str:
    try:
        parsed = datetime.fromisoformat(v)
    except (TypeError, ValueError):
        raise ValueError(f"{v!r} is not a date and time") from None
    if parsed.tzinfo is None:
        raise ValueError(f"{v!r} has no time zone")
    return v


def _text(row: dict, key: str, most: int = 20_000) -> str:
    v = row.get(key, "")
    if not isinstance(v, str) or len(v) > most:
        raise ValueError(f"'{key}' must be a text of at most {most:,} characters")
    return v


def read(raw: bytes) -> dict:
    """The file's contents, checked in full before anything is written. ValueError says what is wrong."""
    if len(raw) > MAX_BYTES:
        raise ValueError("The file is too large to be a saved copy from this tool.")
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        raise ValueError("This is not a file saved by this tool (it is not readable JSON).") from None
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError("This is not a file saved by this tool.")
    if data.get("version") != VERSION:
        raise ValueError(f"The file has version {data.get('version')!r}. This tool reads version {VERSION}.")
    try:
        for o in data["opportunities"]:
            if o["status"] not in store.PIPELINE_STATUSES:
                raise ValueError(f"unknown status {o['status']!r}")
            _text(o, "id", 200)
            for h in o["history"]:
                _time(h["at"])
                if h["new_status"] not in store.PIPELINE_STATUSES or h["old_status"] not in ("", *store.PIPELINE_STATUSES):
                    raise ValueError(f"unknown status in the history of {o['id']}")
                _text(h, "changed_by", 200), _text(h, "reason")
            for n in o["notes"]:
                _time(n["at"]), _text(n, "author", 200), _text(n, "text")
        for c in data["claims"]:
            if c["status"] not in ("accepted", "rejected") or c["label"] not in store.LABELS:
                raise ValueError("a review decision has an unknown value")
            if not _text(c, "reviewed_by", 200):
                raise ValueError("a review decision does not say who took it")
            _text(c, "claim_uid", 300), _time(c["reviewed_at"])
        for m in data["names"]:
            if m["decision"] not in ("same", "different"):
                raise ValueError("a name decision has an unknown value")
            for k in ("document_url", "name", "entity_id", "decided_by"):
                _text(m, k, 2000)
    except (KeyError, TypeError, AttributeError) as e:
        raise ValueError(f"The file is damaged: a part is missing or has the wrong form ({e}).") from None
    except ValueError as e:
        raise ValueError(f"The file is damaged: {e}.") from None
    return data


def load(con, data: dict) -> dict:
    """Merge the checked data in one step: all of it, or nothing. Returns counts."""
    n = {"statuses": 0, "notes": 0, "claims": 0, "names": 0, "not_found": []}
    known = {o["id"]: o for o in store.list_opportunities(con)}
    try:
        for o in data["opportunities"]:
            if o["id"] not in known:
                n["not_found"].append(o["id"])
                continue
            _load_opportunity(con, o, known[o["id"]], n)
        for c in data["claims"]:
            row = con.execute("SELECT id, reviewed_at, evidence_level FROM claims WHERE claim_uid=?", (c["claim_uid"],)).fetchone()
            if row and (row["reviewed_at"] or "") < c["reviewed_at"] and (row["evidence_level"] != "search_summary" or c["label"] == "unverified"):
                con.execute("UPDATE claims SET status=?, label=?, reviewed_by=?, reviewed_at=? WHERE id=?",
                            (c["status"], c["label"], c["reviewed_by"], c["reviewed_at"], row["id"]))
                n["claims"] += 1
        con.commit()
    except Exception:
        con.rollback()
        raise
    for m in data["names"]:                  # each decision also moves the waiting facts, so it goes through the normal door
        row = con.execute("SELECT q.id FROM match_queue q LEFT JOIN documents d ON d.id=q.document_id WHERE q.decision='' AND"
                          " q.name_as_written=? AND COALESCE(d.url,'')=?", (m["name"], m["document_url"])).fetchone()
        if row and (m["decision"] == "different" or store.get_entity(con, m["entity_id"])):
            store.decide_match(con, row["id"], m["decision"], entity_id=m["entity_id"], decided_by=m["decided_by"] or "loaded from a file")
            n["names"] += 1
    return n


def _load_opportunity(con, o: dict, here: dict, n: dict) -> None:
    old = store.status_history(con, o["id"])
    changed = [h["at"] for h in old if h["old_status"]]
    have = {(h["at"], h["old_status"], h["new_status"]) for h in old}
    real = [h for h in o["history"] if h["old_status"]]          # the first line only says when the lead was made
    for h in real:
        if (h["at"], h["old_status"], h["new_status"]) not in have:
            con.execute("INSERT INTO opportunity_status_history(opportunity_id, at, old_status, new_status, changed_by, reason)"
                        " VALUES (?,?,?,?,?,?)", (o["id"], h["at"], h["old_status"], h["new_status"], h["changed_by"], h["reason"]))
    if real and o["status"] != here["pipeline_status"] and max(h["at"] for h in real) > max(changed, default=""):
        con.execute("UPDATE opportunities SET pipeline_status=?, updated_at=? WHERE id=?", (o["status"], now(), o["id"]))
        n["statuses"] += 1
    notes = {(x["at"], x["author"], x["text"]) for x in store.list_notes(con, o["id"])}
    for x in o["notes"]:
        if x["text"].strip() and (x["at"], x["author"], x["text"]) not in notes:
            con.execute("INSERT INTO opportunity_notes(opportunity_id, at, author, text) VALUES (?,?,?,?)",
                        (o["id"], x["at"], x["author"], x["text"]))
            n["notes"] += 1
