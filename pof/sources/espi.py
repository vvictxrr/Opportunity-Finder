"""ESPI/EBI current reports for GPW and NewConnect companies, read from public
listing pages. Selectors are deliberately generic (link pattern in config)
because listing layouts change; failures are logged, never worked around."""
from __future__ import annotations

import re

from .. import db
from .base import links_on_page, store_fetched


def collect(con, fetcher, run_id, cfg):
    sc = cfg["sources"]["espi_ebi"]
    pattern = re.compile(sc["link_pattern"], re.IGNORECASE)
    limit = int(sc["max_reports_per_run"])
    new_ids, followed = [], 0
    for page in sc["listing_pages"]:
        res = fetcher.get(page["url"])
        db.log_source(con, run_id, page["name"], page["url"], res.status, res.detail)
        if not res.ok:
            continue
        for href, text in links_on_page(res.text, page["url"]):
            if followed >= limit:
                break
            if not (pattern.search(href) or pattern.search(text)):
                continue
            followed += 1
            doc_id, is_new = store_fetched(con, fetcher, run_id, url=href, source=page["name"],
                                           source_type="espi", lang="pl", title=text or None, cfg=cfg)
            if doc_id and is_new:
                new_ids.append(doc_id)
    return new_ids
