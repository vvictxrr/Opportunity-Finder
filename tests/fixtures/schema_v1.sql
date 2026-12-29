-- The first release's tables, copied from cmm/db.py at commit dc3d64d. Used to test migration.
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
