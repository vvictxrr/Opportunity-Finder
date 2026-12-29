"""Generic press/news-page source: only links whose text is on-topic (metals,
mining, recycling, critical minerals, in English or a pack's language) are
fetched. Used by packs for grant and funding pages."""
from __future__ import annotations

from .base import collect_topic_pages


def collect(con, fetcher, run_id, cfg, src):
    return collect_topic_pages(con, fetcher, run_id, cfg, src["pages"],
                               limit_per_page=src.get("max_items_per_page", 30),
                               source_type=src.get("source_type", "grant"), country=src.get("country", ""),
                               extra_words=src.get("topic_words") or ())
