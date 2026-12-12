"""The extraction schema shared by the AI extractor, the rule-based extractor
and the validator, plus the validator itself.

The validator is the accuracy gate. A signal is accepted only if it is true
AND carries a quote that appears verbatim (after whitespace/quote-mark
normalisation) in the source document. Companies must be named in the
document. Commodities must be supported by a term in the document. Anything
else is dropped and recorded in `rejected` so it can be audited."""
from __future__ import annotations

import re

from .prefilter import fold

SIGNALS = {
    "raising_capital": "Company is raising capital (share issue, bonds, loan, private placement)",
    "funding_gap": "A funding gap or unfunded capex is stated",
    "grant_received": "A grant or public subsidy was awarded (give amount if stated)",
    "seeking_offtake": "Company is seeking offtake buyers or a trading/marketing partner",
    "seeking_feedstock": "Company is seeking feedstock (scrap, black mass, concentrate, waste)",
    "seeking_investor": "Company is seeking a strategic investor or partner for equity",
    "buys_target_commodity": "Company buys chrome ore/chromite, manganese ore, ferroalloys, coal, vanadium, antimony or magnesium",
    "production_within_24m": "Production start is stated to be within 24 months of the document date",
    "feasibility_study_completed": "A pre-feasibility (PFS) or definitive/bankable feasibility study (DFS/BFS) has been completed",
    "offtake_signed": "An offtake agreement has already been signed (name the buyer in counterparty)",
    "existing_debt_or_prepayment": "The company already has debt, a prepayment, stream or royalty financing (name the lender in counterparty)",
}
# Signals whose `counterparty` field matters.
COUNTERPARTY_SIGNALS = ("offtake_signed", "existing_debt_or_prepayment", "grant_received", "raising_capital")

OPPORTUNITY_TYPES = ["financing", "offtake", "supply", "feedstock", "peer"]
OPPORTUNITY_LABELS = {
    "financing": "Financing target",
    "offtake": "Offtake opportunity",
    "supply": "Supply opportunity",
    "feedstock": "Feedstock/processing opportunity",
    "peer": "Peer/competitor",
}
STAGES = ["idea", "exploration", "pfs", "dfs", "planned", "construction", "operating", "unknown"]
STAGE_LABELS = {"idea": "idea", "exploration": "exploration", "pfs": "pre-feasibility (PFS)",
                "dfs": "definitive feasibility (DFS)", "planned": "planned", "construction": "construction",
                "operating": "operating", "unknown": "unknown"}
LISTINGS = ["listed", "private", "subsidiary", "state-owned", "unknown"]

# English commodity name -> English terms that support it in a source. Country
# packs add terms in their own language (pack.yaml -> commodity_terms).
COMMODITY_TERMS = {
    "lithium": ["lithium", "spodumene"],
    "graphite": ["graphite"],
    "manganese": ["manganese"],
    "nickel": ["nickel"],
    "cobalt": ["cobalt"],
    "titanium": ["titanium", "ilmenite", "rutile"],
    "vanadium": ["vanadium"],
    "tungsten": ["tungsten", "wolfram", "scheelite", "wolframite", "apt "],
    "molybdenum": ["molybdenum", "moly "],
    "niobium": ["niobium", "ferroniobium"],
    "magnesium": ["magnesium", "magnesia"],
    "silicon": ["silicon", "ferrosilicon"],
    "bismuth": ["bismuth"],
    "indium": ["indium"],
    "rare earths": ["rare earth", "ree", "ndpr", "neodymium", "praseodymium", "dysprosium", "terbium"],
    "chrome": ["chrome", "chromium", "chromite"],
    "antimony": ["antimony", "stibnite"],
    "tin": ["tin ", "cassiterite"],
    "tantalum": ["tantalum", "tantalite", "coltan"],
    "scandium": ["scandium"],
    "copper": ["copper"],
    "silver": ["silver"],
    "gold": ["gold"],
    "zinc": ["zinc"],
    "lead": ["lead-acid", "lead alloy", "refined lead"],
    "coal": ["coal"],
    "platinum group metals": ["platinum", "palladium", "rhodium", "pgm"],
    "germanium": ["germanium"],
    "gallium": ["gallium"],
    "aluminium": ["alumin", "bauxite"],
    "ferroalloys": ["ferroalloy", "ferrochrome", "ferromanganese", "ferrovanadium"],
    "industrial minerals": ["industrial mineral", "phosphogypsum", "magnesite", "fluorspar", "zircon"],
}


def json_schema() -> dict:
    """JSON schema for structured output (all fields required, no extras)."""
    signal = {
        "type": "object",
        "properties": {
            "value": {"type": "boolean"},
            "quote_original": {"type": "string", "description": "Exact verbatim quote from the document, original language. Empty if value is false."},
            "quote_english": {"type": "string", "description": "English translation of the quote. Empty if value is false."},
            "amount": {"type": "string", "description": "Amount with currency if stated (grants, raises, loans), else empty."},
            "counterparty": {"type": "string", "description": "Named buyer, lender, grantor or investor if stated in the document, else empty."},
        },
        "required": ["value", "quote_original", "quote_english", "amount", "counterparty"],
        "additionalProperties": False,
    }
    lead = {
        "type": "object",
        "properties": {
            "company": {"type": "string"},
            "country": {"type": "string", "description": "Country of the project or operation, in English, as stated or clear from the document; else empty."},
            "location": {"type": "string"},
            "region": {"type": "string", "description": "State, province or region of the project, as stated; else empty."},
            "exchange": {"type": "string", "description": "Stock exchange as stated in the document (e.g. ASX, TSX-V, AIM, NYSE American); else empty."},
            "ticker": {"type": "string", "description": "Ticker as stated in the document; else empty."},
            "listing_status": {"type": "string", "enum": LISTINGS},
            "what_it_does": {"type": "string"},
            "commodities": {"type": "array", "items": {"type": "string"}},
            "feedstock": {"type": "string"},
            "stage": {"type": "string", "enum": STAGES},
            "capacity": {"type": "string"},
            "named_trading_partner": {"type": "string", "description": "Named offtake buyer or trading partner if the document states one, else empty."},
            "signals": {
                "type": "object",
                "properties": {k: signal for k in SIGNALS},
                "required": list(SIGNALS),
                "additionalProperties": False,
            },
            "opportunity_types": {"type": "array", "items": {"type": "string", "enum": OPPORTUNITY_TYPES}},
            "summary": {"type": "string"},
        },
        "required": ["company", "country", "location", "region", "exchange", "ticker", "listing_status",
                     "what_it_does", "commodities", "feedstock", "stage", "capacity", "named_trading_partner",
                     "signals", "opportunity_types", "summary"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {"leads": {"type": "array", "items": lead}},
        "required": ["leads"],
        "additionalProperties": False,
    }


_QUOTES = str.maketrans({"„": '"', "”": '"', "“": '"', "‘": "'", "’": "'", "«": '"', "»": '"',
                         "–": "-", "—": "-", " ": " "})


def norm_for_match(s: str) -> str:
    s = s.translate(_QUOTES)
    s = re.sub(r"\s+", " ", s)
    return s.strip().lower()


def quote_in_text(quote: str, text: str) -> bool:
    q = norm_for_match(quote).strip(" .\"'…")
    if len(q) < 12:
        return False
    if "..." in q or "…" in q:  # elided quotes: every fragment must be present, in order
        t = norm_for_match(text)
        pos = 0
        for frag in re.split(r"\.\.\.|…", q):
            frag = frag.strip(" .\"'")
            if not frag:
                continue
            i = t.find(frag, pos)
            if i < 0:
                return False
            pos = i + len(frag)
        return True
    return q in norm_for_match(text)


def commodity_terms(name: str, cfg: dict | None = None) -> list[str]:
    """English terms for a commodity plus any added by the loaded country packs."""
    key = name.lower().strip()
    terms = list(COMMODITY_TERMS.get(key) or [name])
    if cfg is None:
        from .config import load_config
        cfg = load_config()
    return terms + list((cfg.get("commodity_terms_extra") or {}).get(key, []))


def commodity_supported(name: str, text: str, cfg: dict | None = None) -> bool:
    terms = commodity_terms(name, cfg)
    f = " " + fold(text) + " "
    return any(re.search(r"(?<![a-z])" + re.escape(fold(t)), f) for t in terms)


# Words that never identify a company on their own (English; packs add theirs).
GENERIC_WORDS = {"group", "holding", "holdings", "s.a.", "sa", "inc", "inc.", "corp", "corp.", "corporation", "ltd",
                 "ltd.", "limited", "plc", "gmbh", "company", "co.", "metals", "metal", "mining", "minerals", "recycling",
                 "battery", "batteries", "materials", "resources", "capital", "industries", "project", "the", "and", "of",
                 "nl", "llc", "ag", "ab", "asa", "international", "global"}


def _generic_words() -> set[str]:
    from .config import load_config
    return GENERIC_WORDS | {fold(w) for w in load_config().get("generic_company_words") or []}


def company_in_text(company: str, text: str) -> bool:
    company = re.sub(r"\([^)]*\)", " ", company)
    generic = _generic_words()
    words = [w for w in re.split(r"[\s,()/]+", company) if len(w) > 2 and fold(w) not in generic]
    if not words:
        return fold(company) in fold(text)
    ft = fold(text)
    present = [w for w in words if fold(w) in ft]
    return fold(words[0]) in ft and len(present) * 2 >= len(words)


def validate_lead(lead: dict, doc_text: str) -> tuple[dict | None, list[str]]:
    """Return (cleaned lead or None, list of rejection reasons)."""
    rejected = []
    company = (lead.get("company") or "").strip()
    if not company:
        return None, ["lead without a company name"]
    # The company must be named in the document: its distinctive words (legal
    # forms and generic industry words removed) must mostly appear, and the first
    # distinctive word must appear.
    if not company_in_text(company, doc_text):
        return None, [f"company '{company}' not found in document"]

    out = dict(lead)
    out["signals"] = {}
    for key in SIGNALS:
        sig = (lead.get("signals") or {}).get(key) or {}
        val = bool(sig.get("value"))
        quote = (sig.get("quote_original") or "").strip()
        if val and not quote:
            rejected.append(f"{key}: true without a supporting quote")
            val = False
        elif val and not quote_in_text(quote, doc_text):
            rejected.append(f"{key}: quote not found verbatim in document: {quote[:120]!r}")
            val = False
        cp = (sig.get("counterparty") or "").strip() if val else ""
        if cp and not company_in_text(cp, doc_text):
            rejected.append(f"{key}: counterparty '{cp}' not found in document")
            cp = ""
        out["signals"][key] = {
            "value": val,
            "quote_original": quote if val else "",
            "quote_english": (sig.get("quote_english") or "").strip() if val else "",
            "amount": (sig.get("amount") or "").strip() if val else "",
            "counterparty": cp,
        }
    comms = []
    for c in lead.get("commodities") or []:
        if commodity_supported(c, doc_text):
            comms.append(c.lower().strip())
        else:
            rejected.append(f"commodity '{c}' not supported by any term in the document")
    out["commodities"] = sorted(set(comms))
    partner = (lead.get("named_trading_partner") or "").strip()
    if partner and fold(partner.split()[0]) not in fold(doc_text):
        rejected.append(f"named partner '{partner}' not found in document")
        partner = ""
    out["named_trading_partner"] = partner
    if not partner and out["signals"]["offtake_signed"]["counterparty"]:
        partner = out["signals"]["offtake_signed"]["counterparty"]
    out["named_trading_partner"] = partner
    # Legacy field name from the Poland-only version.
    out["region"] = (lead.get("region") or lead.get("voivodeship") or "").strip()
    out.pop("voivodeship", None)
    out["country"] = (lead.get("country") or "").strip()
    # Tickers and exchanges are kept only if the document states them.
    for k in ("ticker", "exchange"):
        v = (lead.get(k) or "").strip()
        if v and fold(v) not in fold(doc_text):
            rejected.append(f"{k} '{v}' not found in document")
            v = ""
        out[k] = v
    out["opportunity_types"] = [t for t in lead.get("opportunity_types") or [] if t in OPPORTUNITY_TYPES]
    if out.get("stage") not in STAGES:
        out["stage"] = "unknown"
    if out.get("listing_status") not in LISTINGS:
        out["listing_status"] = "unknown"
    return out, rejected


def validate_payload(payload: dict, doc_text: str) -> tuple[dict, list[str]]:
    leads, rejected = [], []
    for lead in payload.get("leads") or []:
        clean, rej = validate_lead(lead, doc_text)
        rejected.extend(f"[{lead.get('company', '?')}] {r}" for r in rej)
        if clean:
            leads.append(clean)
    return {"leads": leads}, rejected
