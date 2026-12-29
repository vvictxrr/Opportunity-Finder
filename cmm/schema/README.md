Put `<module>.sql` here when a module needs its own table. Use `CREATE TABLE IF NOT EXISTS`.
Every file is run, in name order, each time the database is opened (`cmm/db.py`, `connect`).
Shared tables are in `cmm/db.py`.
