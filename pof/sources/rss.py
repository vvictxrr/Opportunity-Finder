"""RSS sources: Polish business news and international mining/recycling news.
International feeds are filtered to items that mention Poland."""
from __future__ import annotations

import feedparser

from .. import db
from ..prefilter import mentions_poland, passes
from .base import store_fetched


def collect_feed_list(con, fetcher, run_id, feeds, *, source_type, require_poland, cfg):
    max_items = int(cfg["http"]["max_items_per_feed"])
    new_ids = []
    for feed in feeds:
        res = fetcher.get(feed["url"])
        db.log_source(con, run_id, feed["name"], feed["url"], res.status, res.detail)
        if not res.ok:
            continue
        parsed = feedparser.parse(res.content)
        if parsed.bozo and not parsed.entries:
            db.log_source(con, run_id, feed["name"], feed["url"], "parse_error", "not a valid feed")
            continue
        for entry in parsed.entries[:max_items]:
            link = entry.get("link")
            if not link:
                continue
            blurb = f"{entry.get('title', '')} {entry.get('summary', '')}"
            if require_poland and not mentions_poland(blurb, cfg):
                continue
            # Cheap check on the headline+summary before fetching the article.
            ok, _ = passes(blurb, {**cfg, "prefilter": {**cfg["prefilter"], "min_hits": 1}})
            if not ok:
                continue
            doc_id, is_new = store_fetched(
                con, fetcher, run_id, url=link, source=feed["name"], source_type=source_type,
                lang=feed.get("lang", "pl"), title=entry.get("title"),
                published=entry.get("published", ""), require_poland=require_poland, cfg=cfg)
            if doc_id and is_new:
                new_ids.append(doc_id)
    return new_ids


def collect_polish_news(con, fetcher, run_id, cfg):
    return collect_feed_list(con, fetcher, run_id, cfg["sources"]["polish_news_rss"],
                             source_type="news_pl", require_poland=False, cfg=cfg)


def collect_international(con, fetcher, run_id, cfg):
    return collect_feed_list(con, fetcher, run_id, cfg["sources"]["international_mining_rss"],
                             source_type="news_intl", require_poland=True, cfg=cfg)
