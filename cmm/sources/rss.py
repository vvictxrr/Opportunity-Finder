"""Generic RSS/Atom source (used by country packs, e.g. Polish business news).
Set `require_country_terms: true` on the source to keep only items that name
the pack's country."""
from __future__ import annotations

from .base import collect_feeds


def collect(con, fetcher, run_id, cfg, src):
    terms = None
    if src.get("require_country_terms") and src.get("country"):
        terms = cfg["country_terms"].get(src["country"])
    return collect_feeds(con, fetcher, run_id, cfg, src["feeds"], source_type=src.get("source_type", "news"),
                         require_terms=terms, country=src.get("country", ""))
