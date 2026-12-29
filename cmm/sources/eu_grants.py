"""EU grants paid to Polish projects, 2021-2027: dataset 13939 on dane.gov.pl.

An open list (CC0) of every project, published each quarter as one Excel file of
about 41 MB. It is streamed to disk and read row by row; only projects about
metals, mining waste, battery recycling and similar are kept. The list has no
tax numbers, so beneficiaries are matched by name. Sole traders are skipped:
they are private people."""
from __future__ import annotations

import json
import re
from datetime import date, datetime

from .. import db
from ..entities import split_legal_form
from ..prefilter import fold
from .base import entity_index, match_id, register_claim, store_text

LIST_URL = "https://api.dane.gov.pl/1.4/datasets/{dataset}/resources?per_page=10&sort=-data_date"
DATASET_PAGE = "https://dane.gov.pl/pl/dataset/{dataset}"
# Column headers are "Polish/ English"; the English half is used.
COLUMNS = {"title": "project name", "summary": "project summary", "contract": "contract number", "beneficiary": "beneficiary name",
           "programme": "programme", "value": "total project value", "grant": "eu co-financing (pln)", "place": "project location",
           "start": "project start date", "end": "project end date"}
PUBLIC = re.compile(r"gmin|miast|powiat|wojewodztw|uniwersytet|politechnik|akademi|instytut|siec badawcz|centrum|fundacj|stowarzyszen|"
                    r"agencj|zwiaz|urzad|szkol|szpital|\bs\.? ?a\.?$|spolk|spolka|sp\.|gmbh|ltd|s\.c\.|konsorcj")


def newest_file(js: dict) -> dict | None:
    files = [r for r in js.get("data") or [] if (r.get("attributes") or {}).get("format") == "xlsx" and r["attributes"].get("file_url")]
    return max(files, key=lambda r: r["attributes"].get("data_date") or "")["attributes"] if files else None


def header_map(header: list) -> dict[str, int]:
    """{our name: column number}. Raises if a needed column is gone."""
    english = [re.sub(r"\s+", " ", str(h or "").split("/")[-1]).strip().lower() for h in header]      # has no-break spaces
    out = {}
    for name, want in COLUMNS.items():
        hit = [i for i, h in enumerate(english) if h.startswith(want)]
        if not hit:
            raise ValueError(f"the list no longer has a column '{want}'")
        out[name] = hit[0]
    return out


def _day(v) -> str:
    return v.date().isoformat() if isinstance(v, datetime) else str(v or "")[:10]


def _money(v) -> float | None:
    try:
        return round(float(str(v).replace(" ", "").replace(",", ".")), 2) if v not in (None, "") else None
    except ValueError:
        return None


def is_organisation(name: str) -> bool:
    """True for companies and public bodies. A name with neither is probably a sole trader."""
    return bool(split_legal_form(name)[1] or PUBLIC.search(fold(name)))


def relevant(rows, patterns: list[str], exclude: str = ""):
    """Yield the rows (dicts) that fit. `rows` is any iterator of value tuples,
    starting at the title line of the sheet."""
    find = [re.compile(p) for p in patterns]
    drop = re.compile(exclude) if exclude else None
    where = None
    for raw in rows:
        if where is None:
            if sum(1 for v in raw if v) >= len(COLUMNS):
                where = header_map(list(raw))
            continue
        r = {k: raw[i] if i < len(raw) else None for k, i in where.items()}
        text = fold(f"{r['title'] or ''}\n{r['summary'] or ''}")
        if drop:
            text = drop.sub(" ", text)
        hits = [p.pattern for p in find if p.search(text)]
        if hits and r["beneficiary"] and is_organisation(str(r["beneficiary"])):
            yield {**{k: str(v or "").strip() for k, v in r.items() if k not in ("value", "grant", "start", "end")},
                   "value": _money(r["value"]), "grant": _money(r["grant"]), "start": _day(r["start"]), "end": _day(r["end"]), "hits": hits}
    if where is None:
        raise ValueError("no header line found in the list")


def as_text(r: dict) -> str:
    def pln(v):
        return f"{v:,.2f}".replace(",", " ").replace(".", ",") + " zł" if v is not None else "nie podano"
    return (f"{r['title']}\n\nBeneficjent: {r['beneficiary']}.\n\nNumer umowy: {r['contract']}. Program: {r['programme']}."
            f"\n\nWartość projektu: {pln(r['value'])}. Dofinansowanie z UE: {pln(r['grant'])}."
            f"\n\nOkres realizacji: od {r['start']} do {r['end']}. Miejsce: {r['place']}.\n\n{r['summary']}")


def collect(con, fetcher, run_id, cfg, src):
    from openpyxl import load_workbook

    label, dataset, today = src.get("label", "EU grants"), src.get("dataset", 13939), date.today().isoformat()
    url = LIST_URL.format(dataset=dataset)
    res = fetcher.get(url)
    if not res.ok:
        db.log_source(con, run_id, label, url, res.status, res.detail)
        return []
    info = newest_file(json.loads(res.text))
    if not info:
        db.log_source(con, run_id, label, url, "parse_error", "no Excel file in the dataset")
        return []
    # The address holds the date, so a file already on disk never needs fetching again.
    res = fetcher.get(info["file_url"], to_file=True, max_mb=float(src.get("max_mb", 80)), cache_hours=24 * 365)
    if not res.ok:
        db.log_source(con, run_id, label, info["file_url"], res.status, res.detail)
        return []
    index, new_ids, kept, matched = entity_index(con, cfg), [], 0, 0
    page = DATASET_PAGE.format(dataset=dataset)
    with open(res.path, "rb") as fh:
        book = load_workbook(fh, read_only=True, data_only=True)
        try:
            for r in relevant(book.worksheets[0].iter_rows(values_only=True), src["project_words"], src.get("exclude_words", "")):
                kept += 1
                link = f"{page}#{r['contract']}"
                doc_id, is_new = store_text(con, run_id, url=link, source=label, source_type="grant", lang="pl", title=r["title"][:300],
                                            text=as_text(r), published="", country=src.get("country", ""))
                if is_new:
                    new_ids.append(doc_id)
                eid = match_id(index, r["beneficiary"], country=src.get("country", ""))
                if eid and r["grant"]:
                    matched += 1
                    register_claim(con, entity_id=eid, field="grant_received", quote=r["title"], quote_lang="pl", document_id=doc_id,
                                   statement=f"{r['beneficiary']} has an EU grant of PLN {r['grant']:,.0f} for a project worth PLN "
                                             f"{r['value'] or 0:,.0f} (contract {r['contract']}, {r['start']} to {r['end']}).",
                                   value_text=f"{r['grant']:.2f} PLN", value_num=r["grant"], value_currency="PLN",
                                   name_as_written=r["beneficiary"], event_date=r["start"], date_text=r["start"],
                                   source_name="List of EU-funded projects 2021-2027 (dane.gov.pl)", source_url=info["file_url"],
                                   accessed=today, published_date=info.get("data_date") or "",
                                   event_key=f"{eid}|grant_received|{r['contract']}")
        except (ValueError, KeyError) as e:
            db.log_source(con, run_id, label, info["file_url"], "parse_error", repr(e))
            return new_ids
        finally:
            book.close()
    db.log_source(con, run_id, label, info["file_url"], res.status if kept else "no_items",
                  f"list of {info.get('data_date')}: {kept} relevant projects kept, {matched} belong to companies we follow")
    return new_ids
