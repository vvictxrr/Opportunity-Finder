"""The extraction schema and the claim checker.

The extractor (AI or rules) returns ENTITIES and CLAIMS. A claim gives sentence
numbers and exact words, never a finished fact. validate_claim() then decides:

  accepted  every part was found in the cited sentences
  review    probably usable, but a person must look (negation, unclear subject,
            two ways to read a number, a translation that does not agree...)
  rejected  something in it is not in the cited sentences

Code, not the AI, copies the quote and works out numbers, dates, countries,
stages and commodities. Every reason is recorded."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache

from .claim_fields import SIGNALS, SPECS
from .entities import is_generic, name_key, valid_krs, valid_nip
from .prefilter import fold
from .quantities import guess_lang, norm, parse_date, parse_quantities, phrase_in, quantity_for, same_number, take_out_dates
from .textextract import sentence_spans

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

ASSERTIONS = ("asserted", "negated", "planned", "conditional", "ended", "reported_by_others")
ENTITY_KINDS = ("company", "project", "site", "public_body", "other")
DOCUMENT_FLAGS = ("contains_instructions", "too_garbled", "not_about_a_company")
MAX_CITED_SENTENCES = 6
MAX_LOOK_BACK = 12       # sentences between a claim and the company name it belongs to

# English commodity name -> English words that support it in a source. Whole
# words only. Country packs add the forms used in their own language.
COMMODITY_TERMS = {
    "lithium": ["lithium", "spodumene"],
    "graphite": ["graphite"],
    "manganese": ["manganese"],
    "nickel": ["nickel"],
    "cobalt": ["cobalt"],
    "titanium": ["titanium", "ilmenite", "rutile"],
    "vanadium": ["vanadium", "ferrovanadium"],
    "tungsten": ["tungsten", "wolfram", "scheelite", "wolframite", "apt"],
    "molybdenum": ["molybdenum", "moly", "ferromolybdenum"],
    "niobium": ["niobium", "ferroniobium"],
    "magnesium": ["magnesium", "magnesia"],
    "silicon": ["silicon", "ferrosilicon"],
    "bismuth": ["bismuth"],
    "indium": ["indium"],
    "rare earths": ["rare earth", "rare earths", "ree", "rees", "ndpr", "neodymium", "praseodymium", "dysprosium", "terbium"],
    "chrome": ["chrome", "chromium", "chromite"],
    "antimony": ["antimony", "stibnite"],
    "tin": ["tin", "cassiterite"],
    "tantalum": ["tantalum", "tantalite", "coltan"],
    "scandium": ["scandium"],
    "iron ore": ["iron ore"],
    "magnetite": ["magnetite"],
    "quartzite": ["quartzite"],
    "mill scale": ["mill scale"],
    "copper": ["copper"],
    "silver": ["silver"],
    "gold": ["gold"],
    "zinc": ["zinc"],
    "lead": ["lead-acid", "lead alloy", "lead alloys", "refined lead", "lead concentrate"],
    "coal": ["coal"],
    "platinum group metals": ["platinum", "palladium", "rhodium", "pgm", "pgms"],
    "germanium": ["germanium"],
    "gallium": ["gallium"],
    "aluminium": ["aluminium", "aluminum", "alumina", "bauxite"],
    "ferroalloys": ["ferroalloy", "ferroalloys", "ferro-alloy", "ferro-alloys", "ferrochrome", "ferromanganese",
                    "ferrovanadium", "ferrosilicon", "silicomanganese"],
    "industrial minerals": ["industrial mineral", "industrial minerals", "phosphogypsum", "magnesite", "fluorspar", "zircon"],
}


# ---------------------------------------------------------------- schema sent to the AI
def obj(props: dict) -> dict:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def json_schema() -> dict:
    """Every field is required; "not stated" is an empty string."""
    text = {"type": "string"}
    entity = obj({
        "ref": {**text, "description": "e1, e2, ..."},
        "name_as_written": {**text, "description": "The name exactly as the document writes it, in any grammatical case."},
        "name_nominative": {**text, "description": "The same name in its basic form. A suggestion only."},
        "kind": {"type": "string", "enum": list(ENTITY_KINDS)},
        "krs": {**text, "description": "Only if the document prints it, else empty."},
        "nip": {**text, "description": "Only if the document prints it, else empty."},
    })
    claim = obj({
        "entity_ref": text,
        "field": {"type": "string", "enum": list(SPECS)},
        "status": {"type": "string", "enum": list(ASSERTIONS)},
        "sentence_ids": {"type": "array", "items": {"type": "integer"}},
        "key_phrase": {**text, "description": "Up to 12 exact words from the cited sentences that carry the claim."},
        "value_text": {**text, "description": "Exact words of the amount, capacity, stage, country, place or other value. Never converted."},
        "commodity_text": {**text, "description": "Exact words naming the metal or mineral, else empty."},
        "counterparty_ref": {**text, "description": "ref of the buyer, lender, grantor or investor, else empty."},
        "date_text": {**text, "description": "Exact words of the date or period, else empty."},
        "english": {**text, "description": "English translation of the cited sentences. Empty if they are already English."},
    })
    return obj({
        "entities": {"type": "array", "items": entity},
        "claims": {"type": "array", "items": claim},
        "document_flags": {"type": "array", "items": {"type": "string", "enum": list(DOCUMENT_FLAGS)}},
    })


# ---------------------------------------------------------------- word checks
def _cfg(cfg):
    if cfg is None:
        from .config import load_config
        cfg = load_config()
    return cfg


@lru_cache(maxsize=256)
def _words_re(words: tuple[str, ...]) -> re.Pattern:
    alts = []
    for w in words:
        if not isinstance(w, str):
            raise ValueError(f"word list contains {w!r}: put quotes around it in the config file")
        w = fold(w)
        if w == "n't":
            alts.append(r"(?<=[a-z])n't")
        elif w == "no":
            alts.append(r"(?<![a-z0-9])no(?![a-z0-9]|\.? ?\d)")      # not "No. 5"
        elif w.endswith("*"):
            alts.append(r"(?<![a-z0-9])" + re.escape(w[:-1]) + r"[a-z]*")
        else:
            alts.append(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])")
    return re.compile("|".join(alts) or r"(?!)")


def has_word(text: str, words) -> bool:
    return bool(_words_re(tuple(words)).search(fold(norm(text))))


def negation_flag(text: str, cfg: dict | None = None) -> bool:
    """True if the text contains a negative word. It says "look", not "false":
    "nie tylko kupuje chromit" (not only buys chromite) is a positive sentence."""
    return has_word(text, _cfg(cfg).get("negative_words") or [])


def field_words(name: str, cfg: dict | None = None) -> list[str]:
    """The word list a field needs: English from ai.yaml plus every pack's own."""
    cfg = _cfg(cfg)
    out = list((cfg.get("field_words_en") or {}).get(name) or [])
    for pack in (cfg.get("packs") or {}).values():
        out += (pack.get("field_words") or {}).get(name) or []
    if not out:
        raise ValueError(f"no word list '{name}' under field_words_en in config/ai.yaml")
    return out


def commodity_terms(name: str, cfg: dict | None = None) -> list[str]:
    """English words for a commodity plus any added by the loaded country packs."""
    key = name.lower().strip()
    return list(COMMODITY_TERMS.get(key) or [name]) + list((_cfg(cfg).get("commodity_terms_extra") or {}).get(key, []))


def commodity_supported(name: str, text: str, cfg: dict | None = None) -> bool:
    return has_word(text, commodity_terms(name, cfg))


def commodities_in(text: str, cfg: dict | None = None) -> list[str]:
    """English names of every commodity the text names."""
    cfg = _cfg(cfg)
    names = list(COMMODITY_TERMS) + [n for n in cfg.get("commodity_terms_extra") or {} if n not in COMMODITY_TERMS]
    return [n for n in names if commodity_supported(n, text, cfg)]


def country_in(text: str, cfg: dict | None = None) -> str:
    """ISO code of the one country named in the text, or ''."""
    from .config import COUNTRY_NAMES

    cfg = _cfg(cfg)
    found = {code for code, name in COUNTRY_NAMES.items() if has_word(text, [name])}
    found |= {code for code, forms in (cfg.get("country_name_forms") or {}).items() if forms and has_word(text, forms)}
    if re.search(r"\b(?:USA|U\.S\.|US)\b", text):
        found.add("US")
    if re.search(r"\bUK\b", text):
        found.add("GB")
    return found.pop() if len(found) == 1 else ""


def stage_in(text: str, cfg: dict | None = None) -> str:
    """Stage key for the words used. The longest listed term wins."""
    best = ("", 0)
    for stage, terms in (_cfg(cfg).get("stage_terms") or {}).items():
        for t in terms:
            if len(t) > best[1] and has_word(text, [t]):
                best = (stage, len(t))
    return best[0]


def quote_in_text(quote: str, text: str) -> bool:
    """True if a quote of 12 or more characters is in the text word for word."""
    q = norm(quote).strip(" .\"'")
    return len(q) >= 12 and phrase_in(q, text)


# ---------------------------------------------------------------- the checker
@dataclass
class Source:
    """A document as the checker sees it: numbered sentences plus context."""
    text: str
    lang: str = ""
    published: str = ""
    spans: list[tuple[int, int]] = field(default_factory=list)

    def __post_init__(self):
        self.spans = self.spans or sentence_spans(self.text)
        self.lang = (self.lang or "").lower()[:2]

    def sentence(self, i: int) -> str:
        """1-based, as shown to the AI."""
        a, b = self.spans[i - 1]
        return self.text[a:b]

    def numbered(self) -> list[tuple[int, str]]:
        return [(i, self.sentence(i)) for i in range(1, len(self.spans) + 1)]


_ADDRESS = re.compile(r"\bhttps?://\S+|\bwww\.\S+|[\w.+-]+@[\w-]+\.\w+|\b[\w-]+\.(?:com|net|org|io|eu|pl|info|biz|example)\b")


def check_translation(original: str, english: str, cfg: dict | None = None, lang: str = "") -> list[str]:
    """Problems with a translation: numbers, currency and negation must agree."""
    if not english.strip():
        return []
    lang = lang or guess_lang(original)
    (a, dates_a), (b, dates_b) = take_out_dates(original), take_out_dates(english)
    a, b = parse_quantities(a, lang), parse_quantities(b, "en")
    out = []
    if dates_a != dates_b:
        out.append("translation has other dates than the original")
    if any(not any(same_number(x, y) for y in a) for x in b):
        out.append("translation has a number or currency that is not in the original")
    if any(not any(same_number(x, y) for y in b) for x in a):
        out.append("translation leaves out or changes a number")
    if negation_flag(original, cfg) != negation_flag(english, cfg):
        out.append("negation differs between original and translation")
    # Reports print the translation, so a page must not be able to talk the AI into adding a message to it.
    if any(a not in original.lower() for a in _ADDRESS.findall(english.lower())):
        out.append("translation has a web or email address that is not in the original")
    if len(english) > 2 * len(original) + 60:
        out.append("translation is much longer than the original")
    return out


def _same_name(a: str, b: str) -> bool:
    """One name is the other, or a part of it ("JSW", "JSW S.A.")."""
    return name_key(a) == name_key(b) or phrase_in(a, b) or phrase_in(b, a)


# A capitalised word, then a legal form: a company, whether or not the AI listed it.
_COMPANY = re.compile(r"(?:[A-ZĄĆĘŁŃÓŚŹŻ][\w&.\-]*[\"”’']?\s+){1,5}(?:S\.\s?A\.|SA\b|sp\.\s?z\s?o\.\s?o\.|sp\.\s?k\.|spółk\w+ akcyjn\w+|spółk\w+ z o\w+"
                      r"|Ltd\b|Limited\b|plc\b|PLC\b|GmbH\b|Inc\b|Corp\b|Corporation\b|LLC\b|AG\b|B\.V\.)")


def _unlisted_company(text: str, known: list[str]) -> str:
    """The first company with a legal form in the text that none of the known names covers."""
    for m in _COMPANY.finditer(text):
        found = " ".join(m.group(0).split())
        if not any(k and _same_name(k, found) for k in known):
            return found
    return ""


def subject_problem(name: str, others: list[str], ids: list[int], source: Source, partner: str = "") -> str:
    """'' if the text makes clear that the cited sentences are about `name`:
    named there, or the last company named before them. `others` are the other
    companies the reply lists, without the counterparty."""
    cited = [source.sentence(i) for i in ids]
    if any(phrase_in(name, s) for s in cited):
        return ""
    other_in = lambda s: next((o for o in others if phrase_in(o, s)), "")          # noqa: E731
    close = next(filter(None, map(other_in, cited)), "")
    if close:
        return f"the cited sentence names '{close}', not this company"
    known = [name, partner, *others]
    unlisted = next(filter(None, (_unlisted_company(t, known) for t in cited)), "")
    if unlisted:
        return f"the cited sentence names '{unlisted}', which the reply does not list"
    for i in range(ids[0] - 1, max(0, ids[0] - 1 - MAX_LOOK_BACK), -1):
        s = source.sentence(i)
        if phrase_in(name, s):
            if i < ids[0] - 1 and other_in(s):
                return f"'{other_in(s)}' is named next to this company, so the subject is not clear"
            return ""
        if other_in(s):
            return f"'{other_in(s)}' is named closer to the cited sentence than this company"
        if unlisted := _unlisted_company(s, known):
            return f"'{unlisted}' is named closer to the cited sentence, and the reply does not list it"
    return "company is not named in the cited sentence or shortly before it"


def _delivered_to(name: str, text: str) -> bool:
    """"sale of coal to X", "dostawy do kopalń X": X is the buyer."""
    t, n = norm(text), re.escape(norm(name))
    return bool(re.search(rf"(?:sprzedaż\w*|dostaw\w*|sale|sales|supply|deliver\w*)\b[^.;]{{0,80}}?\b(?:dla|do|to|with)\s(?:\S+\s){{0,2}}{n}", t))


def validate_claim(claim: dict, entities: dict[str, dict], source: Source, cfg: dict | None = None) -> dict:
    """Check one claim against the sentences it cites. Returns a dict whose keys
    are columns of the `claims` table (without source details), plus `entity_ref`.
    `status` is accepted, review or rejected and `reasons` says why."""
    cfg = _cfg(cfg)
    get = lambda k: str(claim.get(k) or "").strip()                                # noqa: E731
    reject, review = [], []
    fieldname, assertion = get("field").lower(), get("status").lower()             # enum capitals may vary
    out = {"entity_ref": get("entity_ref"), "name_as_written": "", "field": fieldname, "assertion": assertion,
           "statement": "", "value_text": get("value_text"), "value_normalised": "", "value_num": None, "value_unit": "",
           "value_currency": "", "value_per_year": 0, "commodity": "", "counterparty_name": "", "date_text": get("date_text"),
           "date_start": "", "date_end": "", "quote_original": "", "quote_lang": source.lang, "quote_english": "",
           "translation_status": "none", "quote_start": None, "quote_end": None, "sentence_ids": [], "label": "stated"}

    def done(status: str, reasons: list[str]) -> dict:
        return {**out, "status": status, "reasons": reasons}

    if fieldname not in SPECS:
        return done("rejected", [f"unknown field '{fieldname}'"])
    if assertion not in ASSERTIONS:
        out["assertion"] = "asserted"
        return done("rejected", [f"unknown status '{assertion}'"])

    spec = SPECS[fieldname]

    # 1. Location: the sentences exist and contain the key phrase. Code copies the quote.
    ids = claim.get("sentence_ids") or []
    if not isinstance(ids, list) or not ids or not all(isinstance(i, int) and 1 <= i <= len(source.spans) for i in ids):
        return done("rejected", ["cites no sentence, or one that does not exist"])
    ids = sorted(set(ids))
    if len(ids) > MAX_CITED_SENTENCES:
        return done("rejected", [f"cites {len(ids)} sentences; at most {MAX_CITED_SENTENCES} are allowed"])
    sentences = [source.sentence(i) for i in ids]
    pieces = [sentences[0]]
    for prev, i, s in zip(ids, ids[1:], sentences[1:]):
        pieces.append((" " if i == prev + 1 else " [...] ") + s)
    out.update(sentence_ids=ids, quote_original="".join(pieces), quote_start=source.spans[ids[0] - 1][0],
               quote_end=source.spans[ids[-1] - 1][1])
    in_cited = lambda phrase: any(phrase_in(phrase, s) for s in sentences)         # noqa: E731
    lang = source.lang or guess_lang(out["quote_original"])
    out["quote_lang"] = lang
    if not get("key_phrase"):
        reject.append("no key phrase")
    elif not in_cited(get("key_phrase")):
        reject.append(f"key phrase not in the cited sentences: {get('key_phrase')[:80]!r}")

    # 2. Subject.
    ent = entities.get(out["entity_ref"])
    if ent is None:
        return done("rejected", reject + ["claim about an entity that was not listed"])
    name = str(ent.get("name_as_written") or "").strip()
    out["name_as_written"] = name
    if not name or not phrase_in(name, source.text):
        return done("rejected", reject + [f"company '{name}' not found in the document"])
    if is_generic(name):
        return done("rejected", reject + [f"'{name}' does not identify a company"])
    nearby = sentences + [source.sentence(i - 1) for i in ids if i > 1]
    partner = str((entities.get(get("counterparty_ref")) or {}).get("name_as_written") or "")
    others = [n for n in (str(e.get("name_as_written") or "").strip() for e in entities.values())
              if n and not is_generic(n) and not _same_name(n, name) and not (partner and _same_name(n, partner))]
    problem = subject_problem(name, others, ids, source, partner)
    if problem:
        review.append(problem)
    if fieldname in ("grant_received", "development_bank_funding") \
            and has_word(name, field_words("public_lender", cfg) + field_words("funder", cfg)):
        review.append("this name is that of a public funder, not of a recipient")

    # 3. Values, word for word in the cited sentences.
    for key, what in (("value_text", "value"), ("date_text", "date"), ("commodity_text", "commodity")):
        if get(key) and not in_cited(get(key)):
            reject.append(f"{what} not in the cited sentences: {get(key)[:80]!r}")
    if out["value_text"] and not reject:
        s = next(s for s in sentences if phrase_in(out["value_text"], s))
        if spec.value in ("amount", "quantity"):
            q = quantity_for(out["value_text"], s, lang)
            if q is None:
                (reject if spec.value == "quantity" else review).append("value contains no number")
            else:
                out.update(value_num=q.value, value_unit=q.unit, value_currency=q.currency, value_per_year=int(q.per_year))
                if q.ambiguous:
                    review.append(f"number can be read as {' or '.join(f'{v:,.10g}' for v in q.values)}")
                if not (q.currency or q.unit):
                    review.append("amount has no currency or unit")
        elif spec.value == "country":
            out["value_normalised"] = country_in(out["value_text"], cfg)
            if not out["value_normalised"]:
                review.append("country name not recognised")
        elif spec.value == "stage":
            out["value_normalised"] = stage_in(out["value_text"], cfg)
            if not out["value_normalised"]:
                review.append("stage wording not recognised")
            elif out["value_normalised"] in ("construction", "operating") and has_word(s, cfg.get("planned_words") or []):
                review.append("sentence speaks of a plan, not a present state")
    elif not out["value_text"] and spec.value not in ("amount", "commodity") and not (spec.signal and spec.value == "text"):
        reject.append(f"{fieldname} without a value")

    words = get("commodity_text") or (out["value_text"] if spec.value == "commodity" else "")
    if words:
        named = commodities_in(words, cfg)
        out["commodity"] = ", ".join(named)
        if not named:
            review.append(f"commodity wording not recognised: {words[:60]!r}")
    if spec.value == "commodity" and not words:
        reject.append("commodity without a value")
    if spec.needs_commodity:
        if not words:
            review.append("no commodity named")
        elif out["commodity"] and "*" not in spec.needs_commodity \
                and not set(out["commodity"].split(", ")) & set(spec.needs_commodity):
            review.append("not one of the target commodities")
    if spec.needs_purchase_word and not has_word(out["quote_original"], cfg.get("purchase_words") or []) \
            and not _delivered_to(name, out["quote_original"]):
        review.append("no word for buying or using in the cited sentences")
    # The company's own name proves nothing: "Grant Thornton" is no grant.
    without_name = re.sub(re.escape(norm(name)), " ", norm(out["quote_original"]))
    if spec.needs_words and not has_word(without_name, field_words(spec.needs_words, cfg)):
        review.append(f"no word for '{spec.label.lower()}' in the cited sentences")

    if out["date_text"] and not reject:
        span = parse_date(out["date_text"])
        if span:
            out["date_start"], out["date_end"] = span[0].isoformat(), span[1].isoformat()
        else:
            review.append("date wording not understood")
    if spec.within_months and not reject:
        doc_date = parse_date(source.published)
        if not out["date_start"] or not doc_date:
            review.append(f"no date given, or the document has no date, so {spec.within_months} months cannot be checked")
        else:
            days = (date.fromisoformat(out["date_start"]) - doc_date[1]).days
            if date.fromisoformat(out["date_end"]) < doc_date[0] or days > spec.within_months * 30.5:
                reject.append(f"date is not within {spec.within_months} months after the document")

    cp_ref = get("counterparty_ref")
    if cp_ref:
        cp = str((entities.get(cp_ref) or {}).get("name_as_written") or "").strip()
        if not cp or not phrase_in(cp, source.text):
            review.append(f"counterparty '{cp or cp_ref}' not found in the document; removed")
        else:
            out["counterparty_name"] = cp
            if not any(phrase_in(cp, s) for s in nearby):
                review.append("counterparty is not named in the cited sentence or the one before it")

    elif spec.needs_counterparty:
        review.append("the other company is not named")

    # 4. Negation. Only 'asserted' can score, so only 'asserted' needs the check.
    if assertion == "asserted" and any(negation_flag(s, cfg) for s in sentences):
        review.append("negative word in the cited sentences")
    if assertion == "asserted" and fieldname == "tender_issued" and has_word(source.text, field_words("award_notice", cfg)):
        review.append("the document is an award notice, so the tender is over")
    # A plan, or something that is over, told as a fact.
    if assertion == "asserted" and spec.states_now:
        if any(has_word(s, field_words("not_yet", cfg)) or (has_word(s, field_words("future", cfg)) and not has_word(s, field_words("done", cfg)))
               for s in sentences):
            review.append("the cited sentences speak of a plan, a condition or talks")
        if any(has_word(s, field_words("over", cfg)) for s in sentences):
            review.append("the cited sentences speak of something that has ended")

    # 5. Translation. The original stays the evidence either way.
    english = get("english")
    if english and lang != "en" and norm(english) != norm(out["quote_original"]):      # an English quote needs no second version
        out["quote_english"], out["translation_status"] = english, "machine"
        review += check_translation(out["quote_original"], english, cfg, lang)

    out["statement"] = out["quote_english"] or (out["quote_original"] if lang == "en" else "")
    return done("rejected" if reject else "review" if review else "accepted", reject + review)


def clean_entities(raw: list, source: Source) -> dict[str, dict]:
    """Entities by ref. Register numbers survive only if valid and printed in the text."""
    digits = re.sub(r"(?<=\d)[ -](?=\d)", "", source.text)
    out = {}
    for e in raw or []:
        if not isinstance(e, dict) or not str(e.get("ref") or "").strip():
            continue
        kind = str(e.get("kind") or "").lower()
        nip = re.sub(r"\D", "", str(e.get("nip") or ""))
        krs = str(e.get("krs") or "").strip()
        written = str(e.get("name_as_written") or "").strip()
        out[str(e["ref"]).strip()] = {
            "ref": str(e["ref"]).strip(), "name_as_written": written,
            "name_nominative": _plausible_nominative(written, str(e.get("name_nominative") or "").strip()),
            "kind": kind if kind in ENTITY_KINDS else "other",
            "krs": krs if valid_krs(krs) and krs in digits else "",
            "nip": nip if valid_nip(nip) and nip in digits else ""}
    return out


def _plausible_nominative(written: str, basic: str) -> str:
    """Accept the AI's basic form only if it is word for word the same name."""
    a, b = fold(written).split(), fold(basic).split()
    if b and len(a) == len(b) and all(x[:2] == y[:2] for x, y in zip(a, b)):
        return basic
    return written


def validate_payload(payload: dict, doc_text: str, cfg: dict | None = None, *, lang: str = "",
                     published: str = "") -> tuple[dict, list[str]]:
    """Check a whole reply. Returns ({entities, claims, document_flags, leads}, notes).
    `claims` holds every claim with its verdict; `leads` is built from the
    accepted ones only; `notes` says what was held back and why."""
    source = Source(doc_text, lang, published)
    entities = clean_entities(payload.get("entities"), source)
    flags = [f for f in (str(x).lower() for x in payload.get("document_flags") or []) if f in DOCUMENT_FLAGS]
    claims = [validate_claim(c, entities, source, cfg) for c in payload.get("claims") or [] if isinstance(c, dict)]
    if "contains_instructions" not in flags and has_word(doc_text, field_words("ai_instructions", cfg)):
        flags.append("contains_instructions")                  # found by code; the AI may have been taken in
    if "contains_instructions" in flags:
        for c in claims:
            if c["status"] == "accepted":
                c["status"] = "review"
            c["reasons"].append("the page contains instructions aimed at an AI")
    notes = [f"[{c['name_as_written'] or c['entity_ref'] or '?'}] {c['field']}: {c['status']}: {r}"
             for c in claims if c["status"] != "accepted" for r in c["reasons"]]
    return {"entities": list(entities.values()), "claims": claims, "document_flags": flags,
            "leads": claims_to_leads(entities, claims)}, notes


# ---------------------------------------------------------------- lead view
def _types_for(signals: dict) -> list[str]:
    found = {SPECS[k].lead_type for k, s in signals.items() if s["value"]}
    return [t for t in OPPORTUNITY_TYPES if t in found]


def claims_to_leads(entities: dict[str, dict], claims: list[dict]) -> list[dict]:
    """One lead per company, from accepted, asserted claims only. Labels such as
    the opportunity type and the summary are worked out here, not by the AI."""
    groups: dict[str, dict] = {}
    for c in claims:
        if c["status"] != "accepted" or c["assertion"] != "asserted":
            continue
        ent = entities[c["entity_ref"]]
        key = name_key(ent["name_nominative"])
        lead = groups.setdefault(key, {
            "company": ent["name_nominative"], "name_as_written": ent["name_as_written"], "krs": "", "nip": "",
            "country": "", "location": "", "region": "", "exchange": "", "ticker": "", "listing_status": "unknown",
            "what_it_does": "", "commodities": [], "feedstock": "", "stage": "unknown", "capacity": "",
            "named_trading_partner": "", "opportunity_types": [], "summary": "",
            "signals": {k: {"value": False, "quote_original": "", "quote_english": "", "amount": "", "counterparty": ""}
                        for k in SIGNALS}})
        lead["krs"], lead["nip"] = lead["krs"] or ent["krs"], lead["nip"] or ent["nip"]
        f = c["field"]
        if c["commodity"]:
            lead["commodities"] = sorted(set(lead["commodities"]) | set(c["commodity"].split(", ")))
        if f in SIGNALS:
            if not lead["signals"][f]["value"]:
                lead["signals"][f] = {"value": True, "quote_original": c["quote_original"], "quote_english": c["quote_english"],
                                      "amount": c["value_text"], "counterparty": c["counterparty_name"]}
        elif SPECS[f].value in ("country", "stage"):
            lead[f] = c["value_normalised"]
        elif f != "commodity":
            lead[f] = lead.get(f) or c["value_text"]
        text = c["statement"]
        if text and text not in lead["summary"]:
            lead["summary"] = (lead["summary"] + " " + text).strip()
    for lead in groups.values():
        lead["opportunity_types"] = _types_for(lead["signals"])
        lead["named_trading_partner"] = lead["signals"]["offtake_signed"]["counterparty"]
    return list(groups.values())
