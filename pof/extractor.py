"""Document -> structured leads.

Two methods:
  * ai    - Anthropic API (claude-sonnet-5-5 by default), structured JSON output,
            cached per document text, cost logged. Used when ANTHROPIC_API_KEY is set.
  * rules - deterministic fallback: matches watchlist companies and Polish/English
            signal patterns, quoting the exact sentence. No translation, no
            inference. Used when there is no key, and as the baseline in evaluation.

Both outputs go through extract_schema.validate_payload, which drops anything
that is not backed by a verbatim quote from the document."""
from __future__ import annotations

import json
import re

from . import db
from .config import api_key, load_config
from .extract_schema import SIGNALS, json_schema, validate_payload
from .prefilter import fold
from .textextract import split_sentences

SYSTEM_PROMPT = """You extract commercial intelligence about companies and projects in Poland's metals, mining and recycling sectors from a single source document, for a metals financing and trading group.

Rules:
- Use only facts stated in the document. Do not use outside knowledge, do not guess, do not fill gaps. If a field is not stated, return an empty string (or "unknown" for enums, or an empty list).
- A signal may be true only if the document states it, and quote_original must then be an exact, verbatim, contiguous quote from the document in its original language (copy it character for character; one or two sentences). quote_english is your English translation of that quote (repeat the quote if it is already English).
- production_within_24m: true only if the document gives a production start date within 24 months of the document's own date.
- buys_target_commodity: true only if the document says the company buys or uses chrome ore/chromite, manganese ore, ferroalloys, coal, vanadium products, antimony or magnesium.
- named_trading_partner: a named offtake buyer, trader or marketing partner stated in the document, else empty.
- commodities: English names of metals/minerals the company produces, recovers or will produce (e.g. lithium, nickel, cobalt, copper, rare earths, chrome, manganese, magnesium, antimony, vanadium, silicon, coal).
- opportunity_types: choose from financing (needs capital), offtake (produces or will produce and may need buyers), supply (a buyer of chrome/manganese ore, coal, vanadium, antimony, magnesium or ferroalloys), feedstock (waste heaps, tailings or plants where recovery or sorting might add value), peer (relevant context only, e.g. a financier, trader or a company already tied up).
- One entry per company or project discussed in substance. Skip companies mentioned only in passing. Only companies with operations or projects in Poland.
- summary: one plain-English paragraph, only facts from the document.
Write all fields except quote_original in English."""


def _chunks(text: str, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    parts, cur = [], ""
    for para in text.split("\n\n"):
        if len(cur) + len(para) + 2 > max_chars and cur:
            parts.append(cur)
            cur = ""
        cur += para + "\n\n"
    if cur.strip():
        parts.append(cur)
    return parts


class CostGuard:
    def __init__(self, limit_usd: float):
        self.limit = limit_usd
        self.spent = 0.0
        self.calls = 0
        self.in_tok = 0
        self.out_tok = 0

    def can_spend(self) -> bool:
        return self.spent < self.limit


def ai_extract_document(doc: dict, cfg: dict, guard: CostGuard) -> tuple[dict, dict]:
    """Call the API for one document. Returns (raw payload, usage dict)."""
    import anthropic

    ai = cfg["ai"]
    client = anthropic.Anthropic(api_key=api_key())
    leads, usage = [], {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}
    for i, chunk in enumerate(_chunks(doc["text"], int(ai["max_document_chars"]))):
        if not guard.can_spend():
            raise RuntimeError(f"cost cap reached (${guard.spent:.2f} >= ${guard.limit:.2f})")
        user = (f"Document title: {doc.get('title') or ''}\nDocument date: {doc.get('published') or 'unknown'}\n"
                f"Source: {doc.get('source')}\nPart {i + 1}\n\n<document>\n{chunk}\n</document>")
        kwargs = dict(
            model=ai["model"],
            max_tokens=int(ai["max_tokens"]),
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user}],
            output_config={"effort": ai.get("effort", "medium"),
                           "format": {"type": "json_schema", "schema": json_schema()}},
        )
        if ai.get("use_server_side_fallback"):
            resp = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"],
                                               fallbacks="default", **kwargs)
        else:
            resp = client.messages.create(**kwargs)
        u_in, u_out = resp.usage.input_tokens, resp.usage.output_tokens
        cost = (u_in * float(ai["price_per_mtok_input"]) + u_out * float(ai["price_per_mtok_output"])) / 1e6
        guard.spent += cost
        guard.calls += 1
        guard.in_tok += u_in
        guard.out_tok += u_out
        usage["input_tokens"] += u_in
        usage["output_tokens"] += u_out
        usage["cost_usd"] += cost
        if resp.stop_reason == "refusal":
            continue
        text = next((b.text for b in resp.content if b.type == "text"), "")
        try:
            leads.extend(json.loads(text).get("leads", []))
        except json.JSONDecodeError:
            continue
    return {"leads": leads}, usage


# ---------------------------------------------------------------------------
# Rule-based extractor
# ---------------------------------------------------------------------------
RULE_PATTERNS = {
    "raising_capital": [r"emisj\w* akcji", r"emisj\w* obligacji", r"podwyższeni\w* kapitału", r"pozyskał\w*\s+\d",
                        r"pozyska\w* finansowani", r"share issue", r"capital raise", r"raised? (?:us\$|\$|€|pln|c\$)?\s?\d",
                        r"private placement", r"\bipo\b", r"bond issue"],
    "funding_gap": [r"luk\w* finansow", r"brakując\w* finansow", r"funding gap", r"remaining financing",
                    r"yet to secure (?:the )?financ", r"poszukuje finansowania", r"seeking (?:project )?financ"],
    "grant_received": [r"\bdotacj\w*", r"dofinansowani\w*", r"\bgrant\w*", r"subsid\w*", r"bezzwrotn\w*"],
    "seeking_offtake": [r"umow\w* offtake", r"offtake (?:deal|agreement|partner)s?", r"poszukuje odbiorc", r"seeking (?:off-?take|buyers)",
                        r"marketing partner", r"trading partner", r"partnera handlowego"],
    "seeking_feedstock": [r"za mało (?:baterii|surowca|wsadu)", r"brak\w* (?:surowca|wsadu)", r"seeking feedstock",
                          r"feedstock suppl", r"dostaw\w* (?:surowca|wsadu|złomu)", r"shortage of (?:feedstock|batteries|scrap)"],
    "seeking_investor": [r"inwestor\w* strategiczn\w*", r"strategic investor", r"przegląd\w* opcji strategicznych",
                         r"strategic options", r"poszukuje partnera", r"seeking (?:a )?partner"],
    "buys_target_commodity": [r"rud\w* chromu", r"chromit\w*", r"chrome ore", r"chromite", r"rud\w* manganu", r"manganese ore",
                              r"żelazostop\w*", r"ferroalloy\w*", r"węgl\w* koksow", r"coking coal", r"antymon\w*", r"antimony",
                              r"wanad\w*", r"vanadium", r"magnez\w*", r"magnesium"],
    "production_within_24m": [],  # needs date reasoning; rules never set it
}
_COMPILED = {k: [re.compile(p, re.IGNORECASE) for p in v] for k, v in RULE_PATTERNS.items()}
_AMOUNT = re.compile(r"((?:\d[\d\s.,]*)\s*(?:mln|mld|bln|million|billion|tys\.)?\s*(?:zł|pln|eur|euro|€|usd|\$|c\$))", re.IGNORECASE)


def rules_extract_document(doc: dict, watchlist: list[dict]) -> dict:
    text = doc["text"]
    ftext = fold(text)
    sentences = split_sentences(text)
    leads = []
    for w in watchlist:
        names = [w["name"]] + w.get("aliases", [])
        found = [n for n in names if len(n) > 3 and fold(n) in ftext]
        if not found:
            continue
        name_folds = [fold(n) for n in names if len(n) > 3]
        own = [s for s in sentences if any(n in fold(s) for n in name_folds)]
        # Sentences directly after a company mention usually still concern it.
        idx = {i for i, s in enumerate(sentences) if s in own}
        near = [sentences[i] for i in sorted(idx | {i + 1 for i in idx}) if i < len(sentences)]
        signals = {}
        for key in SIGNALS:
            hit = None
            for s in near:
                if any(p.search(s) for p in _COMPILED[key]):
                    hit = s
                    break
            amount = ""
            if hit and key in ("grant_received", "raising_capital"):
                m = _AMOUNT.search(hit)
                amount = m.group(1).strip() if m else ""
            signals[key] = {"value": bool(hit), "quote_original": hit[:400] if hit else "",
                            "quote_english": "", "amount": amount}
        leads.append({
            "company": max(found, key=len), "location": w.get("location", ""), "voivodeship": w.get("voivodeship", ""),
            "listing_status": w.get("listing", "unknown"), "what_it_does": "", "commodities": [],
            "feedstock": "", "stage": "unknown", "capacity": "", "named_trading_partner": "",
            "signals": signals, "opportunity_types": [], "summary": "",
        })
    return {"leads": leads}


# ---------------------------------------------------------------------------
# Orchestration with caching
# ---------------------------------------------------------------------------
def extract_pending(con, run_id: int, watchlist: list[dict], *, dry_run=False, method: str | None = None,
                    cfg: dict | None = None, log=print) -> dict:
    cfg = cfg or load_config()
    use_ai = method == "ai" or (method is None and api_key() is not None)
    method_name = "ai" if use_ai else "rules"
    model = cfg["ai"]["model"] if use_ai else "rules-v1"
    guard = CostGuard(float(cfg["ai"]["max_cost_per_run_usd"]))
    stats = {"method": method_name, "processed": 0, "cache_hits": 0, "would_send": 0, "est_input_tokens": 0}
    docs = con.execute("SELECT * FROM documents WHERE prefilter_pass=1").fetchall()
    for d in docs:
        d = dict(d)
        cached = con.execute("SELECT id FROM extractions WHERE document_id=? AND method=? AND model=? AND doc_sha=?",
                             (d["id"], method_name, model, d["sha256"])).fetchone()
        if cached:
            stats["cache_hits"] += 1
            continue
        if dry_run:
            stats["would_send"] += 1
            stats["est_input_tokens"] += len(d["text"]) // 3 + 900
            continue
        try:
            if use_ai:
                raw, usage = ai_extract_document(d, cfg, guard)
            else:
                raw, usage = rules_extract_document(d, watchlist), {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}
        except RuntimeError as e:
            log(f"stopped: {e}")
            break
        payload, rejected = validate_payload(raw, d["text"])
        con.execute(
            "INSERT OR REPLACE INTO extractions(document_id, method, model, doc_sha, created_at, payload, rejected,"
            " input_tokens, output_tokens, cost_usd) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (d["id"], method_name, model, d["sha256"], db.now(), db.as_json(payload), db.as_json(rejected),
             usage["input_tokens"], usage["output_tokens"], usage["cost_usd"]))
        con.commit()
        stats["processed"] += 1
    if dry_run:
        p = cfg["ai"]
        stats["est_cost_usd"] = round(stats["est_input_tokens"] * float(p["price_per_mtok_input"]) / 1e6
                                      + stats["would_send"] * 1500 * float(p["price_per_mtok_output"]) / 1e6, 4)
    stats.update(ai_calls=guard.calls, input_tokens=guard.in_tok, output_tokens=guard.out_tok,
                 cost_usd=round(guard.spent, 4))
    return stats
