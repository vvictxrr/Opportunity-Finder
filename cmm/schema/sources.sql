-- Private tables of the source modules (owner: B1). Read them with the helpers
-- in cmm/sources/registers.py.

-- One row per company: what the court register (KRS) says today.
CREATE TABLE IF NOT EXISTS krs_extracts (
    krs TEXT PRIMARY KEY,
    entity_id TEXT DEFAULT '',
    name TEXT NOT NULL,
    legal_form TEXT DEFAULT '',
    nip TEXT DEFAULT '',
    regon TEXT DEFAULT '',
    address TEXT DEFAULT '',
    region TEXT DEFAULT '',
    website TEXT DEFAULT '',
    main_activity TEXT DEFAULT '',
    activities TEXT DEFAULT '[]',        -- JSON list of {code, text}
    share_capital REAL,
    capital_currency TEXT DEFAULT '',
    company_owners TEXT DEFAULT '[]',    -- JSON list of {name, krs, shares}: companies only
    individual_owners INTEGER DEFAULT 0, -- how many owners are people. Their names are masked and not kept
    board TEXT DEFAULT '{}',             -- JSON {role: how many people}. No names
    accounts_period TEXT DEFAULT '',     -- period of the latest annual accounts filed
    accounts_filed_on TEXT DEFAULT '',   -- '' if the register lists none
    proceedings TEXT DEFAULT '[]',       -- JSON list of {kind, opened, closed, outcome}
    last_entry_date TEXT DEFAULT '',
    source_url TEXT DEFAULT '',
    accessed_date TEXT NOT NULL
);
-- One row per tax number checked in the VAT list.
CREATE TABLE IF NOT EXISTS vat_status (
    nip TEXT PRIMARY KEY,
    entity_id TEXT DEFAULT '',
    name TEXT DEFAULT '',
    status TEXT DEFAULT '',              -- as the ministry writes it: Czynny, Zwolniony, Niezarejestrowany; '' = not on the list
    krs TEXT DEFAULT '',
    regon TEXT DEFAULT '',
    registered_on TEXT DEFAULT '',
    removed_on TEXT DEFAULT '',
    source_url TEXT DEFAULT '',
    accessed_date TEXT NOT NULL
);
-- Exploration licences and pending applications. Mining (extraction) licences are NOT in this source.
CREATE TABLE IF NOT EXISTS concessions (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('licence','application')),
    number TEXT DEFAULT '',
    name TEXT NOT NULL,
    activity TEXT DEFAULT '',            -- as written
    mineral TEXT DEFAULT '',
    operator TEXT DEFAULT '',            -- never given for applications
    entity_id TEXT DEFAULT '',
    decision_date TEXT DEFAULT '',
    first_seen TEXT DEFAULT '',          -- date of the first file that lists it
    last_seen TEXT DEFAULT '',           -- date of the last file that lists it
    source_url TEXT DEFAULT '',
    accessed_date TEXT NOT NULL,
    UNIQUE(kind, number, name)
);
