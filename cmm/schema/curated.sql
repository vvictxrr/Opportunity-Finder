-- Parts of the curated country files that the shared tables have no column for (cmm/curated.py).
CREATE TABLE IF NOT EXISTS opportunity_details (
    opportunity_id TEXT PRIMARY KEY,
    details TEXT NOT NULL DEFAULT '{}'   -- JSON: type, commodity, region, lat, lon, next_step, questions, risks, unknowns
);

CREATE TABLE IF NOT EXISTS entity_listings (
    entity_id TEXT PRIMARY KEY,
    isin TEXT DEFAULT '',
    exchange TEXT DEFAULT '',
    ticker TEXT DEFAULT ''
);

-- Which stored company was joined to which curated one, because both had the same KRS number.
CREATE TABLE IF NOT EXISTS entity_merges (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,
    old_id TEXT NOT NULL,
    new_id TEXT NOT NULL,
    krs TEXT NOT NULL,
    old_name TEXT DEFAULT ''
);
