"""Generic listing-page source: follow links matching `link_pattern` (used by
country packs, e.g. ESPI/EBI current reports for GPW and NewConnect).
Selectors stay generic because listing layouts change; failures are logged,
never worked around."""
from __future__ import annotations

from .base import collect_listing


def collect(con, fetcher, run_id, cfg, src):
    return collect_listing(con, fetcher, run_id, cfg, src["listing_pages"], link_pattern=src["link_pattern"],
                           limit=int(src.get("max_items_per_run", 30)), source_type=src.get("source_type", "filing"),
                           lang=src.get("lang", "en"), country=src.get("country", ""))
