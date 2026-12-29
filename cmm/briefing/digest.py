"""The weekly digest: what is new since a date. New leads, changed signals, new tenders.

    weekly_digest(con, cfg, since="2026-12-22") -> [pdf, docx]

It prints accepted claims only, each with its note, and goes to the private reports folder."""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from .. import scoring, store
from ..config import country_name
from .build import Report, curated, options, reports_dir, stop
from .facts import Notes, Source, day, said, sentence
from .layout_docx import write_docx
from .layout_pdf import write_pdf


def digest_blocks(con, cfg: dict, since: str, today: date) -> list:
    settings = cfg["briefing"]
    limit = int(settings["digest_max_items"])
    accepted = {c["id"]: c for c in store.list_claims(con)}
    notes = Notes(accepted)
    names = {e["id"]: e["legal_name"] for e in store.list_entities(con)}
    opps = {o["id"]: o for o in store.list_opportunities(con)}
    scores = {s.opportunity_id: s for s in scoring.score_opportunities(con, cfg, today=today)}
    first = con.execute("SELECT MIN(created_at) FROM opportunities").fetchone()[0] or ""
    fresh = bool(first) and first[:10] >= since               # the database itself is new, so "added" says nothing

    def ok(text: str) -> bool:
        return bool(text) and not any(p.lower() in text.lower() for p in settings["blocked_phrases"])

    def more(items: list, kept: int) -> list:
        return [("small", f"And {len(items) - kept} more. See the dashboard.")] if len(items) > kept else []

    out = [("title", "Weekly digest: metals and minerals"),
           ("sub", f"{day(since)} to {day(today.isoformat())}. Based on public sources only."),
           ("p", "This lists what changed. It is not advice to deal.")]
    if fresh:
        out.append(("p", f"The database was first filled on {day(first)}, inside this period, so every lead in it counts as new. Facts are therefore chosen by the date their source was published."))

    new = sorted((o for o in opps.values() if o["created_at"][:10] >= since and not o["not_recommended"] and o["id"] in scores and ok(o["title"])),
                 key=lambda o: scores[o["id"]].rank or 999)
    out.append(("h2", f"New leads ({len(new)})"))
    rows = []
    for o in new[:limit]:
        s = scores[o["id"]]
        by_ref = [c for c in accepted.values() if c["evidence_ref"] in (o["evidence_refs"] or [])]
        rows.append([[("b", o["title"]), f"{stop(o['title'])} {country_name(cfg, o['country'])}."], [f"{s.low:.0f} to {s.high:.0f}"],
                     ["On the main list" if s.main_list else "Held: a basic fact is missing"], [_ask(cfg, o, by_ref) or "None yet"]])
    out += [("table", ["Lead", "Score", "State", "First question"], rows, [.36, .12, .22, .30]), *more(new, limit)] if rows else [("p", "None.")]

    when = "published_date" if fresh else "created_at"
    changed = [c for c in accepted.values() if c["field"] != "context" and (c[when] or "")[:10] >= since and ok(c["statement"] or c["quote_english"] or c["quote_original"])]
    changed.sort(key=lambda c: (c["published_date"] or "", c["id"]), reverse=True)
    out.append(("h2", f"New or changed signals ({len(changed)})"))
    if changed:
        out += [("bullets", [[("b", names.get(c["entity_id"]) or c["name_as_written"] or "Company not identified"), ": ", *said(c, notes)] for c in changed[:limit]]),
                *more(changed, limit)]
    else:
        out.append(("p", "None."))
    gone = con.execute("SELECT COUNT(*) FROM claims WHERE status='superseded' AND created_at < ? AND reviewed_at >= ?", (since, since)).fetchone()[0]
    if gone:
        out.append(("p", f"{gone} older {'fact was' if gone == 1 else 'facts were'} replaced by newer reading."))

    moves = [(h, o) for o in opps.values() for h in store.status_history(con, o["id"]) if h["old_status"] and h["at"][:10] >= since and ok(o["title"])]
    if moves:
        out += [("h2", "Moved in the pipeline"), ("bullets", [[f"{o['title']}: {h['old_status']} to {h['new_status']}, {day(h['at'])}."] for h, o in sorted(moves, key=lambda m: m[0]["at"])[:limit]])]

    tenders = [t for t in store.list_tenders(con) if (t["published_date"] or "")[:10] >= since and ok(t["title_english"] or t["title"])]
    out.append(("h2", f"New tenders ({len(tenders)})"))
    if tenders:
        items = []
        for t in tenders[:limit]:
            n = notes.number(Source({"ted": "TED, EU tender notices", "bzp": "BZP, Polish tender bulletin"}.get(t["source"], t["source"]) + f", notice {t['notice_id']}",
                                    t["source_url"], t["published_date"], t["accessed_date"], "register_filing", "stated"))
            text = f"{t['title_english'] or t['title']}. Buyer: {t['buyer_name'] or 'not named'}."
            text += f" Quantity: {t['quantity_t']:,.0f} tonnes." if t["quantity_t"] else ""
            text += f" Offers due {day(t['deadline'])}." if t["deadline"] else ""
            items.append([sentence(text), " ", ("ref", [n])])
        out += [("bullets", items), *more(tenders, limit)]
    else:
        out.append(("p", "None in the database for this period."))
    return [*out, ("notes", notes.end_page())]


def _ask(cfg: dict, opp: dict, claims: list[dict]) -> str:
    return curated(Report(None, cfg, opp["country"], date.today(), {}, []), opp["first_question"] or "", claims)


def weekly_digest(con, cfg: dict, *, since: str | date | None = None, today: date | None = None, draft: bool | None = None,
                  out_dir: str | Path | None = None) -> list[Path]:
    """`since`: the first day to include. Default: seven days ago."""
    today = today or date.today()
    since = date.fromisoformat(str(since)[:10]) if since else today - timedelta(days=7)
    blocks = digest_blocks(con, cfg, since.isoformat(), today)
    out, stem, opts = reports_dir(cfg, out_dir), f"Weekly_Digest_{today:%Y-%m-%d}", options(cfg, draft)
    return [write_pdf([blocks], out / f"{stem}.pdf", title="Weekly digest", **opts), write_docx([blocks], out / f"{stem}.docx", title="Weekly digest", **opts)]
