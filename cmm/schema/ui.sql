-- The ranking as it stood after each run, so that moves can be shown (cmm/ui/snapshots.py).
CREATE TABLE IF NOT EXISTS ranking_snapshots (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,
    reason TEXT DEFAULT '',              -- which run it followed
    rubric_version TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS ranking_snapshot_rows (
    snapshot_id INTEGER NOT NULL REFERENCES ranking_snapshots(id),
    opportunity_id TEXT NOT NULL,
    title TEXT NOT NULL,
    rank INTEGER NOT NULL,               -- 0: not ranked, because we advise against it
    low REAL NOT NULL,
    high REAL NOT NULL,
    main_list INTEGER NOT NULL,
    PRIMARY KEY (snapshot_id, opportunity_id)
);
