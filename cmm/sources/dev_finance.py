"""Development bank and export credit agency funding news (EBRD, EIB, US DFC,
US EXIM, Export Development Canada, UK Export Finance). Press pages are read
for on-topic links; feeds use the same topic gate on their headlines."""
from __future__ import annotations

from .base import collect_feeds, collect_topic_pages


def collect(con, fetcher, run_id, cfg, src):
    ids = collect_topic_pages(con, fetcher, run_id, cfg, src.get("pages") or [],
                              limit_per_page=src.get("max_items_per_page", 25), source_type="funding")
    ids += collect_feeds(con, fetcher, run_id, cfg, src.get("feeds") or [], source_type="funding",
                         headline_gate="topic")
    return ids
