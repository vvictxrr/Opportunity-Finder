"""SQLite storage: the tables, migrations and the connection.

Typed read/write helpers for the shared v2 tables are in cmm/store.py. The full
table reference is docs/ARCHITECTURE.md.

A module that needs its own table adds cmm/schema/<module>.sql containing
CREATE TABLE IF NOT EXISTS statements; connect() runs every file there, so
nobody has to edit this file."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

from .config import load_config, resolve
from .textextract import clean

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

-- Every version of a document's text ever captured. Never updated or deleted.
CREATE TABLE IF NOT EXISTS document_snapshots (
    id INTEGER PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id),
    sha256 TEXT NOT NULL,
    title TEXT DEFAULT '',
    text TEXT NOT NULL,
    fetched_at TEXT NOT NULL,         -- first time this version was seen
    last_seen_at TEXT NOT NULL,
    UNIQUE(document_id, sha256)
);

-- One row per AI call, committed straight after the reply (it is paid for).
CREATE TABLE IF NOT EXISTS ai_calls (
    id INTEGER PRIMARY KEY,
    run_id INTEGER,
    document_id INTEGER,
    doc_sha TEXT DEFAULT '',
    tier TEXT NOT NULL,               -- triage | extract | support | final
    part_no INTEGER DEFAULT 1,
    part_sha TEXT NOT NULL,           -- hash of exactly what was sent as data
    model TEXT NOT NULL,              -- model asked for
    model_served TEXT DEFAULT '',     -- model that answered
    prompt_version TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    effort TEXT DEFAULT '',
    attempt INTEGER NOT NULL DEFAULT 1,
    max_tokens INTEGER,
    status TEXT NOT NULL CHECK (status IN
        ('ok','truncated','refused','invalid','api_error','bad_request','auth_error')),
    stop_reason TEXT DEFAULT '',
    request_id TEXT DEFAULT '',
    batch_id TEXT DEFAULT '',
    raw_json TEXT DEFAULT '',
    error TEXT DEFAULT '',
    input_tokens INTEGER DEFAULT 0,
    cache_write_tokens INTEGER DEFAULT 0,
    cache_read_tokens INTEGER DEFAULT 0,
    output_tokens INTEGER DEFAULT 0,
    cost_usd REAL DEFAULT 0,
    created_at TEXT NOT NULL,
    UNIQUE(part_sha, tier, model, prompt_version, schema_version, effort, attempt)
);

CREATE TABLE IF NOT EXISTS entities (
    id TEXT PRIMARY KEY,              -- the lead id where there is one
    kind TEXT NOT NULL DEFAULT 'company' CHECK (kind IN ('company','project','site','public_body','other')),
    legal_name TEXT NOT NULL,
    legal_form TEXT DEFAULT '',
    country TEXT DEFAULT '',
    krs TEXT UNIQUE,                  -- text: leading zeros matter. NULL when unknown
    nip TEXT DEFAULT '',
    regon9 TEXT DEFAULT '',
    lei TEXT DEFAULT '',
    identity_status TEXT NOT NULL DEFAULT 'unverified' CHECK (identity_status IN ('confirmed','unverified','rejected')),
    source_url TEXT DEFAULT '',
    checked_at TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    origin TEXT DEFAULT 'manual',     -- curated | watchlist | scan | register | manual
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS entity_names (
    entity_id TEXT NOT NULL REFERENCES entities(id),
    name TEXT NOT NULL,
    name_key TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('legal','former','short','inflected','brand')),
    auto_match INTEGER NOT NULL DEFAULT 0,
    source_url TEXT DEFAULT '',
    valid_from TEXT DEFAULT '',
    valid_to TEXT DEFAULT '',
    PRIMARY KEY (entity_id, name)
);
CREATE INDEX IF NOT EXISTS ix_entity_names_key ON entity_names(name_key);
CREATE TABLE IF NOT EXISTS entity_links (
    from_id TEXT NOT NULL REFERENCES entities(id),
    to_id TEXT NOT NULL REFERENCES entities(id),
    relation TEXT NOT NULL CHECK (relation IN ('parent_of','operates','owns_share','formerly','partner_of')),
    share_pct REAL,
    source_url TEXT DEFAULT '',
    as_of TEXT DEFAULT '',
    PRIMARY KEY (from_id, to_id, relation)
);
CREATE TABLE IF NOT EXISTS match_queue (
    id INTEGER PRIMARY KEY,
    document_id INTEGER NOT NULL DEFAULT 0,      -- 0: not from a stored document
    name_as_written TEXT NOT NULL,
    candidate_ids TEXT NOT NULL DEFAULT '[]',    -- JSON list of entity ids
    reason TEXT DEFAULT '',
    decision TEXT NOT NULL DEFAULT '' CHECK (decision IN ('','same','different')),
    decided_entity_id TEXT DEFAULT '',
    decided_by TEXT DEFAULT '',
    decided_at TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE(document_id, name_as_written)
);

-- One checked statement about one entity, with its evidence.
CREATE TABLE IF NOT EXISTS claims (
    id INTEGER PRIMARY KEY,
    claim_uid TEXT NOT NULL UNIQUE,              -- stable across re-runs
    evidence_ref TEXT DEFAULT '',                -- id in evidence.yaml, if curated
    entity_id TEXT DEFAULT '',                   -- '' while the name waits in match_queue
    name_as_written TEXT DEFAULT '',
    document_id INTEGER,
    snapshot_id INTEGER,
    origin TEXT NOT NULL CHECK (origin IN ('ai','rules','curated','register','manual')),
    field TEXT NOT NULL,                         -- a signal key or a fact field
    assertion TEXT NOT NULL DEFAULT 'asserted' CHECK (assertion IN
        ('asserted','negated','planned','conditional','ended','reported_by_others')),
    statement TEXT DEFAULT '',                   -- plain-English sentence
    value_text TEXT DEFAULT '',                  -- exact words
    value_normalised TEXT DEFAULT '',            -- country code, stage key...
    value_num REAL,
    value_unit TEXT DEFAULT '',
    value_currency TEXT DEFAULT '',
    value_per_year INTEGER DEFAULT 0,
    commodity TEXT DEFAULT '',                   -- English names, comma-separated
    counterparty_name TEXT DEFAULT '',
    counterparty_entity_id TEXT DEFAULT '',
    date_text TEXT DEFAULT '',
    date_start TEXT DEFAULT '',
    date_end TEXT DEFAULT '',
    quote_original TEXT DEFAULT '',
    quote_lang TEXT DEFAULT '',
    quote_english TEXT DEFAULT '',
    translation_status TEXT NOT NULL DEFAULT 'none' CHECK (translation_status IN ('none','machine','human')),
    quote_start INTEGER,                         -- character positions in the snapshot
    quote_end INTEGER,
    sentence_ids TEXT DEFAULT '[]',
    source_name TEXT DEFAULT '',
    source_url TEXT DEFAULT '',
    url_uncertain INTEGER DEFAULT 0,
    published_date TEXT DEFAULT '',
    accessed_date TEXT DEFAULT '',
    evidence_level TEXT NOT NULL CHECK (evidence_level IN
        ('register_filing','full_document','news_article','search_summary')),
    label TEXT NOT NULL CHECK (label IN ('stated','inferred','unverified')),
    status TEXT NOT NULL CHECK (status IN ('accepted','review','rejected','superseded')),
    reasons TEXT DEFAULT '[]',                   -- JSON list: why it is in review or rejected
    event_key TEXT DEFAULT '',                   -- same key = same real-world event
    created_at TEXT NOT NULL,
    reviewed_by TEXT DEFAULT '',
    reviewed_at TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_claims_entity ON claims(entity_id, field);
CREATE INDEX IF NOT EXISTS ix_claims_document ON claims(document_id);

CREATE TABLE IF NOT EXISTS trade_flows (
    id INTEGER PRIMARY KEY,
    source TEXT NOT NULL CHECK (source IN ('comext','comtrade')),
    partner_basis TEXT NOT NULL CHECK (partner_basis IN ('dispatch','origin')),
    reporter TEXT NOT NULL,
    partner TEXT NOT NULL,
    flow TEXT NOT NULL CHECK (flow IN ('import','export')),
    hs_code TEXT NOT NULL,
    description TEXT DEFAULT '',
    period TEXT NOT NULL,                        -- '2025' or '2025-03'
    quantity_t REAL,
    value_eur REAL,
    value_usd REAL,
    provisional INTEGER DEFAULT 0,
    source_url TEXT DEFAULT '',
    accessed_date TEXT NOT NULL,
    UNIQUE(source, partner_basis, reporter, partner, flow, hs_code, period)
);

CREATE TABLE IF NOT EXISTS tenders (
    id INTEGER PRIMARY KEY,
    source TEXT NOT NULL,                        -- ted | bzp
    notice_id TEXT NOT NULL,
    notice_type TEXT DEFAULT '',                 -- as the source calls it
    title TEXT DEFAULT '',
    title_english TEXT DEFAULT '',
    buyer_name TEXT DEFAULT '',
    buyer_nip TEXT DEFAULT '',
    buyer_entity_id TEXT DEFAULT '',
    country TEXT DEFAULT '',
    cpv_codes TEXT DEFAULT '[]',                 -- JSON list
    commodity TEXT DEFAULT '',
    quantity_text TEXT DEFAULT '',
    quantity_t REAL,
    estimated_value REAL,
    award_value REAL,
    currency TEXT DEFAULT '',
    bids_received INTEGER,
    winner_name TEXT DEFAULT '',
    winner_nip TEXT DEFAULT '',
    winner_entity_id TEXT DEFAULT '',
    published_date TEXT DEFAULT '',
    deadline TEXT DEFAULT '',
    contract_start TEXT DEFAULT '',
    contract_end TEXT DEFAULT '',
    source_url TEXT DEFAULT '',
    accessed_date TEXT NOT NULL,
    raw_json TEXT DEFAULT '',
    UNIQUE(source, notice_id)
);

CREATE TABLE IF NOT EXISTS opportunities (
    id TEXT PRIMARY KEY,
    entity_id TEXT NOT NULL,
    title TEXT NOT NULL,
    country TEXT DEFAULT '',
    businesses TEXT NOT NULL DEFAULT '[]',       -- JSON list: trading | xcelsior | finetech | ast
    summary TEXT DEFAULT '',
    first_question TEXT DEFAULT '',
    inputs TEXT NOT NULL DEFAULT '{}',           -- JSON: scoring input fields, each with evidence ids
    evidence_refs TEXT NOT NULL DEFAULT '[]',    -- JSON list of evidence.yaml ids
    not_recommended TEXT DEFAULT '',             -- reason, if it belongs on that page
    pipeline_status TEXT NOT NULL DEFAULT 'New' CHECK (pipeline_status IN
        ('New','Researching','Contacted','Parked','Rejected')),
    origin TEXT NOT NULL DEFAULT 'manual' CHECK (origin IN ('curated','scan','manual')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS opportunity_notes (
    id INTEGER PRIMARY KEY,
    opportunity_id TEXT NOT NULL REFERENCES opportunities(id),
    at TEXT NOT NULL,
    author TEXT DEFAULT '',
    text TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS opportunity_status_history (
    id INTEGER PRIMARY KEY,
    opportunity_id TEXT NOT NULL REFERENCES opportunities(id),
    at TEXT NOT NULL,
    old_status TEXT DEFAULT '',
    new_status TEXT NOT NULL,
    changed_by TEXT DEFAULT '',
    reason TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS source_health (
    source_id TEXT PRIMARY KEY,
    label TEXT DEFAULT '',
    last_run_id INTEGER,
    last_attempt_at TEXT DEFAULT '',
    last_success_at TEXT DEFAULT '',
    last_status TEXT DEFAULT '',                 -- working | partly | empty | failing | off
    last_detail TEXT DEFAULT '',
    last_new_documents INTEGER DEFAULT 0,
    consecutive_failures INTEGER DEFAULT 0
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
    # v2
    ("documents", "read_status", "TEXT DEFAULT ''"),   # see extractor.READ_STATUS
    ("extractions", "prompt_version", "TEXT DEFAULT ''"),
    ("extractions", "schema_version", "TEXT DEFAULT ''"),
]


def _migrate(con) -> None:
    for table, col, decl in MIGRATIONS:
        cols = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        if col not in cols:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
    # Text captured before snapshots existed becomes each document's first snapshot.
    # Looked up first: writing needs a lock, and every page of the dashboard connects.
    missing = con.execute("SELECT 1 FROM documents d WHERE NOT EXISTS (SELECT 1 FROM document_snapshots s"
                          " WHERE s.document_id=d.id) LIMIT 1").fetchone()
    if missing:
        con.execute("INSERT INTO document_snapshots(document_id, sha256, title, text, fetched_at, last_seen_at)"
                    " SELECT id, COALESCE(sha256,''), COALESCE(title,''), COALESCE(text,''), COALESCE(fetched_at,''),"
                    " COALESCE(fetched_at,'') FROM documents d"
                    " WHERE NOT EXISTS (SELECT 1 FROM document_snapshots s WHERE s.document_id=d.id)")
    con.commit()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: str | None = None) -> sqlite3.Connection:
    cfg = load_config()
    db_path = resolve(path or cfg["paths"]["db"])
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path, timeout=60)     # the dashboard and a run may write at once: wait, so a paid reply is not lost
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    for f in sorted((Path(__file__).parent / "schema").glob("*.sql")):
        con.executescript(f.read_text(encoding="utf-8"))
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
    """Store the current text and keep every earlier version in document_snapshots."""
    title = clean(title or "")
    row = con.execute("SELECT id, sha256 FROM documents WHERE url=?", (url,)).fetchone()
    at = now()
    if row:
        doc_id, changed = row["id"], row["sha256"] != sha256
        if changed:
            con.execute("UPDATE documents SET text=?, sha256=?, title=?, fetched_at=?, read_status='' WHERE id=?",
                        (text, sha256, title, at, doc_id))
    else:
        country = country or CURRENT_SOURCE.get("country", "")
        doc_id, changed = con.execute(
            "INSERT INTO documents(url, source, source_type, title, published, lang, fetched_at, text, sha256,"
            " country, exchange, ticker) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (url, source, source_type, title, published, lang, at, text, sha256, country, exchange, ticker)).lastrowid, True
    con.execute("INSERT INTO document_snapshots(document_id, sha256, title, text, fetched_at, last_seen_at)"
                " VALUES (?,?,?,?,?,?) ON CONFLICT(document_id, sha256) DO UPDATE SET last_seen_at=excluded.last_seen_at",
                (doc_id, sha256, title or "", text, at, at))
    con.commit()
    return doc_id, changed


def as_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)
