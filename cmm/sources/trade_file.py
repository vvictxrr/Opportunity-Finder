"""Trade figures saved with the tool, so that market pages work before the
first online scan. The file was made by research/scripts/pull_trade_data.py from
the same two official sources. Newer figures already in the database are kept."""
from __future__ import annotations

import csv
import re

from .. import db, store
from ..config import resolve
from .trade_common import from_label

BASIS = {"comext": "dispatch", "comtrade": "origin"}


def _num(s: str) -> float | None:
    return float(s) if s not in ("", None) else None


def read_rows(path, reporter: str) -> tuple[list[dict], list[str]]:
    """(rows, partner names that are not in partners.csv)"""
    rows, unknown = [], set()
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            m = re.match(r"\[(Comext|Comtrade), [^\]]*\]\s*(.*)", r["description"], re.S)
            if not m:
                raise ValueError(f"the description does not say which source the row is from: {r['description'][:60]!r}")
            source = m.group(1).lower()
            partner = from_label(r["origin"], source)
            if partner is None:
                unknown.add(r["origin"])
                continue
            rows.append({"source": source, "partner_basis": BASIS[source], "reporter": reporter, "partner": partner,
                         "flow": r["flow"], "hs_code": r["hs"], "period": r["year"], "quantity_t": _num(r["weight_t"]),
                         "description": m.group(2).strip() if source == "comext" else "",
                         "value_eur": _num(r["value_eur"]), "value_usd": _num(r["value_usd"]), "provisional": 0,
                         "source_url": r["source_url"], "accessed_date": r["accessed"]})
    return rows, sorted(unknown)


def collect(con, fetcher, run_id, cfg, src):
    path = resolve(src["file"])
    label = src.get("label", "Saved trade data")
    if not path.exists():
        db.log_source(con, run_id, label, src["file"], "error", "file not found")
        return []
    rows, unknown = read_rows(path, src.get("reporter", src.get("country", "")))
    key = ("source", "partner_basis", "reporter", "partner", "flow", "hs_code", "period")
    have = {tuple(r[k] for k in key): r["accessed_date"] for r in con.execute("SELECT * FROM trade_flows")}
    fresh = [r for r in rows if have.get(tuple(r[k] for k in key), "") < r["accessed_date"]]
    store.save_trade_flows(con, fresh)
    db.log_source(con, run_id, label, src["file"], "ok" if not unknown else "parse_error",
                  f"{len(fresh)} rows loaded, {len(rows) - len(fresh)} already there"
                  + (f"; unknown partners: {', '.join(unknown)}" if unknown else ""))
    return []
