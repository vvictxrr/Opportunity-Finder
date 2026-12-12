"""Keyword pre-filter (Polish + English). Cheap, deterministic, run before
anything is sent to the AI."""
from __future__ import annotations

import re
import unicodedata

from .config import load_config


def fold(s: str) -> str:
    """Lower-case and strip diacritics so 'hałda' also matches 'halda'."""
    s = s.lower().replace("ł", "l")
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def _pattern(term: str) -> re.Pattern:
    t = re.escape(fold(term)).replace(r"\ ", r"\s+")
    # word-start boundary; allow Polish inflection at the end of single words
    return re.compile(rf"(?<![a-z0-9]){t}", re.IGNORECASE)


def keyword_hits(text: str, cfg: dict | None = None) -> list[str]:
    cfg = cfg or load_config()
    pf = cfg["prefilter"]
    folded = fold(text)
    hits = []
    for term in pf["terms_pl"] + pf["terms_en"]:
        if _pattern(term).search(folded):
            hits.append(term)
    # de-duplicate inflected variants of the same stem
    seen, out = set(), []
    for h in hits:
        k = fold(h)[:6]
        if k not in seen:
            seen.add(k)
            out.append(h)
    return out


def passes(text: str, cfg: dict | None = None) -> tuple[bool, list[str]]:
    cfg = cfg or load_config()
    hits = keyword_hits(text, cfg)
    return len(hits) >= int(cfg["prefilter"]["min_hits"]), hits


def mentions_poland(text: str, cfg: dict | None = None) -> bool:
    cfg = cfg or load_config()
    f = fold(text)
    return any(fold(t) in f for t in cfg["poland_terms"])
