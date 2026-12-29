"""Read the private tables filled by krs, vat and concessions (cmm/schema/sources.sql)."""
from __future__ import annotations

import json

_JSON = ("activities", "company_owners", "board", "proceedings")


def krs_extract(con, *, krs: str = "", entity_id: str = "") -> dict | None:
    """The latest court register extract of one company, or None."""
    r = con.execute("SELECT * FROM krs_extracts WHERE (?<>'' AND krs=?) OR (?<>'' AND entity_id=?)",
                    (krs, krs, entity_id, entity_id)).fetchone()
    return {k: json.loads(v) if k in _JSON else v for k, v in dict(r).items()} if r else None


def vat_status(con, *, nip: str = "", entity_id: str = "") -> dict | None:
    r = con.execute("SELECT * FROM vat_status WHERE (?<>'' AND nip=?) OR (?<>'' AND entity_id=?)",
                    (nip, nip, entity_id, entity_id)).fetchone()
    return dict(r) if r else None


def list_concessions(con, *, entity_id: str = "", kind: str = "", current_only: bool = True) -> list[dict]:
    """Exploration licences and applications. The source does not cover mining licences."""
    latest = con.execute("SELECT MAX(last_seen) FROM concessions").fetchone()[0] or ""
    return [dict(r) for r in con.execute(
        "SELECT * FROM concessions WHERE (?='' OR entity_id=?) AND (?='' OR kind=?) AND (?=0 OR last_seen=?)"
        " ORDER BY decision_date DESC, name", (entity_id, entity_id, kind, kind, int(current_only), latest))]


def upsert(con, table: str, key: str, row: dict, *, keep: tuple[str, ...] = ()) -> None:
    """Insert or update one row; `key` is the comma-separated unique key."""
    cols = list(row)
    changes = ", ".join(f"{c}=excluded.{c}" for c in cols if c not in key.split(",") and c not in keep)
    con.execute(f"INSERT INTO {table}({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
                f" ON CONFLICT({key}) DO UPDATE SET {changes}",
                [json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for v in row.values()])
    con.commit()
