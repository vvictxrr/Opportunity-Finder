"""Shared helpers for source modules."""
from __future__ import annotations

import hashlib
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import db
from ..textextract import html_to_text, pdf_to_text


def store_fetched(con, fetcher, run_id, *, url, source, source_type, lang, title=None, published=None,
                  require_poland=False, cfg=None):
    """Fetch a URL, extract text, store it. Returns (doc_id or None, is_new)."""
    from ..prefilter import mentions_poland

    res = fetcher.get(url)
    db.log_source(con, run_id, source, url, res.status, res.detail)
    if not res.ok:
        return None, False
    try:
        if "pdf" in res.content_type or url.lower().endswith(".pdf"):
            text, page_title = pdf_to_text(res.content), title or url
        else:
            page_title, text = html_to_text(res.text)
    except Exception as e:  # pragma: no cover - parser edge cases
        db.log_source(con, run_id, source, url, "parse_error", repr(e))
        return None, False
    if require_poland and not mentions_poland((title or "") + " " + text, cfg):
        return None, False
    sha = hashlib.sha256(text.encode()).hexdigest()
    return db.upsert_document(con, url=url, source=source, source_type=source_type,
                              title=title or page_title, published=published, lang=lang,
                              text=text, sha256=sha)


def links_on_page(html: str, base_url: str) -> list[tuple[str, str]]:
    soup = BeautifulSoup(html, "html.parser")
    out, seen = [], set()
    for a in soup.find_all("a", href=True):
        href = urljoin(base_url, a["href"]).split("#")[0]
        if href in seen or not href.startswith("http"):
            continue
        seen.add(href)
        out.append((href, a.get_text(" ", strip=True)))
    return out
