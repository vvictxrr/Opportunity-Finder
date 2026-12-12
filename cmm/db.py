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
    status TEXT,              -- ok | cached | robots_disallowed | robots_disallowed_ai | blocked | network_refused
                              -- | http_error | parse_error | skipped_terms | skipped_disabled | no_items | error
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


# Columns added after the first release. Added in place to existing databases,
# so cached documents and extractions are kept.
MIGRATIONS = [
    ("documents", "country", "TEXT DEFAULT ''"),
    ("documents", "exchange", "TEXT DEFAULT ''"),
    ("documents", "ticker", "TEXT DEFAULT ''"),
    ("source_log", "source_id", "TEXT DEFAULT ''"),
    ("runs", "mode", "TEXT DEFAULT ''"),
    ("runs", "scope", "TEXT DEFAULT ''"),
    ("runs", "extraction_method", "TEXT DEFAULT ''"),
    ("runs", "documents_extracted", "INTEGER DEFAULT 0"),
    ("runs", "stopped_reason", "TEXT DEFAULT ''"),
]


def _migrate(con) -> None:
    for table, col, decl in MIGRATIONS:
        cols = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        if col not in cols:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
    con.commit()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: str | None = None) -> sqlite3.Connection:
    cfg = load_config()
    db_path = resolve(path or cfg["paths"]["db"])
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    _migrate(con)
    return con


def log_source(con, run_id, source, url, status, detail="", source_id=""):
    con.execute(
        "INSERT INTO source_log(run_id, at, source, url, status, detail, source_id) VALUES (?,?,?,?,?,?,?)",
        (run_id, now(), source, url, status, str(detail)[:500], source_id or CURRENT_SOURCE.get("id", "")),
    )
    con.commit()


# The source instance being collected (set by the pipeline) so every log line
# and document can be traced to its configured source.
CURRENT_SOURCE: dict = {}


def upsert_document(con, *, url, source, source_type, title, published, lang, text, sha256,
                    country="", exchange="", ticker="") -> tuple[int, bool]:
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
    country = country or CURRENT_SOURCE.get("country", "")
    cur = con.execute(
        "INSERT INTO documents(url, source, source_type, title, published, lang, fetched_at, text, sha256,"
        " country, exchange, ticker) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (url, source, source_type, title, published, lang, now(), text, sha256, country, exchange, ticker),
    )
    con.commit()
    return cur.lastrowid, True


def as_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)
