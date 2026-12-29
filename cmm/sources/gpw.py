"""Company reports (ESPI/EBI) from the GPW and NewConnect websites.

INTERNAL USE. The sites allow automated reading (robots.txt) but say nothing
about reuse, and each report carries a PAP copyright notice. So the text stays
in the database, which is not in git. Show only short quotes with the link, and
never the share price that the list prints beside each report.

Companies are looked up by ISIN: the search misses some reports by name and
does not look inside titles. Titles are therefore checked here. The newest days
of the whole market are read as well, to find companies not on our list."""
from __future__ import annotations

import re
from datetime import date, timedelta
from urllib.parse import parse_qs, urljoin, urlparse

from bs4 import BeautifulSoup

from .. import db
from ..prefilter import fold
from ..textextract import normalise
from .base import entity_index, names_target_commodity, store_text, strip_contacts

MARKETS = {"gpw": ("https://www.gpw.pl/", "komunikaty", "GPW"), "newconnect": ("https://newconnect.pl/", "spolki-komunikaty-spolek", "NewConnect")}
PAGE = 50
# Parts of the report form that hold contacts, signatures and form codes.
DROP_SHEETS = ("INFORMACJE O PODMIOCIE", "PODPISY OSÓB", "METADANE ESAP")


def form(page: str, *, search: str = "", day: str = "", offset: int = 0) -> list[tuple[str, str]]:
    """The search form. All boxes must be sent: without the report types the reply can be empty."""
    return ([("action", "GPWEspiReportUnion"), ("start", "ajaxSearch"), ("page", page), ("format", "html"), ("lang", "PL"),
             ("letter", ""), ("offset", str(offset)), ("limit", str(PAGE))]
            + [("categoryRaports[]", c) for c in ("ESPI", "EBI")] + [("typeRaports[]", t) for t in ("RB", "P", "Q", "O", "R")]
            + [("search-xs", ""), ("searchText", search), ("date", day)])


def parse_list(html: str, base: str) -> list[dict]:
    """[{id, url, isin, company, title, published, time, kind, system, number}]. Prices are not read."""
    out = []
    for li in BeautifulSoup(html, "html.parser").find_all("li"):
        meta, link, title = li.find("span", class_="date"), li.find("a", href=True), li.find("p")
        if not (meta and link and title):
            continue
        parts = [x.strip() for x in meta.get_text(" ", strip=True).split("|")]
        stamp = re.match(r"(\d\d)-(\d\d)-(\d{4}) ([\d:]+)", parts[0])
        rid = parse_qs(urlparse(link["href"]).query).get("geru_id", [""])[0]
        name = re.match(r"(.*?)\s*\(([A-Z]{2}[A-Z0-9]{10})\)\s*$", link.get_text(" ", strip=True), re.S)
        if not (stamp and rid.isdigit() and name):
            continue
        out.append({"id": rid, "url": urljoin(base, f"komunikat?geru_id={rid}"), "company": re.sub(r"\s+", " ", name.group(1)),
                    "isin": name.group(2), "title": re.sub(r"\s+", " ", title.get_text(" ", strip=True)),
                    "published": f"{stamp.group(3)}-{stamp.group(2)}-{stamp.group(1)}", "time": stamp.group(4),
                    "kind": parts[1] if len(parts) > 1 else "", "system": parts[2] if len(parts) > 2 else "",
                    "number": parts[3] if len(parts) > 3 else ""})
    return out


def dedupe(items: list[dict]) -> list[dict]:
    """The same report can be listed twice under neighbouring ids."""
    seen, out = set(), []
    for i in items:
        key = (i["isin"], i["system"], i["number"], i["published"], fold(i["title"]))
        if key not in seen:
            seen.add(key)
            out.append(i)
    return out


def report_text(html: str) -> str:
    """The report's own text, without contacts, signatures, form codes and the PAP footer."""
    body = BeautifulSoup(html, "html.parser").select_one("div.report-data")
    if body is None:
        return ""
    for tag in body(["script", "style"]):
        tag.decompose()
    text = body.get_text("\n", strip=True)
    text = re.split(r"\nIdentyfikator raportu\n|\nSerwis Ekonomiczny\n", text)[0]
    parts = re.split(r"(?:^|\n)Nazwa arkusza:\n", text)
    if len(parts) > 1:
        text = "\n\n".join(p for p in parts[1:] if not p.upper().startswith(DROP_SHEETS)
                           and not (p.upper().startswith("MESSAGE") and len(p) < 120))
    text = re.split(r"\n(?:PODPISY OSÓB|INFORMACJE O PODMIOCIE)", text)[0]
    return normalise(strip_contacts(text))


def _wanted(title: str, stems: list[str]) -> bool:
    t = fold(title)
    return any(re.search(rf"(?<![a-z0-9]){re.escape(fold(s))}", t) for s in stems)


def _store(con, fetcher, run_id, cfg, src, item, market, label, *, need_commodity: bool) -> int | None:
    if con.execute("SELECT 1 FROM documents WHERE url=?", (item["url"],)).fetchone():
        return None                                    # a published report does not change
    res = fetcher.get(item["url"])
    if not res.ok:
        db.log_source(con, run_id, label, item["url"], res.status, res.detail)
        return None
    text = report_text(res.text)
    if len(text) < 80 and "report-data" in res.text:
        db.log_source(con, run_id, label, item["url"], "no_items", f"{item['title'][:80]}: the report is only an attached file; open the link")
        return None
    if len(text) < 80:
        db.log_source(con, run_id, label, item["url"], "parse_error", "no report text found on the page")
        return None
    if need_commodity and not names_target_commodity(f"{item['title']}\n{text}", cfg):
        return None
    head = f"{item['company']} ({item['isin']}). {item['system']} {item['number']}, {item['published']}.\n\n{item['title']}\n\n"
    doc_id, is_new = store_text(con, run_id, url=item["url"], source=f"{market} {item['system']}".strip(), source_type="filing",
                                lang=src.get("lang", "pl"), title=f"{item['company']}: {item['title']}", text=head + text,
                                published=item["published"], country=src.get("country", ""), exchange=market)
    return doc_id if is_new else None


def companies(con, src) -> list[dict]:
    """The source's own list, then listed companies from the pack's entities.yaml that are not on it."""
    out = list(src.get("companies") or [])
    have = {c["isin"] for c in out}
    for r in con.execute("SELECT l.isin, l.exchange, e.legal_name FROM entity_listings l JOIN entities e ON e.id=l.entity_id"
                         " WHERE l.isin<>'' AND e.country=? ORDER BY e.legal_name", (src.get("country", ""),)):
        if r["isin"] not in have and re.search(r"warsaw|gpw|newconnect", r["exchange"] or "", re.I):
            out.append({"name": r["legal_name"], "isin": r["isin"],
                        "market": "newconnect" if "newconnect" in r["exchange"].lower() else "gpw"})
    return out


def collect(con, fetcher, run_id, cfg, src):
    label, new_ids = src.get("label", "GPW reports"), []
    since = (date.today() - timedelta(days=int(src.get("lookback_days", 180)))).isoformat()
    entity_index(con, cfg)                             # loads entities.yaml first
    for c in companies(con, src):
        base, page, market = MARKETS[c.get("market", "gpw")]
        res = fetcher.post(base + "ajaxindex.php", form=form(page, search=c["isin"]))
        if not res.ok:
            db.log_source(con, run_id, label, base + "ajaxindex.php", res.status, f"{c['name']}: {res.detail}")
            continue
        items = [i for i in dedupe(parse_list(res.text, base)) if i["isin"] == c["isin"]]
        if not items:
            db.log_source(con, run_id, label, base + "ajaxindex.php", "no_items", f"{c['name']}: no report found for {c['isin']}")
            continue
        # Companies we follow: every titled report except formalities. Periodic reports have no title and are left out.
        chosen = [i for i in items if i["published"] >= since and i["title"] and not _wanted(i["title"], src.get("skip_title_words") or [])]
        chosen = chosen[:int(src.get("max_per_company", 12))]
        got = [d for i in chosen if (d := _store(con, fetcher, run_id, cfg, src, i, market, label, need_commodity=False))]
        new_ids += got
        db.log_source(con, run_id, label, base + "ajaxindex.php", res.status,
                      f"{c['name']}: {len(items)} reports listed, {len(chosen)} chosen, {len(got)} new")
    budget = int(src.get("max_market_reports", 15))
    for back in range(int(src.get("market_days", 2))):
        day = date.today() - timedelta(days=back)
        if day.weekday() >= 5:
            continue
        for key in src.get("market_lists") or ("gpw", "newconnect"):
            base, page, market = MARKETS[key]
            items = []
            for offset in range(0, 10 * PAGE, PAGE):
                res = fetcher.post(base + "ajaxindex.php", form=form(page, day=f"{day:%d-%m-%Y}", offset=offset), cache_hours=1)
                if not res.ok:
                    db.log_source(con, run_id, label, base + "ajaxindex.php", res.status, f"{market} {day}: {res.detail}")
                    break
                got = parse_list(res.text, base)
                items += got
                if len(got) < PAGE:
                    break
            items = [i for i in dedupe(items) if i["published"] == day.isoformat()]
            chosen = [i for i in items if _wanted(i["title"], src["market_title_words"])]
            kept = 0
            for i in chosen[:max(0, budget)]:
                budget -= 1
                if d := _store(con, fetcher, run_id, cfg, src, i, market, label, need_commodity=True):
                    new_ids.append(d)
                    kept += 1
            if res.ok:
                db.log_source(con, run_id, label, base + "ajaxindex.php", "ok",
                              f"{market} {day}: {len(items)} reports, {len(chosen)} titles fit, {kept} name one of our commodities")
    return new_ids
