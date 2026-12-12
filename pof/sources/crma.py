"""European Commission list of CRMA strategic projects. The page is stored as
one document; Poland-related passages feed the policy tab and the extractor."""
from __future__ import annotations

from .base import store_fetched


def collect(con, fetcher, run_id, cfg):
    new_ids = []
    for page in cfg["sources"]["crma_strategic_projects"]["pages"]:
        doc_id, is_new = store_fetched(con, fetcher, run_id, url=page["url"], source=page["name"],
                                       source_type="crma", lang="en", cfg=cfg)
        if doc_id and is_new:
            new_ids.append(doc_id)
    return new_ids
