"""International mining and recycling news (Mining.com, Mining Weekly,
MiningNews.net, Recycling Today). Worldwide: not filtered to any country."""
from __future__ import annotations

from .base import collect_feeds


def collect(con, fetcher, run_id, cfg, src):
    return collect_feeds(con, fetcher, run_id, cfg, src["feeds"], source_type="news_intl",
                         headline_gate="commodity")
