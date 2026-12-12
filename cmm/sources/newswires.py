"""Newswires (Newsfile, GlobeNewswire, Business Wire, PR Newswire), using their
mining and metals feeds. Only items whose headline passes the keyword filter
are fetched. Exchange and ticker tags such as '(TSX-V: ABC)' are recorded on
each document, which is how TSX, TSX-V and CSE news is picked out."""
from __future__ import annotations

from .base import collect_feeds


def collect(con, fetcher, run_id, cfg, src):
    return collect_feeds(con, fetcher, run_id, cfg, src["feeds"], source_type="newswire",
                         headline_gate="commodity")
