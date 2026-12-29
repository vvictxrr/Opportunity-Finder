"""The Polish VAT list ("biala lista"): tax number to KRS number and VAT status.

It joins tenders, which print tax numbers, to the court register. At most 100
searches a day are allowed, and going over can block access until midnight, so
each run asks for `max_per_run` numbers at most and skips recent answers.

The reply also holds bank accounts and people's names. Both are removed before
anything is saved."""
from __future__ import annotations

import json
from datetime import date, timedelta

from .. import db, store
from .base import entity_index
from .registers import upsert

URL = "https://wykazpodatnikowvat.mf.gov.pl/api/search/nip/{nip}?date={day}"
KEEP = ("name", "nip", "statusVat", "regon", "krs", "registrationLegalDate", "removalDate")


def clean(content: bytes) -> bytes:
    try:
        s = (json.loads(content).get("result") or {}).get("subject")
    except (ValueError, AttributeError):
        return content
    return json.dumps({"result": {"subject": {k: s.get(k) for k in KEEP} if s else None}}, ensure_ascii=False).encode()


def wanted(con, country: str, recent: str) -> dict[str, str]:
    """{tax number: entity id or ''}: known companies first (those without a KRS
    number before the rest), then buyers and winners seen in tenders."""
    out: dict[str, str] = {}
    for r in con.execute("SELECT id, nip FROM entities WHERE nip<>'' AND country=? ORDER BY krs IS NOT NULL, id", (country,)):
        out.setdefault(r["nip"], r["id"])
    for r in con.execute("SELECT buyer_nip n FROM tenders WHERE buyer_nip<>'' UNION SELECT winner_nip FROM tenders WHERE winner_nip<>''"):
        out.setdefault(r["n"], "")
    done = {r["nip"] for r in con.execute("SELECT nip FROM vat_status WHERE accessed_date>?", (recent,))}
    return {k: v for k, v in out.items() if k not in done}


def collect(con, fetcher, run_id, cfg, src):
    from ..entities import valid_krs

    label, today = src.get("label", "VAT list"), date.today()
    entity_index(con, cfg)
    recent = (today - timedelta(days=int(src.get("refresh_days", 30)))).isoformat()
    todo = list(wanted(con, src.get("country", ""), recent).items())
    if not todo:
        db.log_source(con, run_id, label, "", "no_items", "no company with a tax number to check")
    for nip, eid in todo[:min(int(src.get("max_per_run", 40)), 90)]:
        url = URL.format(nip=nip, day=today)
        res = fetcher.get(url, clean=clean)
        if not res.ok:
            db.log_source(con, run_id, label, url, res.status, res.detail)
            if res.status in ("blocked", "robots_unavailable", "robots_disallowed", "network_refused"):
                break                                  # the host refuses us: do not repeat it for every company
            continue
        try:
            s = json.loads(res.text)["result"]["subject"] or {}
        except (ValueError, KeyError, TypeError) as e:
            db.log_source(con, run_id, label, url, "parse_error", repr(e))
            continue
        krs = s.get("krs") if valid_krs(s.get("krs")) else ""
        e = store.get_entity(con, eid) if eid else None
        if e and krs and not e["krs"]:
            taken = con.execute("SELECT 1 FROM entities WHERE krs=?", (krs,)).fetchone()
            if not taken:
                store.upsert_entity(con, id=eid, legal_name=e["legal_name"], krs=krs, identity_status=e["identity_status"])
        upsert(con, "vat_status", "nip", {
            "nip": nip, "entity_id": eid, "name": s.get("name") or "", "status": s.get("statusVat") or "", "krs": krs or "",
            "regon": s.get("regon") or "", "registered_on": s.get("registrationLegalDate") or "",
            "removed_on": s.get("removalDate") or "", "source_url": url, "accessed_date": today.isoformat()})
        db.log_source(con, run_id, label, url, res.status, f"{s.get('name') or nip}: {s.get('statusVat') or 'not on the list'}")
    return []
