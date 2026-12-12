"""Polish and EU grant / funding announcements (NFOŚiGW, ministries, EBRD,
EIB). Only items whose link text passes the metals/recycling/mining filter are
fetched."""
from __future__ import annotations

from .. import db
from ..prefilter import fold
from .base import links_on_page, store_fetched

TOPIC_TERMS = ["recykl", "recycl", "metal", "surowc", "raw material", "mining", "gornic",
               "kopalni", "huta", "hutni", "smelter", "bateri", "battery", "batteries", "lithium", "miedz", "copper",
               "odpad", "waste", "critical", "krytyczn", "rare earth", "ziem rzadkich"]


def _on_topic(text: str) -> bool:
    f = fold(text)
    return any(t in f for t in TOPIC_TERMS)


def collect(con, fetcher, run_id, cfg):
    sc = cfg["sources"]["grants_and_funding"]
    new_ids = []
    for page in sc["pages"]:
        res = fetcher.get(page["url"])
        db.log_source(con, run_id, page["name"], page["url"], res.status, res.detail)
        if not res.ok:
            continue
        taken = 0
        for href, text in links_on_page(res.text, page["url"]):
            if taken >= int(sc["max_items_per_page"]):
                break
            if len(text) < 25 or not _on_topic(text):
                continue
            taken += 1
            doc_id, is_new = store_fetched(con, fetcher, run_id, url=href, source=page["name"],
                                           source_type="grant", lang=page.get("lang", "pl"),
                                           title=text, cfg=cfg)
            if doc_id and is_new:
                new_ids.append(doc_id)
    return new_ids
