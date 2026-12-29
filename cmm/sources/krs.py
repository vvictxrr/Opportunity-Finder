"""KRS, the Polish court register: today's extract, by KRS number.

Free, no login. There is no search by name, so the numbers come from the
country's entities.yaml, the database (the VAT list supplies some), and the
source's own `krs_numbers`. No company record is created here: an extract whose
number is in none of our files is kept without a link, and linked once it is added.

The register masks people's names ("K*****"). We keep roles and head counts only
and never try to undo the masking. Some free-text entries still name notaries or
court officers, so those texts are cut out before anything is saved."""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date, timedelta

import yaml

from .. import db, store
from ..config import resolve
from .base import register_claim
from .registers import krs_extract, upsert

URL = "https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/{krs}?rejestr={part}&format=json"
MONTHS = {"STYCZNIA": 1, "LUTEGO": 2, "MARCA": 3, "KWIETNIA": 4, "MAJA": 5, "CZERWCA": 6, "LIPCA": 7, "SIERPNIA": 8,
          "WRZEŚNIA": 9, "PAŹDZIERNIKA": 10, "LISTOPADA": 11, "GRUDNIA": 12}
KINDS = {"postepowanieUpadlosciowe": "bankruptcy", "postepowanieUkladowe": "arrangement", "likwidacja": "liquidation"}
OLD_YEARS = 5          # an entry this old with no recorded end goes to a person


def clean(content: bytes) -> bytes:
    """Drop the sections that hold people or free text naming them."""
    try:
        js = json.loads(content)
        d = js["odpis"]["dane"]
    except (ValueError, KeyError, TypeError):
        return content
    one, six = d.get("dzial1") or {}, d.get("dzial6") or {}
    one.pop("umowaStatut", None)
    for owner in one.get("wspolnicySpzoo") or []:
        for k in ("nazwisko", "imiona", "identyfikator"):
            if k in owner:
                owner[k] = "removed"
    for item in _walk(six):
        for k, v in item.items():
            if isinstance(v, str) and len(v) > 40:
                item[k] = " ".join(_dates(v)) + " [text shortened]" if re.search(r"NOTARIUSZ|REPERTORIUM|SĘDZI|SYNDYK|NADZORC", v, re.I) else v
    for k in ("dzial2",):
        for organ in _walk(d.get(k) or {}):
            for name in ("nazwisko", "imiona", "identyfikator"):
                organ.pop(name, None)
    return json.dumps(js, ensure_ascii=False).encode()


def _walk(x):
    if isinstance(x, dict):
        yield x
        for v in list(x.values()):
            yield from _walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from _walk(v)


def _dates(text: str) -> list[str]:
    """Every date in a text, as YYYY-MM-DD, in the order written."""
    out = []
    for m in re.finditer(r"(\d{1,2})[./](\d{1,2})[./](\d{4})|(\d{1,2}) ([A-ZŹŚ]+) (\d{4})|(\d{4})-(\d\d)-(\d\d)", (text or "").upper()):
        g = m.groups()
        if g[0]:
            y, mo, d = g[2], int(g[1]), int(g[0])
        elif g[3]:
            y, mo, d = g[5], MONTHS.get(g[4], 0), int(g[3])
        else:
            y, mo, d = g[6], int(g[7]), int(g[8])
        try:
            out.append(date(int(y), mo, d).isoformat())
        except ValueError:
            pass
    return out


def _num(s) -> float | None:
    s = re.sub(r"[ \u00a0]", "", str(s or "")).replace(".", "").replace(",", ".")
    return float(s) if re.fullmatch(r"\d+(\.\d+)?", s) else None


def proceedings(six: dict) -> list[dict]:
    """Bankruptcy, restructuring and liquidation entries: {kind, opened, closed, outcome}."""
    out = []
    for key, value in six.items():
        kind = KINDS.get(key) or ("restructuring" if "restruktur" in key.lower() else "")
        if not kind:
            continue                                  # mergers, splits, dissolution details
        for item in value if isinstance(value, list) else [value]:
            opened, closed, outcome = [], [], ""
            for k, v in item.items() if isinstance(item, dict) else ():
                ending = re.match(r"(?i)(opis)?zakoncz|uchyl", k)
                found = [d for x in _walk(v) for t in x.values() if isinstance(t, str) for d in _dates(t)] if isinstance(v, (dict, list)) else _dates(v)
                (closed if ending else opened).extend(found)
                if ending and isinstance(v, dict):
                    outcome = outcome or v.get("opisSposobuZakonczeniaPostepowania") or ""
            if isinstance(item, dict) and (opened or closed or any(item.values())):
                out.append({"kind": kind, "opened": min(opened) if opened else "", "closed": max(closed) if closed else "",
                            "how": item.get("sposobProwadzeniaPostepowania") or "" if isinstance(item, dict) else "", "outcome": outcome})
    return out


def parse(js: dict, *, url: str, accessed: str) -> dict:
    """A krs_extracts row."""
    o = js["odpis"]
    d, head = o["dane"], o["naglowekA"]
    one, three = d["dzial1"], d.get("dzial3") or {}
    who = one["danePodmiotu"]
    ids, seat = who.get("identyfikatory") or {}, one.get("siedzibaIAdres") or {}
    a = seat.get("adres") or {}
    street = " ".join(x for x in (a.get("ulica") or a.get("miejscowosc"), a.get("nrDomu")) if x)
    if a.get("nrLokalu"):
        street += f"/{a['nrLokalu']}"
    act = three.get("przedmiotDzialalnosci") or {}
    codes = [{"code": ".".join(str(x[k]) for k in ("kodDzial", "kodKlasa", "kodPodklasa") if x.get(k)), "text": x.get("opis", "")}
             for k in ("przedmiotPrzewazajacejDzialalnosci", "przedmiotPozostalejDzialalnosci") for x in act.get(k) or []]
    main = act.get("przedmiotPrzewazajacejDzialalnosci") or []
    filed = (three.get("wzmiankiOZlozonychDokumentach") or {}).get("wzmiankaOZlozeniuRocznegoSprawozdaniaFinansowego") or []
    # The latest PERIOD counts, not the latest filing: old accounts are sometimes filed late.
    periods = sorted((max(_dates(x.get("zaOkresOdDo", "")), default=""), (_dates(x.get("dataZlozenia", "")) or [""])[0],
                      x.get("zaOkresOdDo", "")) for x in filed)
    two = d.get("dzial2") or {}
    roles = Counter(p.get("funkcjaWOrganie") for p in _walk(two.get("reprezentacja") or {}) if p.get("funkcjaWOrganie"))
    for organ in two.get("organNadzoru") or []:
        roles[organ.get("nazwa") or "RADA NADZORCZA"] += len(organ.get("sklad") or [])
    owners = one.get("wspolnicySpzoo") or []
    capital = (one.get("kapital") or {}).get("wysokoscKapitaluZakladowego") or {}
    return {"krs": head["numerKRS"], "name": who["nazwa"], "legal_form": who.get("formaPrawna", ""), "nip": ids.get("nip") or "",
            "regon": ids.get("regon") or "",
            "address": ", ".join(x for x in (street, " ".join(y for y in (a.get("kodPocztowy"), a.get("miejscowosc")) if y)) if x),
            "region": (seat.get("siedziba") or {}).get("wojewodztwo") or "", "website": (seat.get("adresStronyInternetowej") or "").lower(),
            "main_activity": main[0].get("opis", "") if main else "", "activities": codes,
            "share_capital": _num(capital.get("wartosc")), "capital_currency": capital.get("waluta") or "",
            "company_owners": [{"name": w["nazwa"], "krs": n if (n := (w.get("krs") or {}).get("krs", "")) != "0" * 10 else "",
                                "shares": w.get("posiadaneUdzialy", "")} for w in owners if w.get("nazwa")],
            "individual_owners": sum(1 for w in owners if not w.get("nazwa")), "board": dict(roles),
            "accounts_period": periods[-1][2] if periods else "", "accounts_filed_on": periods[-1][1] if periods else "",
            "proceedings": proceedings(d.get("dzial6") or {}), "last_entry_date": (_dates(head.get("dataOstatniegoWpisu", "")) or [""])[0],
            "source_url": url, "accessed_date": accessed}


def save_proceedings(con, row: dict) -> int:
    """One claim per entry in section 6. Closed ones are kept as 'ended'."""
    n = 0
    for p in row["proceedings"]:
        when = f" opened {p['opened']}" if p["opened"] else ""
        text = f"{row['name']}: {p['kind']} entry in the court register,{when}" + (f", closed {p['closed']}" if p["closed"] else ", no end recorded")
        old = not p["closed"] and (not p["opened"] or p["opened"] < (date.today() - timedelta(days=365 * OLD_YEARS)).isoformat())
        register_claim(con, entity_id=row["entity_id"], field="insolvency_or_restructuring", statement=text.replace(",,", ","),
                       quote=p["how"] or p["outcome"], quote_lang="pl", value_text=p["how"], event_date=p["opened"],
                       date_text=p["opened"], assertion="ended" if p["closed"] else "asserted", source_name="KRS (court register)",
                       source_url=row["source_url"], accessed=row["accessed_date"], name_as_written=row["name"],
                       status="review" if old else "accepted",
                       reasons=["the register shows no end for this old entry; check if it is still open"] if old else [],
                       event_key=f"{row['entity_id']}|insolvency_or_restructuring|{p['kind']}|{p['opened']}")
        n += 1
    return n


def numbers(con, cfg, src) -> dict[str, str]:
    """{KRS number: entity id or ''} from the pack's entities.yaml, the database and the source's own list."""
    from ..entities import valid_krs

    out: dict[str, str] = {str(k): "" for k in src.get("krs_numbers") or []}
    for r in con.execute("SELECT id, krs FROM entities WHERE krs IS NOT NULL AND (country=? OR country='')", (src.get("country", ""),)):
        out[r["krs"]] = r["id"]
    pack = cfg["packs"].get(src.get("country", "")) or {}
    f = resolve(f"{pack['dir']}/entities.yaml") if pack.get("dir") else None
    if f and f.exists():
        for e in (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("entities") or []:
            if e.get("krs"):
                out[str(e["krs"])] = e["id"]
    return {k: v for k, v in out.items() if valid_krs(k)}


def collect(con, fetcher, run_id, cfg, src):
    from ..entities import name_key
    from .base import entity_index

    label, today = src.get("label", "KRS"), date.today()
    entity_index(con, cfg)                             # loads the curated companies first
    recent = (today - timedelta(days=int(src.get("refresh_days", 7)))).isoformat()
    fresh = {r["krs"] for r in con.execute("SELECT krs FROM krs_extracts WHERE accessed_date>?", (recent,))}
    known = numbers(con, cfg, src)
    # A company added to entities.yaml after its extract was read gets linked now.
    for r in con.execute("SELECT krs, entity_id FROM krs_extracts").fetchall():
        eid = known.get(r["krs"], "")
        if eid and eid != r["entity_id"]:
            con.execute("UPDATE krs_extracts SET entity_id=? WHERE krs=?", (eid, r["krs"]))
            save_proceedings(con, krs_extract(con, krs=r["krs"]))
    todo = {k: v for k, v in known.items() if k not in fresh}
    if not todo:
        db.log_source(con, run_id, label, "", "ok", f"nothing to do: {len(fresh)} extracts are newer than {recent}")
    for krs, eid in todo.items():
        for part in ("P", "S"):                        # companies; associations and foundations
            url = URL.format(krs=krs, part=part)
            res = fetcher.get(url, clean=clean)
            if res.http_status != 404:
                break
        if not res.ok:
            db.log_source(con, run_id, label, url, res.status, f"{krs}: {res.detail}")
            continue
        try:
            row = parse(json.loads(res.text), url=url, accessed=today.isoformat())
        except (ValueError, KeyError, TypeError) as e:
            db.log_source(con, run_id, label, url, "parse_error", f"{krs}: {e!r}")
            continue
        note = ""
        if eid:
            e = store.get_entity(con, eid)
            if e and name_key(e["legal_name"]) != name_key(row["name"]):
                note = f"; our file calls it {e['legal_name']!r}"
        row["entity_id"] = eid
        upsert(con, "krs_extracts", "krs", row)
        if eid:
            save_proceedings(con, row)
        db.log_source(con, run_id, label, url, res.status,
                      f"{row['name']}: accounts {row['accounts_period'] or 'none listed'}, {len(row['proceedings'])} proceedings{note}")
    return []
