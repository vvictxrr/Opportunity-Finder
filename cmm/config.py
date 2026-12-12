"""Configuration loading.

config.yaml holds the core, country-agnostic settings. Country packs in
config/countries/<pack>/pack.yaml add a country's language, keywords, sources,
watchlist, policy points, map view and briefing wording. load_config() merges
them into one dict; the rest of the code reads only that dict and never names a
country itself."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent

# Fallback names for country codes that have no pack. Used for labels only.
COUNTRY_NAMES = {
    "PL": "Poland", "AU": "Australia", "CA": "Canada", "US": "United States", "GB": "United Kingdom",
    "ZA": "South Africa", "BR": "Brazil", "KR": "South Korea", "MZ": "Mozambique", "TZ": "Tanzania",
    "MW": "Malawi", "AO": "Angola", "NA": "Namibia", "CD": "DR Congo", "KZ": "Kazakhstan", "ML": "Mali",
    "MG": "Madagascar", "SE": "Sweden", "ES": "Spain", "CZ": "Czechia", "DE": "Germany", "FI": "Finland",
    "NO": "Norway", "PT": "Portugal", "GL": "Greenland", "ZW": "Zimbabwe", "GH": "Ghana", "BW": "Botswana",
    "AR": "Argentina", "CL": "Chile", "PE": "Peru", "MX": "Mexico", "CN": "China", "JP": "Japan",
    "IN": "India", "ID": "Indonesia", "PH": "Philippines", "VN": "Vietnam", "TR": "Turkey", "GE": "Georgia",
    "UZ": "Uzbekistan", "MN": "Mongolia", "SA": "Saudi Arabia", "OM": "Oman", "UG": "Uganda", "RW": "Rwanda",
    "NG": "Nigeria", "MA": "Morocco", "EG": "Egypt", "FR": "France", "IT": "Italy", "AT": "Austria",
    "BE": "Belgium", "NL": "Netherlands", "IE": "Ireland", "SK": "Slovakia", "RS": "Serbia", "BA": "Bosnia and Herzegovina",
    "UA": "Ukraine", "KG": "Kyrgyzstan", "TJ": "Tajikistan", "NZ": "New Zealand", "PG": "Papua New Guinea",
}


def resolve(p: str) -> Path:
    path = Path(p)
    return path if path.is_absolute() else ROOT / path


def _load_packs(cfg: dict) -> dict:
    """Return {country code: pack dict} for the enabled packs."""
    base = resolve(cfg["paths"].get("countries_dir", "config/countries"))
    wanted = [p.lower() for p in cfg.get("packs") or []]
    packs = {}
    if not base.exists():
        return packs
    for d in sorted(base.iterdir()):
        f = d / "pack.yaml"
        if d.name.startswith(("_", ".")) or not f.exists():
            continue
        with open(f, encoding="utf-8") as fh:
            pack = yaml.safe_load(fh) or {}
        if wanted and d.name.lower() not in wanted and str(pack.get("code", "")).lower() not in wanted:
            continue
        if not wanted and not pack.get("enabled", True):
            continue
        pack["dir"] = str(d)
        pack["slug"] = d.name
        pack["code"] = str(pack.get("code", d.name)).upper()
        for src in pack.get("sources") or []:
            src.setdefault("country", pack["code"])
            src.setdefault("pack", d.name)
        packs[pack["code"]] = pack
    return packs


def merge_packs(cfg: dict) -> dict:
    """Derive the merged language settings (English core + every pack)."""
    packs = cfg["packs"]
    pf = cfg["prefilter"]
    pf["terms_by_lang"] = {"en": list(pf.get("terms_en", []))}
    rules = {k: list(v) for k, v in (cfg.get("rule_patterns_en") or {}).items()}
    topic = list(cfg.get("topic_terms_en") or [])
    comm_extra: dict[str, list[str]] = {}
    generic: list[str] = []
    currency: list[str] = []
    for code, pack in packs.items():
        lang = pack.get("language", "en")
        pf["terms_by_lang"].setdefault(lang, [])
        pf["terms_by_lang"][lang] += [t for t in pack.get("prefilter_terms") or [] if t not in pf["terms_by_lang"][lang]]
        for k, pats in (pack.get("rule_patterns") or {}).items():
            rules.setdefault(k, [])
            rules[k] += [p for p in pats if p not in rules[k]]
        topic += [t for t in pack.get("topic_terms") or [] if t not in topic]
        for name, terms in (pack.get("commodity_terms") or {}).items():
            comm_extra.setdefault(name, [])
            comm_extra[name] += terms
        generic += pack.get("generic_company_words") or []
        currency += pack.get("currency_words") or []
    cfg["rule_patterns"] = rules
    cfg["topic_terms"] = topic
    cfg["commodity_terms_extra"] = comm_extra
    cfg["generic_company_words"] = generic
    cfg["currency_words"] = currency
    cfg["country_terms"] = {code: p.get("country_terms") or [p.get("name", code)] for code, p in packs.items()}
    return cfg


@lru_cache(maxsize=4)
def load_config(path: str | None = None) -> dict:
    cfg_path = Path(path) if path else ROOT / "config.yaml"
    with open(cfg_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg["packs"] = _load_packs(cfg)
    return merge_packs(cfg)


def pack_for(cfg: dict, country: str) -> dict | None:
    """Find a pack by code, slug or name (case-insensitive)."""
    c = (country or "").strip().lower()
    for code, p in cfg["packs"].items():
        if c in (code.lower(), p.get("slug", "").lower(), p.get("name", "").lower()):
            return p
    return None


def country_name(cfg: dict, code: str) -> str:
    p = pack_for(cfg, code)
    if p:
        return p.get("name", code)
    return COUNTRY_NAMES.get((code or "").upper(), code or "Unknown")


def country_code(cfg: dict, country: str) -> str:
    """Accept a code, a pack slug or an English country name; return the code."""
    p = pack_for(cfg, country)
    if p:
        return p["code"]
    c = (country or "").strip()
    if c.upper() in COUNTRY_NAMES:
        return c.upper()
    for code, name in COUNTRY_NAMES.items():
        if name.lower() == c.lower():
            return code
    return c.upper()


def all_sources(cfg: dict) -> list[dict]:
    """Every configured source instance: global ones first, then each pack's."""
    out = [dict(s, scope="global") for s in cfg.get("global_sources") or []]
    for code, pack in cfg["packs"].items():
        out += [dict(s, scope=f"pack:{pack['slug']}") for s in pack.get("sources") or []]
    return out


def api_key() -> str | None:
    """Read the Anthropic key from the environment or a local .env file. Never hard-coded."""
    try:
        from dotenv import load_dotenv

        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    return key or None


NO_KEY_MESSAGE = (
    "No ANTHROPIC_API_KEY found, so AI extraction was skipped. Everything else ran.\n"
    "  To add the key: create a file named .env in the project folder containing\n"
    "      ANTHROPIC_API_KEY=sk-ant-...\n"
    "  (or set the ANTHROPIC_API_KEY environment variable), then run\n"
    "      python -m cmm.pipeline extract\n"
    "  to extract from the documents already cached, without fetching anything again."
)
