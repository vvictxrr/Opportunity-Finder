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
}

OPPORTUNITY_TYPES = ["financing", "offtake", "supply", "feedstock", "peer"]
OPPORTUNITY_LABELS = {
    "financing": "Financing target",
    "offtake": "Offtake opportunity",
    "supply": "Supply opportunity",
    "feedstock": "Feedstock/processing opportunity",
    "peer": "Peer/competitor",
}
STAGES = ["idea", "planned", "construction", "operating", "unknown"]
LISTINGS = ["GPW", "NewConnect", "private", "foreign-listed", "unknown"]

# English commodity name -> terms that may appear in a Polish or English source.
COMMODITY_TERMS = {
    "lithium": ["lithium", "lit ", "litu", "litow"],
    "graphite": ["graphite", "grafit"],
    "manganese": ["manganese", "mangan"],
    "nickel": ["nickel", "nikl", "nikiel"],
    "cobalt": ["cobalt", "kobalt"],
    "titanium": ["titanium", "tytan"],
    "vanadium": ["vanadium", "wanad"],
    "tungsten": ["tungsten", "wolfram"],
    "molybdenum": ["molybdenum", "molibden"],
    "niobium": ["niobium", "niob"],
    "magnesium": ["magnesium", "magnez", "magnesia"],
    "silicon": ["silicon", "krzem", "ferrosilicon"],
    "bismuth": ["bismuth", "bizmut"],
    "indium": ["indium", "ind "],
    "rare earths": ["rare earth", "ziem rzadkich", "neodym", "ree"],
    "chrome": ["chrome", "chromium", "chromite", "chrom"],
    "antimony": ["antimony", "antymon"],
    "tin": ["tin ", "cyna", "cyny"],
    "tantalum": ["tantalum", "tantal"],
    "copper": ["copper", "miedz", "miedź"],
    "silver": ["silver", "srebr"],
    "gold": ["gold", "złot", "zlot"],
    "zinc": ["zinc", "cynk"],
    "lead": ["lead-acid", "lead alloy", "refined lead", "ołów", "olow", "ołow"],
    "coal": ["coal", "węgl", "wegl"],
    "platinum group metals": ["platinum", "palladium", "rhodium", "platyn", "pallad", "pgm"],
    "germanium": ["germanium", "german"],
    "aluminium": ["alumin", "bauxite"],
    "ferroalloys": ["ferroalloy", "żelazostop", "zelazostop", "ferrochrom", "ferromangan"],
    "industrial minerals": ["industrial mineral", "phosphogypsum", "fosfogips", "dolomit", "magnesite"],
}


def json_schema() -> dict:
    """JSON schema for structured output (all fields required, no extras)."""
    signal = {
        "type": "object",
        "properties": {
            "value": {"type": "boolean"},
            "quote_original": {"type": "string", "description": "Exact verbatim quote from the document, original language. Empty if value is false."},
            "quote_english": {"type": "string", "description": "English translation of the quote. Empty if value is false."},
            "amount": {"type": "string", "description": "Amount with currency if stated (grants, raises), else empty."},
        },
        "required": ["value", "quote_original", "quote_english", "amount"],
        "additionalProperties": False,
    }
    lead = {
        "type": "object",
        "properties": {
            "company": {"type": "string"},
            "location": {"type": "string"},
            "voivodeship": {"type": "string"},
            "listing_status": {"type": "string", "enum": LISTINGS},
            "what_it_does": {"type": "string"},
            "commodities": {"type": "array", "items": {"type": "string"}},
            "feedstock": {"type": "string"},
            "stage": {"type": "string", "enum": STAGES},
            "capacity": {"type": "string"},
            "named_trading_partner": {"type": "string", "description": "Named offtake/trading partner if the document states one, else empty."},
            "signals": {
                "type": "object",
                "properties": {k: signal for k in SIGNALS},
                "required": list(SIGNALS),
                "additionalProperties": False,
            },
            "opportunity_types": {"type": "array", "items": {"type": "string", "enum": OPPORTUNITY_TYPES}},
            "summary": {"type": "string"},
        },
        "required": ["company", "location", "voivodeship", "listing_status", "what_it_does", "commodities",
                     "feedstock", "stage", "capacity", "named_trading_partner", "signals",
                     "opportunity_types", "summary"],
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


def commodity_supported(name: str, text: str) -> bool:
    terms = COMMODITY_TERMS.get(name.lower().strip()) or [name]
    f = " " + fold(text) + " "
    return any(re.search(r"(?<![a-z])" + re.escape(fold(t)), f) for t in terms)


GENERIC_WORDS = {"grupa", "group", "spółka", "spolka", "akcyjna", "holding", "holdings", "polska", "poland", "polish",
                 "s.a.", "sa", "sp.", "z", "o.o.", "inc", "inc.", "corp", "corp.", "ltd", "plc", "gmbh", "company",
                 "metals", "metal", "mining", "recycling", "battery", "batteries", "materials", "resources", "capital",
                 "industries", "project", "projekt", "the", "and", "of"}


def company_in_text(company: str, text: str) -> bool:
    company = re.sub(r"\([^)]*\)", " ", company)
    words = [w for w in re.split(r"[\s,()/]+", company) if len(w) > 2 and fold(w) not in GENERIC_WORDS]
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
        out["signals"][key] = {
            "value": val,
            "quote_original": quote if val else "",
            "quote_english": (sig.get("quote_english") or "").strip() if val else "",
            "amount": (sig.get("amount") or "").strip() if val else "",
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
