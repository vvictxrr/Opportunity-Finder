"""BZP (e-Zamowienia): Polish public tenders below the EU threshold, through the
official open service. Free, no login. EU-level notices are in TED instead.

Its habits, all tested: `PageNumber` is ignored, so pages are followed with
SearchAfter; a CPV code matches digits anywhere, so results are filtered again
here; more than 30 requests a minute gives HTTP 403, so the usual 5 seconds
between requests must not be shortened. Each notice carries its full page with
contact details, which are removed before anything is saved."""
from __future__ import annotations

import html
import json
import re
from datetime import date, timedelta

from .. import db, store
from ..quantities import parse_quantities
from .base import entity_index, match_id, strip_contacts
from .tender_common import add_period, commodities_for, quantity

URL = "https://ezamowienia.gov.pl/mo-board/api/v1/notice"
NOTICE_PAGE = "https://ezamowienia.gov.pl/mp-client/search/list/{}"
TYPES = ("ContractNotice", "TenderResultNotice")
# The parts of the notice page we need. Everything else, addresses included, is dropped.
KEEP = re.compile(r"^(?:4\.3|4\.5\.1|4\.5\.5|4\.1\.8|4\.2\.2|4\.2\.10|6\.1|6\.4|8\.1|8\.2|8\.3)\.?\)")


def sections(page: str) -> list[str]:
    """'8.1.) Data zawarcia umowy: 2026-12-14' and so on, one per numbered line."""
    page = re.sub(r"<(style|script)\b.*?</\1>", " ", page, flags=re.S | re.I)
    text = html.unescape(re.sub(r"<[^>]+>", " ", page)).replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text)
    return [p.strip() for p in re.split(r"\s(?=\d{1,2}\.\d{1,2}(?:\.\d{1,2})?\.?\)\s)|\s(?=SEKCJA [IVX]+\b)", text)]


def clean(content: bytes) -> bytes:
    """Replace each notice's page with the few lines we use, without contacts."""
    try:
        data = json.loads(content)
    except ValueError:
        return content
    for n in data if isinstance(data, list) else []:
        n["keptSections"] = [strip_contacts(s)[:3000] for s in sections(n.pop("htmlBody", "") or "") if KEEP.match(s)]
    return json.dumps(data, ensure_ascii=False).encode()


def _values(kept: list[str], number: str) -> list[str]:
    """What follows the colon in every section with this number. Descriptions have no colon."""
    out = []
    for s in kept:
        if re.match(re.escape(number) + r"\.?\)", s):
            body = re.sub(r"\d{4}-\d\d-\d\d Biuletyn Zamówień Publicznych.*", "", s.split(")", 1)[1], flags=re.S)     # page footer
            out.append((body.split(":", 1)[1] if ":" in body[:200] else body).strip())
    return out


def _money(texts: list[str]) -> tuple[float | None, str]:
    """Sum over the parts of a tender; None if any amount is unclear or the currencies differ."""
    amounts = [q for t in texts for q in parse_quantities(t, "pl")[:1]]
    currencies = {q.currency for q in amounts}
    if not amounts or len(amounts) != len(texts) or len(currencies) != 1 or any(q.value is None for q in amounts):
        return None, ""
    return round(sum(q.value for q in amounts), 2), currencies.pop()


def _nip(s) -> str:
    from ..entities import valid_nip

    d = re.sub(r"\D", "", str(s or ""))
    return d if valid_nip(d) else ""


def parse_notice(n: dict, commodities: list[dict], *, accessed: str) -> dict | None:
    kept = n.get("keptSections") or []
    title = re.sub(r"\s+", " ", n.get("orderObject") or "").strip()
    desc = "\n".join(re.sub(r"^[\d.]+\)\s*", "", s) for s in kept if re.match(r"4\.(?:5\.1|2\.2|2\.10)", s))
    found = commodities_for(title, desc, commodities)
    if not found:
        return None
    words, tonnes = quantity(title, [], desc)
    estimated, cur1 = _money(_values(kept, "4.3") or _values(kept, "4.1.8"))
    award, cur2 = _money(_values(kept, "8.2"))
    signed = sorted(m.group(0) for t in _values(kept, "8.1") if (m := re.search(r"\d{4}-\d\d-\d\d", t)))
    spans = [re.findall(r"\d{4}-\d\d-\d\d", t) for t in _values(kept, "8.3")]
    starts, ends = sorted(s[0] for s in spans if len(s) == 2), sorted(s[1] for s in spans if len(s) == 2)
    end, basis = (ends[-1], "stated") if ends else ("", "")
    months = {m.group(1) for t in _values(kept, "8.3") if (m := re.fullmatch(r"(\d{1,3}) miesi\w+", t))}
    if not end and signed and len(months) == 1:
        end, basis = add_period(signed[-1], int(months.pop()), "MONTH"), "worked out: signing date plus the stated period"
    bids = [t for t in _values(kept, "6.1") if t.isdigit()]
    winners = [c for c in n.get("contractors") or [] if c.get("contractorName")]
    raw = {"other_commodities": found[1:], "signed": signed, "result": n.get("procedureResult"), "bids_per_part": bids,
           "contract_end_basis": basis}
    return {"source": "bzp", "notice_id": n["noticeNumber"], "notice_type": n["noticeType"], "title": title,
            "buyer_name": n.get("organizationName") or "", "buyer_nip": _nip(n.get("organizationNationalId")), "country": "PL",
            "cpv_codes": re.findall(r"\b(\d{8})-\d\b", n.get("cpvCode") or ""), "commodity": found[0],
            "quantity_text": words, "quantity_t": tonnes, "estimated_value": estimated, "award_value": award,
            "currency": cur2 or cur1, "bids_received": int(bids[0]) if len(bids) == 1 else None,
            "winner_name": "; ".join(dict.fromkeys(c["contractorName"].strip() for c in winners)),
            "winner_nip": _nip(winners[0].get("contractorNationalId")) if len(winners) == 1 else "",
            "published_date": (n.get("publicationDate") or "")[:10], "deadline": (n.get("submittingOffersDate") or "")[:10],
            "contract_start": starts[0] if starts else signed[0] if signed else "", "contract_end": end,
            "source_url": NOTICE_PAGE.format(n["tenderId"]) if n.get("tenderId") else URL, "accessed_date": accessed,
            "raw_json": json.dumps({k: v for k, v in raw.items() if v}, ensure_ascii=False)}


def collect(con, fetcher, run_id, cfg, src):
    label, commodities, size = src.get("label", "BZP"), src["commodities"], int(src.get("page_size", 25))
    index, today = entity_index(con, cfg), date.today()
    since = src.get("since") or (today - timedelta(days=int(src.get("lookback_days", 365)))).isoformat()
    for cpv in src["cpv"]:
        for kind in src.get("notice_types") or TYPES:
            after, seen, kept, exact = "", 0, 0, 0
            for page in range(int(src.get("max_pages", 8))):
                url = (f"{URL}?NoticeType={kind}&PublicationDateFrom={since}T00:00:00&PublicationDateTo={today}T23:59:59"
                       f"&CpvCode={cpv}&PageSize={size}" + (f"&SearchAfter={after}" if after else ""))
                res = fetcher.get(url, clean=clean)
                if not res.ok:
                    db.log_source(con, run_id, label, url, res.status, res.detail
                                  + (" (403 here means more than 30 requests a minute)" if res.http_status == 403 else ""))
                    break
                try:
                    notices = json.loads(res.text)
                    for n in notices:
                        seen += 1
                        if not re.search(rf"\b{cpv}-\d", n.get("cpvCode") or ""):
                            continue
                        exact += 1
                        row = parse_notice(n, commodities, accessed=today.isoformat())
                        if row is None:
                            continue
                        kept += 1
                        row["buyer_entity_id"] = match_id(index, row["buyer_name"], nip=row["buyer_nip"], country="PL")
                        row["winner_entity_id"] = match_id(index, row["winner_name"], nip=row["winner_nip"]) if row["winner_name"] else ""
                        store.save_tender(con, **row)
                except (ValueError, KeyError, TypeError) as e:
                    db.log_source(con, run_id, label, url, "parse_error", repr(e))
                    break
                after = notices[-1].get("objectId", "") if notices else ""
                if len(notices) < size or not after:
                    db.log_source(con, run_id, label, url, "ok", f"{kind} {cpv}: {seen} read, {exact} with this code, {kept} relevant")
                    break
            else:
                db.log_source(con, run_id, label, URL, "ok",
                              f"{kind} {cpv}: {seen} read, {kept} relevant; stopped at max_pages, older notices not read")
    return []
