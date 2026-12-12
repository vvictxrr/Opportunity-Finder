"""Shared helpers for source modules. Every fetch goes through PoliteFetcher
(robots.txt, AI-agent rules, rate limits, cache, block detection) and every
outcome is written to the source log."""
from __future__ import annotations

import hashlib
import re
from urllib.parse import urljoin

import feedparser
from bs4 import BeautifulSoup

from .. import db
from ..prefilter import mentions_country, on_topic, passes
from ..textextract import html_to_text, pdf_to_text

EXCHANGE_RE = re.compile(
    r"\b(TSX[- ]?V(?:enture)?|TSXV|TSX|CSE|ASX|AIM|LSE|JSE|NYSE American|NYSE|NASDAQ|Nasdaq|OTCQX|OTCQB|OTC)\s*[:\-]\s*"
    r"([A-Z][A-Z0-9.]{0,6})\b")

CANON = {"TSXV": "TSX-V", "TSX V": "TSX-V", "TSX-VENTURE": "TSX-V", "TSXVENTURE": "TSX-V", "NASDAQ": "Nasdaq"}


def exchange_tags(text: str) -> list[tuple[str, str]]:
    """(exchange, ticker) pairs written in the text, e.g. '(TSX-V: ABC)'."""
    out = []
    for ex, tk in EXCHANGE_RE.findall(text[:6000]):
        ex = CANON.get(ex.upper().replace("-", "").replace(" ", ""), CANON.get(ex.upper(), ex))
        if ex.upper().startswith("TSX") and "V" in ex.upper()[3:]:
            ex = "TSX-V"
        if (ex, tk) not in out:
            out.append((ex, tk))
    return out


def store_text(con, run_id, *, url, source, source_type, lang, title, text, published="", country="",
               exchange="", ticker=""):
    if not exchange:
        tags = exchange_tags(f"{title}\n{text}")
        if tags:
            exchange, ticker = tags[0]
    sha = hashlib.sha256(text.encode()).hexdigest()
    return db.upsert_document(con, url=url, source=source, source_type=source_type, title=title,
                              published=published, lang=lang, text=text, sha256=sha, country=country,
                              exchange=exchange, ticker=ticker)


def store_fetched(con, fetcher, run_id, *, url, source, source_type, lang, title=None, published=None,
                  require_terms=None, cfg=None, country="", exchange="", ticker=""):
    """Fetch a URL, extract text, store it. Returns (doc_id or None, is_new).
    With require_terms, the document is kept only if one of them appears."""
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
    if require_terms and not mentions_country((title or "") + " " + text, require_terms):
        return None, False
    return store_text(con, run_id, url=url, source=source, source_type=source_type, lang=lang,
                      title=title or page_title, text=text, published=published or "", country=country,
                      exchange=exchange, ticker=ticker)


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


def names_target_commodity(text: str, cfg: dict) -> bool:
    from ..extract_schema import commodity_supported
    sc = cfg["scoring"]["commodities"]
    names = {c for c in sc["financing"] + sc["trading"] if c not in ("industrial minerals",)}
    return any(commodity_supported(n, text, cfg) for n in names)


def collect_feeds(con, fetcher, run_id, cfg, feeds, *, source_type, require_terms=None, country="",
                  headline_gate="keywords"):
    """RSS/Atom feeds. Each item's headline+summary must pass a cheap gate
    (keywords, or topic words) before the article is fetched."""
    max_items = int(cfg["http"]["max_items_per_feed"])
    gate_cfg = {**cfg, "prefilter": {**cfg["prefilter"], "min_hits": 1}}
    new_ids = []
    for feed in feeds:
        res = fetcher.get(feed["url"])
        db.log_source(con, run_id, feed["name"], feed["url"], res.status, res.detail)
        if not res.ok:
            continue
        parsed = feedparser.parse(res.content)
        if parsed.bozo and not parsed.entries:
            db.log_source(con, run_id, feed["name"], feed["url"], "parse_error", "not a valid feed")
            continue
        kept = 0
        for entry in parsed.entries[:max_items]:
            link = entry.get("link")
            if not link:
                continue
            blurb = f"{entry.get('title', '')} {entry.get('summary', '')}"
            if require_terms and not mentions_country(blurb, require_terms):
                continue
            if headline_gate == "topic":
                ok = on_topic(blurb, cfg)
            elif headline_gate == "commodity":
                # Global wires carry every industry: the headline must name a
                # target commodity as well as pass the keyword filter.
                ok = passes(blurb, gate_cfg)[0] and names_target_commodity(blurb, cfg)
            else:
                ok = passes(blurb, gate_cfg)[0]
            if not ok:
                continue
            kept += 1
            doc_id, is_new = store_fetched(
                con, fetcher, run_id, url=link, source=feed["name"], source_type=source_type,
                lang=feed.get("lang", "en"), title=entry.get("title"), published=entry.get("published", ""),
                require_terms=require_terms, cfg=cfg, country=country)
            if doc_id and is_new:
                new_ids.append(doc_id)
        if kept == 0:
            db.log_source(con, run_id, feed["name"], feed["url"], "no_items",
                          f"{len(parsed.entries)} items in feed, none passed the headline filter")
    return new_ids


def collect_listing(con, fetcher, run_id, cfg, pages, *, link_pattern, limit, source_type, lang="en",
                    country="", empty_detail="no links matching the pattern were found on the page"):
    """Listing pages: follow links whose URL or text matches link_pattern."""
    pattern = re.compile(link_pattern, re.IGNORECASE)
    new_ids, followed = [], 0
    for page in pages:
        res = fetcher.get(page["url"])
        db.log_source(con, run_id, page["name"], page["url"], res.status, res.detail)
        if not res.ok:
            continue
        matched = 0
        for href, text in links_on_page(res.text, page["url"]):
            if followed >= limit:
                break
            if href.rstrip("/") == page["url"].rstrip("/") or not (pattern.search(href) or pattern.search(text)):
                continue
            followed += 1
            matched += 1
            doc_id, is_new = store_fetched(con, fetcher, run_id, url=href, source=page["name"],
                                           source_type=source_type, lang=page.get("lang", lang),
                                           title=text or None, cfg=cfg, country=country)
            if doc_id and is_new:
                new_ids.append(doc_id)
        if matched == 0:
            db.log_source(con, run_id, page["name"], page["url"], "no_items", empty_detail)
    return new_ids


def collect_topic_pages(con, fetcher, run_id, cfg, pages, *, limit_per_page, source_type, country=""):
    """News/press pages: follow links whose text is on-topic (metals, mining,
    recycling, critical minerals; English plus every pack's language)."""
    new_ids = []
    for page in pages:
        res = fetcher.get(page["url"])
        db.log_source(con, run_id, page["name"], page["url"], res.status, res.detail)
        if not res.ok:
            continue
        taken = 0
        for href, text in links_on_page(res.text, page["url"]):
            if taken >= int(limit_per_page):
                break
            if len(text) < 25 or not on_topic(text, cfg):
                continue
            taken += 1
            doc_id, is_new = store_fetched(con, fetcher, run_id, url=href, source=page["name"],
                                           source_type=source_type, lang=page.get("lang", "en"),
                                           title=text, cfg=cfg, country=country)
            if doc_id and is_new:
                new_ids.append(doc_id)
        if taken == 0:
            db.log_source(con, run_id, page["name"], page["url"], "no_items", "no on-topic links on the page")
    return new_ids
