"""SQLite storage for documents, extractions, leads, scores and run logs."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from .config import load_config, resolve

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY,
    url TEXT UNIQUE,
    source TEXT,
    source_type TEXT,
    title TEXT,
    published TEXT,
    lang TEXT,
    fetched_at TEXT,
    text TEXT,
    sha256 TEXT,
    prefilter_hits TEXT,
    prefilter_pass INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS extractions (
    id INTEGER PRIMARY KEY,
    document_id INTEGER REFERENCES documents(id),
    method TEXT,              -- ai | rules
    model TEXT,
    doc_sha TEXT,
    created_at TEXT,
    payload TEXT,             -- validated JSON
    rejected TEXT,            -- signals rejected by the validator, with reasons
    input_tokens INTEGER DEFAULT 0,
    output_tokens INTEGER DEFAULT 0,
    cost_usd REAL DEFAULT 0,
    UNIQUE(document_id, method, model)
);
CREATE TABLE IF NOT EXISTS source_log (
    id INTEGER PRIMARY KEY,
    run_id INTEGER,
    at TEXT,
    source TEXT,
    url TEXT,
    status TEXT,              -- ok | cached | robots_disallowed | blocked | network_refused | http_error | parse_error
    detail TEXT
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY,
    started_at TEXT,
    finished_at TEXT,
    dry_run INTEGER,
    documents_new INTEGER DEFAULT 0,
    documents_prefiltered INTEGER DEFAULT 0,
    ai_calls INTEGER DEFAULT 0,
    ai_cache_hits INTEGER DEFAULT 0,
    input_tokens INTEGER DEFAULT 0,
    output_tokens INTEGER DEFAULT 0,
    cost_usd REAL DEFAULT 0,
    notes TEXT
);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: str | None = None) -> sqlite3.Connection:
    cfg = load_config()
    db_path = resolve(path or cfg["paths"]["db"])
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def log_source(con, run_id, source, url, status, detail=""):
    con.execute(
        "INSERT INTO source_log(run_id, at, source, url, status, detail) VALUES (?,?,?,?,?,?)",
        (run_id, now(), source, url, status, str(detail)[:500]),
    )
    con.commit()


def upsert_document(con, *, url, source, source_type, title, published, lang, text, sha256) -> tuple[int, bool]:
    row = con.execute("SELECT id, sha256 FROM documents WHERE url=?", (url,)).fetchone()
    if row:
        if row["sha256"] != sha256:
            con.execute(
                "UPDATE documents SET text=?, sha256=?, title=?, fetched_at=? WHERE id=?",
                (text, sha256, title, now(), row["id"]),
            )
            con.commit()
            return row["id"], True
        return row["id"], False
    cur = con.execute(
        "INSERT INTO documents(url, source, source_type, title, published, lang, fetched_at, text, sha256)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (url, source, source_type, title, published, lang, now(), text, sha256),
    )
    con.commit()
    return cur.lastrowid, True


def as_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)
