"""The ranking after each run, and what has changed since a date."""
from __future__ import annotations

from datetime import datetime, timedelta

from .. import store
from ..db import now
from ..scoring import score_opportunities

FIRST_LOAD_MINUTES = 10      # facts stored within this time of the very first one are the starting set, not news


def save(con, cfg: dict, reason: str) -> int | None:
    """Store today's ranking with the standard weights. None if there is nothing to rank."""
    titles = {o["id"]: o["title"] for o in store.list_opportunities(con)}
    if not titles:
        return None
    scores = score_opportunities(con, cfg)
    sid = con.execute("INSERT INTO ranking_snapshots(at, reason, rubric_version) VALUES (?,?,?)",
                      (now(), reason, scores[0].rubric_version)).lastrowid
    con.executemany("INSERT INTO ranking_snapshot_rows(snapshot_id, opportunity_id, title, rank, low, high, main_list) VALUES (?,?,?,?,?,?,?)",
                    [(sid, s.opportunity_id, titles[s.opportunity_id], s.rank, s.low, s.high, int(s.main_list)) for s in scores])
    con.commit()
    return sid


def _rows(con, snapshot_id: int) -> dict[str, dict]:
    return {r["opportunity_id"]: dict(r) for r in con.execute("SELECT * FROM ranking_snapshot_rows WHERE snapshot_id=?", (snapshot_id,))}


def rank_moves(con, since: str) -> dict:
    """{"before", "after", "moves"}: the newest snapshot against the last one taken before `since`,
    or the oldest one there is. moves: leads that moved, are new, or are gone."""
    snaps = [dict(r) for r in con.execute("SELECT * FROM ranking_snapshots ORDER BY id")]
    if len(snaps) < 2:
        return {"before": snaps[0] if snaps else None, "after": None, "moves": []}
    after = snaps[-1]
    older = [s for s in snaps[:-1] if s["at"] < since]
    before = older[-1] if older else snaps[0]
    a, b, moves = _rows(con, before["id"]), _rows(con, after["id"]), []
    for i in {**b, **a}:
        old, new = a.get(i), b.get(i)
        if old and new and (old["rank"], old["low"], old["high"], old["main_list"]) == (new["rank"], new["low"], new["high"], new["main_list"]):
            continue
        moves.append({"id": i, "title": (new or old)["title"], "old": old, "new": new})
    moves.sort(key=lambda m: ((m["new"] or {}).get("rank") or 999, m["title"]))
    return {"before": before, "after": after, "moves": moves, "same_rules": before["rubric_version"] == after["rubric_version"]}


def changes(con, days: int, today: datetime | None = None) -> dict:
    """Everything new in the last `days` days."""
    today = today or datetime.fromisoformat(now())
    since = (today - timedelta(days=days)).isoformat(timespec="seconds")
    first = con.execute("SELECT MIN(created_at) AS at FROM claims").fetchone()["at"]
    started = (datetime.fromisoformat(first) + timedelta(minutes=FIRST_LOAD_MINUTES)).isoformat(timespec="seconds") if first else ""
    claims = [c for c in store.list_claims(con, status=None) if c["created_at"] >= since and c["status"] != "superseded"]
    return {
        "since": since,
        "starting_set": sum(c["created_at"] <= started for c in claims),
        "claims": [c for c in claims if c["created_at"] > started],
        "statuses": [dict(r) for r in con.execute(
            "SELECT h.*, o.title FROM opportunity_status_history h JOIN opportunities o ON o.id=h.opportunity_id"
            " WHERE h.at>=? AND h.old_status<>'' ORDER BY h.id DESC", (since,))],
        "tenders": [t for t in store.list_tenders(con) if (t["published_date"] or "") >= since[:10]],
        "ranks": rank_moves(con, since),
    }
