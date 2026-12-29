"""News of the EIB and the EBRD, found through their sitemaps.

Their news pages build the list by script, so there is nothing to read there.
The sitemap lists every release. Its date is the last edit, not the publication,
so the year in the address is used. Only addresses whose words fit are opened."""
from __future__ import annotations

import re
from datetime import date

from bs4 import BeautifulSoup

from .. import db
from ..prefilter import fold, on_topic
from ..textextract import html_to_text, normalise
from .base import names_target_commodity, store_text

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def pick(xml: str, *, link_pattern: str, slug_words: list[str], min_year: int, limit: int) -> list[str]:
    """Newest first. `link_pattern` must have a group called `year`."""
    link = re.compile(link_pattern)
    words = [re.compile(rf"(?<![a-z0-9]){re.escape(fold(w)).replace(chr(92) + ' ', '-')}") for w in slug_words]
    found = []
    for url in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml):
        m = link.search(url)
        slug = fold(url.rstrip("/").rsplit("/", 1)[-1])
        if m and int(m.group("year")) >= min_year and any(w.search(slug) for w in words):
            found.append((int(m.group("year")), url.replace("&amp;", "&")))
    return [u for _, u in sorted(set(found), reverse=True)][:limit]


def published_on(html: str) -> str:
    """The date printed under the headline, or ''. Dates further down belong to other releases."""
    head = html.find("<h1")
    m = re.search(rf"\b(\d{{1,2}}) ({'|'.join(MONTHS)})[a-z]* (20\d\d)\b", html[head:head + 1500]) if head >= 0 else None
    return f"{m.group(3)}-{MONTHS.index(m.group(2)) + 1:02d}-{int(m.group(1)):02d}" if m else ""


def page_text(html: str, selector: str = "") -> tuple[str, str]:
    """(title, text). `selector` is for sites whose text is outside <main>."""
    title, text = html_to_text(html)
    if selector:
        parts = [e.get_text(" ", strip=True) for e in BeautifulSoup(html, "html.parser").select(selector)]
        text = normalise("\n\n".join(p for p in parts if p)) or text
    return title, text


def collect(con, fetcher, run_id, cfg, src):
    new_ids, min_year = [], date.today().year - int(src.get("years_back", 1))
    for s in src["sitemaps"]:
        res = fetcher.get(s["url"])
        if not res.ok:
            db.log_source(con, run_id, s["name"], s["url"], res.status, res.detail)
            continue
        urls = pick(res.text, link_pattern=s["link_pattern"], slug_words=src["slug_words"], min_year=min_year,
                    limit=int(src.get("max_items", 20)))
        kept = failed = 0
        for url in urls:
            if con.execute("SELECT 1 FROM documents WHERE url=?", (url,)).fetchone():
                continue
            page = fetcher.get(url)
            title, text = page_text(page.text, s.get("body_selector", "")) if page.ok else ("", "")
            if len(text) < 200:
                failed += 1
                db.log_source(con, run_id, s["name"], url, "parse_error" if page.ok else page.status, page.detail or "no text found on the page")
                continue
            if not (on_topic(title, cfg) or names_target_commodity(f"{title}\n{text}", cfg)):
                continue                               # about something else
            doc_id, is_new = store_text(con, run_id, url=url, source=s["name"], source_type="funding", lang="en", title=title, text=text,
                                        published=published_on(page.text), country=src.get("country", ""))
            if is_new:
                new_ids.append(doc_id)
                kept += 1
        db.log_source(con, run_id, s["name"], s["url"], res.status if urls else "no_items",
                      f"{len(urls)} releases fit by address, {kept} new ones kept" + (f", {failed} could not be read" if failed else ""))
    return new_ids
