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
