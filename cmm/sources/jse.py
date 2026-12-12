"""JSE SENS announcements (South Africa). Reads the public SENS page and
follows announcement links. If the JSE refuses automated access (it did when
this module was written: HTTP 403 challenge, and its robots.txt bars AI
agents), the refusal is logged and the source skipped."""
from __future__ import annotations

from .base import collect_listing


def collect(con, fetcher, run_id, cfg, src):
    return collect_listing(con, fetcher, run_id, cfg, src["pages"], link_pattern=src["link_pattern"],
                           limit=int(src.get("max_items_per_run", 30)), source_type="filing", lang="en")
