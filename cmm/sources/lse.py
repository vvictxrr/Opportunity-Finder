"""London Stock Exchange / AIM regulatory news (RNS). Reads the public news
pages and follows announcement links. The LSE site renders announcements in
the browser, so the static page may hold none: that is logged as no_items. A
licensed RNS feed, or the companies' own sites (news_url in the watchlist, via
the canada-style company news reader), are the alternatives; nothing here
tries to get round the page design."""
from __future__ import annotations

from .base import collect_listing


def collect(con, fetcher, run_id, cfg, src):
    return collect_listing(con, fetcher, run_id, cfg, src["pages"], link_pattern=src["link_pattern"],
                           limit=int(src.get("max_items_per_run", 30)), source_type="filing", lang="en", country="",
                           empty_detail="no announcement links in the static page (they load client-side); "
                                        "RNS needs a licensed feed")
