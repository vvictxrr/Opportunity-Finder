"""Keyword pre-filter. English terms are the default; each country pack adds
its own language's terms. Cheap, deterministic, run before anything is sent to
the AI."""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from .config import load_config


def fold(s: str) -> str:
    """Lower-case and strip diacritics so 'hałda' also matches 'halda'."""
    s = s.lower().replace("ł", "l")
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


@lru_cache(maxsize=4096)
def _pattern(term: str) -> re.Pattern:
    t = re.escape(fold(term)).replace(r"\ ", r"\s+")
    # word-start boundary; allow inflection at the end of single words
    return re.compile(rf"(?<![a-z0-9]){t}", re.IGNORECASE)


def all_terms(cfg: dict) -> list[str]:
    pf = cfg["prefilter"]
    by_lang = pf.get("terms_by_lang") or {"en": pf.get("terms_en", [])}
    out = list(by_lang.get("en", []))
    for lang, terms in by_lang.items():
        if lang != "en":
            out += terms
    return out


def keyword_hits(text: str, cfg: dict | None = None) -> list[str]:
    cfg = cfg or load_config()
    folded = fold(text)
    hits = [term for term in all_terms(cfg) if _pattern(term).search(folded)]
    # de-duplicate inflected variants of the same stem
    seen, out = set(), []
    for h in hits:
        k = fold(h)[:6]
        if k not in seen:
            seen.add(k)
            out.append(h)
    return out


def select_hits(text: str, cfg: dict | None = None) -> list[str]:
    """Phrases matched by the packs' select_patterns. They only choose documents
    worth reading. They say nothing about who did what, so they are never evidence."""
    cfg = cfg or load_config()
    out = []
    for patterns in (cfg.get("select_patterns") or {}).values():
        for p in patterns:
            m = _select_re(p).search(text)
            if m and m.group(0).lower() not in out:
                out.append(m.group(0).lower())
    return out


@lru_cache(maxsize=4096)
def _select_re(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.IGNORECASE)


def passes(text: str, cfg: dict | None = None) -> tuple[bool, list[str]]:
    cfg = cfg or load_config()
    hits = keyword_hits(text, cfg)
    stems = {fold(h)[:6] for h in hits}
    hits += [h for h in select_hits(text, cfg) if fold(h)[:6] not in stems]
    return len(hits) >= int(cfg["prefilter"]["min_hits"]), hits


def mentions_country(text: str, terms: list[str]) -> bool:
    f = fold(text)
    return any(fold(t) in f for t in terms)


def countries_mentioned(text: str, cfg: dict | None = None) -> list[str]:
    """Pack country codes whose country terms appear in the text."""
    cfg = cfg or load_config()
    return [code for code, terms in cfg["country_terms"].items() if mentions_country(text, terms)]


def mentions_poland(text: str, cfg: dict | None = None) -> bool:
    """Kept for compatibility: true if the Poland pack's terms appear."""
    cfg = cfg or load_config()
    return mentions_country(text, cfg["country_terms"].get("PL", ["Poland"]))


def on_topic(text: str, cfg: dict | None = None) -> bool:
    cfg = cfg or load_config()
    f = fold(text)
    return any(fold(t) in f for t in cfg["topic_terms"])
