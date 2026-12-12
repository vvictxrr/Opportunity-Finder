"""TSX, TSX-V and CSE companies (Canada).

The exchanges do not publish a free announcements feed, so Canadian company
news is gathered two ways:
  1. each watchlist company listed on TSX, TSX-V or CSE that has a `news_url`
     (its own news-release page) is read, and up to `max_items_per_company`
     release links are followed;
  2. newswire documents (see newswires.py) tagged '(TSX-V: XXX)' and so on are
     counted here so the run log shows Canadian coverage.
Robots.txt, rate limits and block handling apply to every company site."""
from __future__ import annotations

import re

from .. import db
from .base import links_on_page, store_fetched

NEWS_LINK = re.compile(r"(news|release|press|announce)", re.IGNORECASE)


def collect(con, fetcher, run_id, cfg, src):
    from ..leads import load_watchlist

    exchanges = {e.upper() for e in src.get("exchanges", ["TSX", "TSX-V", "CSE"])}
    companies = [l for l in load_watchlist(cfg)
                 if l.get("news_url") and any(x.strip().upper() in exchanges for x in re.split(r"[;/,]", l.get("exchange", "")))]
    new_ids = []
    for lead in companies:
        res = fetcher.get(lead["news_url"])
        db.log_source(con, run_id, f"{lead['name']} news", lead["news_url"], res.status, res.detail)
        if not res.ok:
            continue
        taken = 0
        for href, text in links_on_page(res.text, lead["news_url"]):
            if taken >= int(src.get("max_items_per_company", 5)):
                break
            if len(text) < 25 or not NEWS_LINK.search(href) or href.rstrip("/") == lead["news_url"].rstrip("/"):
                continue
            taken += 1
            doc_id, is_new = store_fetched(con, fetcher, run_id, url=href, source=f"{lead['name']} news",
                                           source_type="company_news", lang="en", title=text, cfg=cfg,
                                           exchange=lead.get("exchange", "").split(";")[0].strip(),
                                           ticker=lead.get("ticker", "").split(";")[0].strip())
            if doc_id and is_new:
                new_ids.append(doc_id)
    tagged = con.execute("SELECT COUNT(*) FROM documents WHERE exchange IN ('TSX','TSX-V','CSE')").fetchone()[0]
    db.log_source(con, run_id, src.get("label", "Canada"), "", "ok" if companies else "no_items",
                  f"{len(companies)} company news pages tried; {tagged} stored documents tagged TSX/TSX-V/CSE"
                  + ("" if companies else ". Add news_url to TSX/TSX-V/CSE companies in the watchlist to scan them."))
    return new_ids
