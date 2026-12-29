-- Verdict of the cheap first pass, one row per version of a document (cmm/ai_steps.py).
CREATE TABLE IF NOT EXISTS document_triage (
    document_id INTEGER NOT NULL,
    doc_sha TEXT NOT NULL,
    relevant TEXT NOT NULL,              -- yes | no | unsure | failed
    opportunity_type TEXT DEFAULT '',    -- financing | offtake | supply | feedstock | peer | none
    reason_code TEXT DEFAULT '',
    sentence_ids TEXT DEFAULT '[]',      -- JSON list: the sentences it rests on
    injection_suspected INTEGER DEFAULT 0,
    stopped INTEGER DEFAULT 0,           -- 1: a clear "no", so the document was not read further
    model TEXT DEFAULT '',
    prompt_version TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    PRIMARY KEY (document_id, doc_sha)
);

-- Verdict of the final check on one opportunity (cmm/final_check.py). It can only lower trust.
CREATE TABLE IF NOT EXISTS final_checks (
    id INTEGER PRIMARY KEY,
    opportunity_id TEXT NOT NULL,
    input_sha TEXT NOT NULL,             -- hash of exactly the claims it saw
    verdict TEXT NOT NULL CHECK (verdict IN ('confirm','downgrade','flag')),
    problems TEXT DEFAULT '[]',          -- JSON: [{code, text, claim_ids, words}]
    claim_ids TEXT DEFAULT '[]',         -- JSON: the claims it saw
    model TEXT DEFAULT '',
    prompt_version TEXT DEFAULT '',
    run_id INTEGER,
    created_at TEXT NOT NULL,
    UNIQUE (opportunity_id, input_sha, model, prompt_version)
);
