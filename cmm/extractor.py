"""Document -> structured leads.

Two methods:
  * ai    - Anthropic API (claude-sonnet-5-5 by default), structured JSON output,
            cached per document text, cost logged and capped per run. Used when
            ANTHROPIC_API_KEY is set (environment or .env).
  * rules - deterministic matcher: finds watchlist companies and English or
            country-pack signal patterns, quoting the exact sentence. No
            translation, no inference. The baseline in evaluation, and (by
            default) what runs when there is no key.

Both outputs go through extract_schema.validate_payload, which drops anything
that is not backed by a verbatim quote from the document."""
from __future__ import annotations

import json
import re
from functools import lru_cache

from . import db
from .config import NO_KEY_MESSAGE, api_key, load_config
from .extract_schema import SIGNALS, json_schema, validate_payload
from .prefilter import fold
from .textextract import split_sentences

SYSTEM_PROMPT = """You extract commercial intelligence about companies and projects in critical minerals, metals, mining, processing and recycling from a single source document, for a metals financing and trading group. Documents can come from any country and any language.

Rules:
- Use only facts stated in the document. Do not use outside knowledge, do not guess, do not fill gaps. If a field is not stated, return an empty string (or "unknown" for enums, or an empty list).
- A signal may be true only if the document states it, and quote_original must then be an exact, verbatim, contiguous quote from the document in its original language (copy it character for character; one or two sentences). quote_english is your English translation of that quote (repeat the quote if it is already English).
- production_within_24m: true only if the document gives a production start date within 24 months of the document's own date.
- buys_target_commodity: true only if the document says the company buys or uses chrome ore/chromite, manganese ore, ferroalloys, coal, vanadium products, antimony or magnesium.
- feasibility_study_completed: true only if the document says a pre-feasibility study (PFS) or a definitive/bankable feasibility study (DFS/BFS) has been completed or its results released. A scoping study or PEA does not count.
- offtake_signed: true only if an offtake or sales agreement has been signed (binding or not; say which in the quote). Put the buyer's name in counterparty if stated.
- existing_debt_or_prepayment: true only if the document says the company has (or has just signed) a loan, credit facility, convertible note, bond, prepayment, stream or royalty financing. Put the lender's name in counterparty if stated.
- seeking_offtake is for offtake still being sought or negotiated, not one already signed.
- counterparty: only a name that appears in the document; otherwise empty.
- named_trading_partner: a named offtake buyer, trader or marketing partner stated in the document, else empty.
- stage: exploration (resource drilling, scoping/PEA), pfs (pre-feasibility done or under way), dfs (definitive/bankable feasibility done, not yet building), planned (non-mining plants planned), construction, operating, idea, or unknown.
- country, region, exchange and ticker: only as stated in the document.
- commodities: English names of metals/minerals the company produces, recovers or will produce (e.g. lithium, nickel, cobalt, copper, rare earths, chrome, manganese, magnesium, antimony, vanadium, tungsten, graphite, tin, tantalum, niobium, molybdenum, bismuth, silicon, coal).
- opportunity_types: choose from financing (needs capital), offtake (produces or will produce and may need buyers), supply (a buyer of chrome/manganese ore, coal, vanadium, antimony, magnesium or ferroalloys), feedstock (waste heaps, tailings or plants where recovery or sorting might add value), peer (relevant context only, e.g. a financier, trader or a company already tied up).
- One entry per company or project discussed in substance. Skip companies mentioned only in passing.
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


class CostCapReached(RuntimeError):
    pass


class CostGuard:
    """Tracks API spend in a run and refuses a call that could take it past the cap."""

    def __init__(self, limit_usd: float, cfg: dict | None = None):
        self.limit = limit_usd
        self.spent = 0.0
        self.calls = 0
        self.in_tok = 0
        self.out_tok = 0
        self.stopped = ""
        ai = (cfg or {}).get("ai") or {}
        self.p_in = float(ai.get("price_per_mtok_input", 0))
        self.p_out = float(ai.get("price_per_mtok_output", 0))
        self.est_out = int(ai.get("est_output_tokens_per_call", 2000))

    def estimate(self, chars: int) -> float:
        return ((chars // 3 + 1500) * self.p_in + self.est_out * self.p_out) / 1e6

    def can_spend(self, next_chars: int = 0) -> bool:
        return self.spent + (self.estimate(next_chars) if next_chars else 0.0) <= self.limit and self.spent < self.limit


def ai_extract_document(doc: dict, cfg: dict, guard: CostGuard) -> tuple[dict, dict]:
    """Call the API for one document. Returns (raw payload, usage dict)."""
    import anthropic

    ai = cfg["ai"]
    client = anthropic.Anthropic(api_key=api_key())
    leads, usage = [], {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}
    for i, chunk in enumerate(_chunks(doc["text"], int(ai["max_document_chars"]))):
        if not guard.can_spend(len(chunk)):
            guard.stopped = (f"cost cap reached: ${guard.spent:.2f} spent, next call estimated at "
                             f"${guard.estimate(len(chunk)):.2f}, cap ${guard.limit:.2f}")
            raise CostCapReached(guard.stopped)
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
@lru_cache(maxsize=8)
def _compiled(patterns_json: str) -> dict:
    pats = json.loads(patterns_json)
    return {k: [re.compile(p, re.IGNORECASE) for p in pats.get(k, [])] for k in SIGNALS}


def compiled_patterns(cfg: dict) -> dict:
    """English patterns from config.yaml plus every loaded pack's patterns."""
    return _compiled(json.dumps(cfg.get("rule_patterns") or {}, sort_keys=True))


def _amount_re(cfg: dict) -> re.Pattern:
    words = ["million", "billion", "bn", "m", "k"] + list(cfg.get("currency_words") or [])
    cur = ["usd", "us\\$", "a\\$", "c\\$", "\\$", "eur", "euro", "€", "£", "gbp", "zar", "r"] + [re.escape(w) for w in cfg.get("currency_words") or []]
    num = r"\d[\d\s.,]*"
    w = "|".join(re.escape(x) for x in words)
    c = "|".join(cur)
    return re.compile(rf"((?:(?:{c})\s?{num}\s*(?:{w})?)|(?:{num}\s*(?:{w})?\s*(?:{c})))(?![a-z])", re.IGNORECASE)


# Bump when the rule patterns change, so cached rule results are recomputed.
RULES_VERSION = "rules-v4"

BOILERPLATE_RE = re.compile(r"forward-looking|could cause actual results|risks? and uncertainties|safe harbor|"
                            r"cautionary (?:note|statement)|risk factors|undue reliance", re.IGNORECASE)


@lru_cache(maxsize=4096)
def _name_re(folded: str):
    """A company name or alias as a whole word: 'USAC' must not match 'USACE'."""
    return re.compile(r"(?<![a-z0-9])" + re.escape(folded) + r"(?![a-z0-9])")


def rules_extract_document(doc: dict, watchlist: list[dict], cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    pats = compiled_patterns(cfg)
    amount_re = _amount_re(cfg)
    text = doc["text"]
    ftext = fold(text)
    sentences = split_sentences(text)
    leads = []
    # Boilerplate never carries a signal (forward-looking statements, risk factors).
    sentences = [s for s in sentences if not BOILERPLATE_RE.search(s)]
    # A company's own filing (its ticker on the document) talks about the filer;
    # other companies it names are counterparties, so nothing is attributed to them.
    filer = None
    if doc.get("ticker"):
        tick = {t.strip().upper() for t in str(doc["ticker"]).split(";")}
        filer = next((w["id"] for w in watchlist
                      if tick & {t.strip().upper() for t in str(w.get("ticker") or "").split(";") if t.strip()}), None)
    for w in watchlist:
        if filer and w["id"] != filer:
            continue
        names = [w["name"]] + w.get("aliases", [])
        name_res = [_name_re(fold(n)) for n in names if len(n) > 3]
        found = [n for n in names if len(n) > 3 and _name_re(fold(n)).search(ftext)]
        if not found:
            continue
        own = [s for s in sentences if any(r.search(fold(s)) for r in name_res)]
        # Sentences directly after a company mention usually still concern it.
        idx = {i for i, s in enumerate(sentences) if s in own}
        near = [sentences[i] for i in sorted(idx | {i + 1 for i in idx}) if i < len(sentences)]
        signals = {}
        for key in SIGNALS:
            hit = None
            for s in near:
                if any(p.search(s) for p in pats[key]):
                    hit = s
                    break
            amount = ""
            if hit and key in ("grant_received", "raising_capital", "existing_debt_or_prepayment"):
                m = amount_re.search(hit)
                amount = m.group(1).strip() if m else ""
            signals[key] = {"value": bool(hit), "quote_original": hit[:400] if hit else "",
                            "quote_english": "", "amount": amount, "counterparty": ""}
        leads.append({
            "company": max(found, key=len), "country": "", "location": "", "region": "",
            "exchange": "", "ticker": "", "listing_status": "unknown", "what_it_does": "", "commodities": [],
            "feedstock": "", "stage": "unknown", "capacity": "", "named_trading_partner": "",
            "signals": signals, "opportunity_types": [], "summary": "",
        })
    return {"leads": leads}


# ---------------------------------------------------------------------------
# Orchestration with caching
# ---------------------------------------------------------------------------
def extract_pending(con, run_id: int, watchlist: list[dict], *, dry_run=False, method: str | None = None,
                    cfg: dict | None = None, log=print) -> dict:
    """Extract every pre-filtered document that has no cached result yet.

    method None: AI if a key is present; otherwise AI is skipped (with
    instructions) and, if ai.rules_when_no_key is true, the free rule-based
    matcher runs instead. Documents stay cached, so `extract` can be re-run
    later once a key is added, without fetching anything again."""
    cfg = cfg or load_config()
    have_key = api_key() is not None
    stats = {"processed": 0, "cache_hits": 0, "would_send": 0, "est_input_tokens": 0, "ai_skipped": ""}
    if method == "ai" and not have_key and not dry_run:
        log(NO_KEY_MESSAGE)
        stats.update(method="none", ai_skipped="no API key", ai_calls=0, input_tokens=0, output_tokens=0, cost_usd=0.0)
        return stats
    if method is None and not have_key:
        if not dry_run:
            log(NO_KEY_MESSAGE)
        stats["ai_skipped"] = "no API key"
        if not cfg["ai"].get("rules_when_no_key", True) and not dry_run:
            stats.update(method="none", ai_calls=0, input_tokens=0, output_tokens=0, cost_usd=0.0)
            return stats
    use_ai = method == "ai" or (method is None and have_key) or (dry_run and method != "rules")
    method_name = "ai" if use_ai else "rules"
    model = cfg["ai"]["model"] if use_ai else RULES_VERSION
    guard = CostGuard(float(cfg["ai"]["max_cost_per_run_usd"]), cfg)
    stats["method"] = method_name
    docs = con.execute("SELECT * FROM documents WHERE prefilter_pass=1 ORDER BY id").fetchall()
    for d in docs:
        d = dict(d)
        cached = con.execute("SELECT id FROM extractions WHERE document_id=? AND method=? AND model=? AND doc_sha=?",
                             (d["id"], method_name, model, d["sha256"])).fetchone()
        if cached:
            stats["cache_hits"] += 1
            continue
        if dry_run:
            stats["would_send"] += 1
            stats["est_input_tokens"] += len(d["text"]) // 3 + 1500
            continue
        try:
            if use_ai:
                raw, usage = ai_extract_document(d, cfg, guard)
            else:
                raw, usage = rules_extract_document(d, watchlist, cfg), {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}
        except CostCapReached as e:
            log(f"stopped: {e}. Remaining documents stay cached for the next run.")
            stats["stopped"] = str(e)
            break
        payload, rejected = validate_payload(raw, d["text"])
        if not use_ai:  # results from older rule sets are superseded
            con.execute("DELETE FROM extractions WHERE document_id=? AND method='rules' AND model<>?", (d["id"], model))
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
                                      + stats["would_send"] * int(p.get("est_output_tokens_per_call", 2000))
                                      * float(p["price_per_mtok_output"]) / 1e6, 4)
        stats["cap_usd"] = float(p["max_cost_per_run_usd"])
    stats.update(ai_calls=guard.calls, input_tokens=guard.in_tok, output_tokens=guard.out_tok,
                 cost_usd=round(guard.spent, 4))
    return stats
