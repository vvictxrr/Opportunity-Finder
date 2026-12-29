"""TED: public tenders in the EU above the EU threshold, through the official
search service (api.ted.europa.eu). The website refuses automated visits and is
never fetched; links to it are for people.

One search per commodity, then a check of our own against the titles, because
the full-text search also finds notices that mention a word in passing. A wrong
search returns nothing and no error, so a control search that must find
something runs first."""
from __future__ import annotations

import json
import re
from datetime import date

from .. import db, store
from .base import entity_index, match_id
from .tender_common import add_period, commodities_for, quantity

URL = "https://api.ted.europa.eu/v3/notices/search"
NOTICE_PAGE = "https://ted.europa.eu/en/notice/-/detail/{}"
FIELDS = ["publication-number", "notice-type", "notice-title", "title-lot", "description-lot", "description-proc", "buyer-name",
          "buyer-identifier", "publication-date", "classification-cpv", "deadline-receipt-tender-date-lot",
          "estimated-value-proc", "estimated-value-cur-proc", "estimated-value-lot", "result-value-notice", "total-value",
          "total-value-cur", "tender-value", "tender-value-cur", "winner-name", "winner-identifier", "winner-decision-date",
          "contract-conclusion-date", "contract-duration-start-date-lot", "contract-duration-end-date-lot",
          "contract-duration-period-lot", "received-submissions-type-code", "received-submissions-type-val",
          "document-url-lot"]


def build_query(country: str, since: str, commodity: dict) -> str:
    """One `FT ~` per word: a list inside one `FT ~` silently finds nothing."""
    parts = [f"FT ~ ({t})" if "*" in t else f'FT ~ "{t}"' for t in commodity.get("ted_words") or []]
    if commodity.get("cpv"):
        cpv = f"classification-cpv IN ({' '.join(commodity['cpv'])})"
        if commodity.get("cpv_not"):
            cpv = f"({cpv} AND NOT (classification-cpv IN ({' '.join(commodity['cpv_not'])})))"
        parts.append(cpv)
    return (f"place-of-performance = {country} AND publication-date >= {since.replace('-', '')} AND ({' OR '.join(parts)})"
            " SORT BY publication-date DESC")


def _texts(v, lang: str = "pol") -> list[str]:
    """TED gives a text as {"pol": "..."} or {"pol": ["...", "..."]}."""
    if isinstance(v, dict):
        v = v.get(lang) or next(iter(v.values()), [])
    return [x for x in ([v] if isinstance(v, str) else v or []) if isinstance(x, str)]


def _first(v) -> str:
    return (v[0] if isinstance(v, list) and v else v if isinstance(v, str) else "") or ""


def _day(v) -> str:
    """The earliest date in the field, as YYYY-MM-DD."""
    days = [str(x)[:10] for x in (v if isinstance(v, list) else [v] if v else [])]
    return min(days) if days else ""


def _num(v) -> float | None:
    v = v[0] if isinstance(v, list) and len(v) == 1 else v
    try:
        return None if v is None or isinstance(v, list) else float(v)
    except ValueError:
        return None


def _nip(v) -> str:
    """'NIP 631-020-07-71' and '6310200771' both appear. '' if there is not exactly one valid number."""
    from ..entities import valid_nip

    found = {d for x in (v if isinstance(v, list) else [v] if v else []) if valid_nip(d := re.sub(r"\D", "", str(x)))}
    return found.pop() if len(found) == 1 else ""


def parse_notice(n: dict, commodities: list[dict], *, country: str, accessed: str) -> dict | None:
    """A row for the tenders table, or None if the notice is about something else."""
    title = " ".join(_texts(n.get("notice-title")))
    lots, desc = _texts(n.get("title-lot")), "\n".join(_texts(n.get("description-proc")) + _texts(n.get("description-lot")))
    found = commodities_for("\n".join([title] + lots), desc, commodities)
    if not found:
        return None
    award = n.get("notice-type", "").startswith("can")
    words, tonnes = quantity(title, lots, desc)
    signed = sorted(str(x)[:10] for x in n.get("contract-conclusion-date") or [])
    start, end, basis = _day(n.get("contract-duration-start-date-lot")), "", ""
    ends = sorted(str(x)[:10] for x in n.get("contract-duration-end-date-lot") or [])
    periods = {(p.get("value"), p.get("unit")) for p in n.get("contract-duration-period-lot") or []}
    if ends:
        end, basis = ends[-1], "stated"
    elif (start or signed) and len(periods) == 1:
        value, unit = periods.pop()
        if str(value or "").isdigit():
            end = add_period(start or signed[-1], int(value), unit or "")
            basis = "worked out: start or signing date plus the stated period" if end else ""
    codes, vals = n.get("received-submissions-type-code") or [], n.get("received-submissions-type-val") or []
    totals = [v for c, v in zip(codes, vals) if c == "tenders"]
    # A bid total is only clear with one lot: with more, the reply mixes the lots.
    bids = int(totals[0]) if len(totals) == 1 and len(codes) == len(vals) and len(lots) <= 1 and totals[0].isdigit() else None
    lot_value = n.get("estimated-value-lot") or []
    estimated = _num(n.get("estimated-value-proc"))
    if estimated is None and len(lot_value) == 1 and len(lots) <= 1:
        estimated = _num(lot_value)
    award_value = (_num(n.get("result-value-notice")) or _num(n.get("total-value"))) if award else None
    number = n["publication-number"]
    eng = _texts({"eng": n["notice-title"]["eng"]}, "eng") if (n.get("notice-title") or {}).get("eng") else []
    raw = {"other_commodities": found[1:], "lot_titles": lots[:20], "signed": signed, "contract_end_basis": basis,
           "duration": n.get("contract-duration-period-lot"), "tender_values": n.get("tender-value"),
           "submission_codes": codes, "submission_values": vals, "documents": sorted(set(_texts(n.get("document-url-lot"))))[:5]}
    return {"source": "ted", "notice_id": number, "notice_type": n.get("notice-type", ""), "title": title,
            "title_english": " ".join(eng), "buyer_name": "; ".join(dict.fromkeys(_texts(n.get("buyer-name")))),
            "buyer_nip": _nip(n.get("buyer-identifier")), "country": country,
            "cpv_codes": list(dict.fromkeys(n.get("classification-cpv") or [])), "commodity": found[0],
            "quantity_text": words, "quantity_t": tonnes, "estimated_value": estimated, "award_value": award_value,
            "currency": _first(n.get("total-value-cur")) or _first(n.get("estimated-value-cur-proc")) or _first(n.get("tender-value-cur")),
            "bids_received": bids, "winner_name": "; ".join(dict.fromkeys(_texts(n.get("winner-name")))) if award else "",
            "winner_nip": _nip(n.get("winner-identifier")) if award else "", "published_date": _day(n.get("publication-date")),
            "deadline": _day(n.get("deadline-receipt-tender-date-lot")), "contract_start": start or (signed[0] if signed else ""),
            "contract_end": end, "source_url": NOTICE_PAGE.format(number), "accessed_date": accessed,
            "raw_json": json.dumps({k: v for k, v in raw.items() if v}, ensure_ascii=False)}


def search(fetcher, query: str, *, max_pages: int, cache_hours=None):
    """Yield (fetch result, reply) per page. Stops at the last page or max_pages."""
    token = None
    for _ in range(max_pages):
        body = {"query": query, "fields": FIELDS, "limit": 100, "scope": "ALL", "paginationMode": "ITERATION"}
        if token:
            body["iterationNextToken"] = token
        res = fetcher.post(URL, json_body=body, cache_hours=cache_hours)
        js = json.loads(res.text) if res.ok else {}
        yield res, js
        token = js.get("iterationNextToken")
        if not token or not js.get("notices"):
            return


def collect(con, fetcher, run_id, cfg, src):
    label, commodities = src.get("label", "TED"), src["commodities"]
    if src.get("control_query"):
        for res, js in search(fetcher, src["control_query"], max_pages=1):
            if not res.ok:
                db.log_source(con, run_id, label, URL, res.status, f"control search: {res.detail}")
                return []
            if not js.get("totalNoticeCount"):
                db.log_source(con, run_id, label, URL, "error", "the control search found nothing, so results cannot be trusted")
                return []
    index, saved, today = entity_index(con, cfg), set(), date.today().isoformat()
    for c in commodities:
        if not (c.get("ted_words") or c.get("cpv")):
            continue
        query, seen, kept, total = build_query(src["country_code"], str(src["since"]), c), 0, 0, 0
        for res, js in search(fetcher, query, max_pages=int(src.get("max_pages", 5))):
            if not res.ok:
                db.log_source(con, run_id, label, URL, res.status, f"{c['commodity']}: {res.detail}")
                break
            total = js.get("totalNoticeCount", 0)
            for n in js.get("notices") or []:
                seen += 1
                try:
                    row = parse_notice(n, commodities, country=src.get("country", ""), accessed=today)
                except (KeyError, TypeError, ValueError) as e:
                    db.log_source(con, run_id, label, NOTICE_PAGE.format(n.get("publication-number")), "parse_error", repr(e))
                    continue
                if row is None:
                    continue
                kept += 1
                if row["notice_id"] in saved:
                    continue
                saved.add(row["notice_id"])
                row["buyer_entity_id"] = match_id(index, row["buyer_name"], nip=row["buyer_nip"], country=row["country"])
                row["winner_entity_id"] = match_id(index, row["winner_name"], nip=row["winner_nip"]) if row["winner_name"] else ""
                store.save_tender(con, **row)
        else:
            db.log_source(con, run_id, label, URL, "ok", f"{c['commodity']}: {total} notices found, {seen} read, {kept} relevant"
                          + ("; more pages exist, raise max_pages" if seen < total else ""))
    return []
