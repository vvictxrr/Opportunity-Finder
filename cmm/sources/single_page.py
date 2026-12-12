"""Generic single-page source: store each listed page as one document (used by
the Poland pack for the EC list of CRMA strategic projects)."""
from __future__ import annotations

from .base import store_fetched


def collect(con, fetcher, run_id, cfg, src):
    new_ids = []
    for page in src["pages"]:
        doc_id, is_new = store_fetched(con, fetcher, run_id, url=page["url"], source=page["name"],
                                       source_type=src.get("source_type", "policy"), lang=src.get("lang", "en"),
                                       cfg=cfg, country=src.get("country", ""))
        if doc_id and is_new:
            new_ids.append(doc_id)
    return new_ids
