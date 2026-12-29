"""The country briefing, v2: six pages at most, then an appendix, as PDF and Word
with the same words. Everything comes from the database: scores, accepted claims
and trade figures. No company, fact or number is written in this file.

    generate(country, draft=None) -> [pdf, docx, email .docx, email .txt]

A country without scored opportunities still gets the older note (country_note.py)."""
from __future__ import annotations

import re
import tempfile
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .. import db, scoring, store
from ..config import country_code, country_name, load_config, pack_for, resolve
from ..curated import opportunity_details, sync_curated
from ..market import trade_view
from . import chart
from .facts import (_stems, MARKS, OUR_VIEW, VIEW_SOURCE, Fit, Notes, Source, day, numbers_known, plain, quote, read_fit, said, sentence,
                    supporting, view)
from .layout_docx import write_docx
from .layout_pdf import fits, write_pdf

FIXED_PAGES = 3                           # summary, market, what we would not pursue
RISK_FIELDS = ("insolvency_or_restructuring", "existing_debt_or_prepayment", "existing_trading_partner", "offtake_signed")
SIZE_FIELDS = ("capacity", "purchase_volume")
FUNDING_FIELDS = ("development_bank_funding", "grant_received", "raising_capital", "financing_need", "funding_gap")
_HEDGE = re.compile(r"\b(may|might|could|probably|likely|mostly|our judgement|our inference|our general knowledge)\b", re.I)
_SENTENCES = re.compile(r"(?<=[.?!])\s+(?=[^\W\d_])")


@dataclass
class Lead:
    """One opportunity with everything the reports need."""
    score: object
    opp: dict
    details: dict
    claims: list[dict]                    # accepted, and cited by the opportunity
    market: list[dict]                    # those about the country's market, not the company
    page: int = 0
    trimmed: int = 0

    @property
    def best(self):
        return next(b for b in self.score.businesses if b.business == self.score.best_business)

    @property
    def range(self) -> str:
        return f"{self.score.low:.0f} to {self.score.high:.0f}"


@dataclass
class Report:
    """What one run knows, and what it left out."""
    con: object
    cfg: dict
    code: str
    today: date
    accepted: dict[int, dict]
    leads: list[Lead]                     # in the scorer's order
    left_out: list[str] = field(default_factory=list)

    @property
    def set(self) -> dict:
        return self.cfg["briefing"]

    @property
    def country(self) -> str:
        return country_name(self.cfg, self.code)

    def business(self, key: str) -> str:
        return self.cfg["rubric"]["businesses"][key]["label"]

    def ok(self, text: str) -> bool:
        """False for a text that must not be in any report."""
        bad = next((p for p in self.set["blocked_phrases"] if p.lower() in (text or "").lower()), None)
        if bad:
            self.omit(f"holds the blocked phrase '{bad}'", text)
        return bool(text) and not bad

    def omit(self, why: str, text: str) -> None:
        line = f"{why}: {text}"
        if line not in self.left_out:
            self.left_out.append(line)

    @property
    def main(self) -> list[Lead]:
        """Leads the scorer allows on the main list, best first. Never filled up with others."""
        return [l for l in self.leads if l.score.main_list and not l.opp["not_recommended"]][:int(self.set["max_leads"])]

    @property
    def ideas(self) -> list[Lead]:
        """Held leads that rank well. Stopped, parked and advised-against leads are not ideas."""
        return [l for l in self.leads if not l.score.main_list and not l.opp["not_recommended"] and 0 < l.score.rank <= int(self.set["ideas_max_rank"])
                and l.score.low > 0 and l.opp["pipeline_status"] not in ("Rejected", "Parked")
                and not any(g.outcome == "stop" for g in l.best.gates)][:int(self.set["max_ideas"])]

    @property
    def against(self) -> list[Lead]:
        return [l for l in self.leads if l.opp["not_recommended"]]


def collect(con, cfg: dict, code: str, today: date) -> Report:
    accepted = {c["id"]: c for c in store.list_claims(con)}           # accepted only
    rep = Report(con, cfg, code, today, accepted, [])
    by_ref = {c["evidence_ref"]: c for c in accepted.values() if c["evidence_ref"]}
    opps = {o["id"]: o for o in store.list_opportunities(con) if o["country"] == code}
    kinds = {e["id"]: e["kind"] for e in store.list_entities(con)}
    for s in scoring.score_opportunities(con, cfg, today=today):
        o = opps.get(s.opportunity_id)
        if o is None:
            continue
        claims = [by_ref[r] for r in o["evidence_refs"] or [] if r in by_ref]
        claims += [accepted[i] for i in s.claim_ids if i in accepted and accepted[i] not in claims]
        claims = [c for c in claims if rep.ok(c["statement"] or c["quote_english"] or c["quote_original"])]
        rep.leads.append(Lead(s, o, opportunity_details(con, o["id"]), claims, [c for c in claims if kinds.get(c["entity_id"]) == "other"]))
    return rep


# ---------------------------------------------------------------- pieces of text
def first_sentence(text: str) -> str:
    """Up to the first full stop that ends a sentence. "Sp. z o.o." does not end one."""
    return sentence(re.split(r"(?<=[^\W\d_]{4}[.?!])\s+(?=[^\W\da-z_])", " ".join(text.split()))[0])


def stop(title: str) -> str:
    """The full stop after a title, unless it ends in a mark of its own."""
    return "" if title[-1:] in ".?!" else "."


def curated(rep: Report, text: str, claims: list[dict]) -> str:
    """A question or next step, if it holds no number that the claims do not hold."""
    if not rep.ok(text):
        return ""
    if not numbers_known(text, claims):
        rep.omit("holds a number that no cited claim holds", text)
        return ""
    return " ".join(text.split())


def asks(rep: Report, lead: Lead) -> list[str]:
    out = [lead.opp["first_question"], *(lead.details.get("questions") or [])]
    kept: list[str] = []
    for q in filter(None, (curated(rep, q, lead.claims) for q in out if q)):
        if not any(same_question(q, k) for k in kept):
            kept.append(q)
    return kept


def same_question(a: str, b: str) -> bool:
    """True if `a` asks nothing that `b` does not."""
    x, y = _stems(a), _stems(b)
    return a == b or len(x) >= 3 and len(x & y) >= 0.7 * len(x)


def step(rep: Report, lead: Lead) -> str:
    return curated(rep, lead.details.get("next_step") or "", lead.claims) or "Put the first question above to the company."


def strongest(lead: Lead, fit: Fit, notes: Notes) -> list:
    """The strongest reason against, as the scorer gives it, with its notes."""
    if fit.against:
        return [r for c in fit.against for r in [*said(c, notes), " "]][:-1]
    gate = next((g for g in lead.best.gates if g.reason and g.reason == fit.against_text), None)
    ids = [i for i in gate.claim_ids if i in notes.accepted] if gate else []
    text = sentence(fit.against_text[:1].upper() + fit.against_text[1:]) or "The scorer gives no reason. Read the evidence before relying on that."
    if ids:
        return [text, " ", ("ref", sorted({notes.claim_number(notes.accepted[i]) for i in ids}))]
    return view(text, notes)


def risks(rep: Report, lead: Lead, fit: Fit, used: set[int], notes: Notes, most: int = 99) -> list[list]:
    """Claims that speak against the lead, printed in the claims' own words. The curated
    list of risks chooses them; a risk that no claim covers is printed only if it is worded as an opinion."""
    out, chosen, views = [], [c for c in lead.claims if c["field"] in RISK_FIELDS or c["field"] == "expansion_plan" and c["assertion"] == "planned"], []
    for text in lead.details.get("risks") or []:
        c = supporting(text, lead.claims)
        if c:
            chosen.append(c)
        elif rep.ok(text):
            if _HEDGE.search(text) and not re.search(r"\d", text):
                views.append(re.sub(r"\s*\(our general knowledge[^)]*\)", "", text))
            else:
                rep.omit("a risk that no cited claim clearly covers", text)
    for c in chosen:
        if c["id"] not in used and len(out) < most:
            used.add(c["id"])
            runs = said(c, notes)
            out.append(["Planned, a point to consider: ", *runs] if c["assertion"] == "planned" else runs)
    return out + [view(v, notes) for v in views[:max(0, most - len(out))]]


def size(lead: Lead, used: set[int], notes: Notes, most: int = 99) -> list[list]:
    inputs = lead.opp["inputs"] or {}
    known = any((inputs.get(k) or {}).get("value") for k in ("position_usd_m", "funding_need_usd_m", "ticket_usd_m", "working_capital_usd_m"))
    out = [["What the sources give, for scale:"]] if known else [["The size of a possible deal is not known. For scale:"]]
    funding = lead.score.best_business == "xcelsior"          # sums raised or lent say something about a lender's deal, not about a trade
    for c in lead.claims:
        sized = c["field"] in SIZE_FIELDS or c["value_num"] and (c["value_currency"] or c["value_unit"]) or c in lead.market
        if len(out) <= most and sized and c["field"] not in RISK_FIELDS and (funding or c["field"] not in FUNDING_FIELDS):
            used.add(c["id"])
            out.append(said(c, notes))
    return out if len(out) > 1 else [["Not known. No source we read gives tonnes, a price or a sum."]]


def why(rep: Report, lead: Lead, fit: Fit, notes: Notes) -> list:
    """Why the material suits the business, or plainly that it is not on its list."""
    name = rep.business(lead.score.best_business)
    out = [r for t in fit.reasons for r in [*t, " "]][:-1]
    if not any(not isinstance(r, str) for r in out):          # no published list was cited
        fitness = next((c for c in lead.best.criteria if c.key == "commodity_fit"), None)
        material = ", ".join(lead.details.get("commodity") or []) or "the material"
        text = f"{material[:1].upper() + material[1:]} is not on the lists of materials that {name} publishes." if fitness and fitness.known and not fitness.low else \
            f"The fit is not settled. The evidence does not name a material that is on the published list of {name}."
        out = [*view(text, notes), " ", *out]
    others = [f"{rep.business(b.business)} {b.low:.0f} to {b.high:.0f}" for b in lead.score.businesses
              if b.business in (lead.opp["businesses"] or []) and b.business != lead.score.best_business]
    return out + ([f" Also scored for {'; '.join(others)}."] if others else [])


# ---------------------------------------------------------------- the pages
def lead_page(rep: Report, lead: Lead, number: str, level: int, notes: Notes) -> list:
    """`level` 0 prints everything; each step up prints less, risks last."""
    s, o = lead.score, lead.opp
    fit = read_fit(s.why_it_fits, lead.claims, notes)
    key = [c for c in fit.key if c not in fit.against][:3] or lead.claims[:2]
    used = {c["id"] for c in [*key, *fit.against]}
    about = [("b", rep.business(s.best_business)), f". Score {lead.range} out of 100 ({lead.best.band.lower()})."]
    if lead.details.get("commodity"):
        about.append(f" Material: {', '.join(lead.details['commodity'])}.")
    if lead.details.get("region"):
        about.append(f" Region: {lead.details['region']}.")
    out = [("h1", f"{number}{o['title']}"), ("small", about), ("h2", "What it is"),
           ("p", [r for c in key for r in [*said(c, notes), " "]][:-1] or ["No accepted fact describes it yet."])]
    if level < 3 and (q := next(filter(None, (quote(c, notes) for c in key if (c["quote_lang"] or "en") != "en")), None)):
        out.append(("p", q))
    against = strongest(lead, fit, notes)
    sizes = size(lead, used, notes, 3 if level > 3 else 99)
    risk = risks(rep, lead, fit, used, notes, 4 if level > 5 else 99)
    rest = [c for c in lead.claims if c["id"] not in used]
    keep = [99, 6, 5, 4, 3, 2, 2, 1][level]
    if rest:
        out += [("h2", "The evidence"), ("bullets", [said(c, notes) for c in rest[:keep]])]
    out += [("h2", f"Why it may fit {rep.business(s.best_business)}"), ("p", why(rep, lead, fit, notes))]
    out += [("h2", "Rough size"), ("p", sizes[0]) if len(sizes) == 1 else ("bullets", sizes[1:])]
    if len(sizes) > 1:
        out.insert(-1, ("p", sizes[0]))
    unchecked = [g.label.lower() for g in lead.best.gates if g.outcome == "not_checked"]
    if unchecked:
        risk.append([f"Not checked yet: {', '.join(unchecked)}. Check before any contact."])
    out += [("h2", "Risks"), ("p", [("b", "Strongest reason against: "), *against])]
    if risk:
        out.append(("bullets", risk))
    gaps = [u for u in lead.details.get("unknowns") or [] if curated(rep, u, lead.claims)] or s.unknowns
    out += [("h2", "Questions to ask"), ("bullets", [[q] for q in asks(rep, lead)[:5 if level < 5 else 3]] or [[u] for u in s.unknowns[:3]])]
    if level < 6 and gaps:
        out.append(("p", [("b", "Still unknown: "), " ".join(sentence(g) for g in gaps[:4 if level < 4 else 2])]))
    out += [("h2", "Next step"), ("p", step(rep, lead))]
    lead.trimmed = max(0, len(rest) - keep)
    return out


def summary_page(rep: Report, level: int, notes: Notes) -> list:
    main, ideas = rep.main, rep.ideas
    fewest, bands = int(rep.set["min_leads_expected"]), {l.best.band for l in main}
    n = len(main)
    words = ["No", "One", "Two", "Three", "Four", "Five"]
    count = words[n] if n < len(words) else str(n)
    if n == 0:
        lead_in = "No opportunity in our records is well enough supported to put forward today. We say so rather than fill the page. The ideas below need a check first."
    else:
        lead_in = f"{count} {'opportunity has' if n == 1 else 'opportunities have'} enough evidence to discuss."
        if n < fewest:
            lead_in += f" We looked for at least {words[fewest].lower() if fewest < len(words) else fewest} and did not find them, so the list is short."
        top = rep.cfg["rubric"]["bands"][0]
        ready = [l for l in main if l.score.low >= float(top["min"])]
        lead_in += (" None is ready for a deal, and being on this list is not advice to deal. Each is a question worth asking." if not ready else
                    " Being on this list is not advice to deal. Read the strongest reason against each one.")
        if n > 1 and main[0].score.rank_high >= main[1].score.rank:
            lead_in += " The first two score too close together to say which is better."
    out = [("title", f"{rep.country}: openings in metals and minerals"),
           ("sub", f"Briefing note, {rep.today.day} {rep.today:%B %Y}. Based on public sources only."), ("p", lead_in)]
    if main:
        rows = []
        for i, l in enumerate(main, 1):
            fit = read_fit(l.score.why_it_fits, l.claims, notes.copy())
            key = [c for c in fit.key if c not in fit.against] or l.claims
            rows.append([[("b", f"{i}. {l.opp['title']}"), f"{stop(l.opp['title'])} {rep.business(l.score.best_business)}. Page\u00a0{l.page}."], [l.range],
                         said(key[0], notes) if key else ["No accepted fact yet."], strongest(l, fit, notes), [(asks(rep, l) or l.score.unknowns or [""])[0]]])
        out += [("h2", f"The {count.lower()} best supported openings" if n > 1 else "The best supported opening"),
                ("table", ["Opportunity and business", "Score", "What we know", "Strongest reason against", "First question"], rows, [.23, .10, .24, .23, .20])]
    shown = ideas[:max(1, len(ideas) - max(0, level - 1))]
    if shown:
        rows = []
        for l in shown:
            why = " ".join(first_sentence(h) for h in l.score.held_because[:1])
            rows.append([[("b", l.opp["title"]), f"{stop(l.opp['title'])} {rep.business(l.score.best_business)}."], [l.range], [why], [(asks(rep, l) or l.score.unknowns or [""])[0]]])
        out += [("h2", "Ideas to check first"),
                ("p", "These score well enough to notice, but a basic fact is missing. They are not on the list above, and nobody should act on them yet."),
                ("table", ["Idea and business", "Score", "Why it is held back", "Ask first"], rows, [.29, .10, .35, .26])]
    if level < 1:
        glance = []
        if text := market_line(rep, notes):
            glance.append(text)
        if rep.against:
            glance.append(["We would not pursue: " + "; ".join(l.opp["title"][:1].lower() + l.opp["title"][1:] if l.opp["title"].split()[0].lower() in _LOWER else l.opp["title"] for l in rep.against) + "."])
        if glance:
            out += [("h2", "Also in this note"), ("bullets", glance)]
    out.append(("small", ["How to read this. The score runs from 0 to 100. The low figure counts everything unknown as nothing, the high figure counts it as full "
                          "marks, so a wide range means that we know little. ", ("mark", MARKS["inferred"]), " is our own deduction. ", ("mark", MARKS["unverified"]),
                          " was seen only in a search summary or could not be confirmed. ", ("mark", OUR_VIEW), " is judgement without a source. All other "
                          "facts are stated by the source in the note. “We” is the researcher, not any of the companies named."]))
    return out


_LOWER = {"bulk", "corporate", "manganese", "vanadium", "chromite", "recovery", "sales"}


def _trade(rep: Report, code: str) -> dict | None:
    v = trade_view(rep.con, str(code), rep.code, cfg=rep.cfg)
    return v if v["years"] and (v["by_origin"] or v["by_dispatch"]) else None


def _trade_notes(views: list[dict], year: str, notes: Notes) -> dict[str, int]:
    """One note for each of the two data services."""
    out = {}
    for basis, name in (("origin", "UN Comtrade, imports by country of origin"), ("dispatch", "Eurostat Comext, imports by country of dispatch")):
        cells = [r for v in views for r in v["by_" + basis] if r["period"] == year]
        if cells:
            codes = ", ".join(v["hs_code"] for v in views if any(r["period"] == year for r in v["by_" + basis]))
            out[basis] = notes.number(Source(f"{name}, customs codes {codes}, year {year}", cells[0]["source_url"], "", max(c["accessed_date"] for c in cells),
                                             "statistics", "stated", "part provisional" if any(c["provisional"] for c in cells) else ""))
    return out


def _tops(view: dict, basis: str, year: str, n: int = 1) -> list[dict]:
    rows = [r for r in view["by_" + basis] if r["period"] == year and r["usable"] and r["share_pct"] is not None]
    return sorted(rows, key=lambda r: -(r["quantity_t"] or 0))[:n]


def _world(view: dict, basis: str, year: str) -> dict:
    return view["totals"][basis].get(year, {}).get("WORLD") or {}


def _label(rep: Report, code: str) -> str:
    return next((t["label"] for t in rep.set["trade_table"] if str(t["code"]) == str(code)), f"customs code {code}")


def market_line(rep: Report, notes: Notes) -> list | None:
    """The one trade fact that a director should know."""
    v = _trade(rep, rep.set["chart_code"])
    if not v:
        return None
    year = v["years"][-1]
    a, b, world = _tops(v, "origin", year), _tops(v, "dispatch", year, 2), _world(v, "origin", year)
    if not a or not b or not world.get("quantity_t"):
        return None
    refs = _trade_notes([v], year, notes)
    share = sum(r["share_pct"] for r in b)
    return [f"{_label(rep, v['hs_code'])}: {rep.country} imported about {world['quantity_t']:,.0f} tonnes in {year}. By origin, {a[0]['share_pct']:.0f}% came from "
            f"{a[0]['partner']}. By dispatch, {share:.0f}% was sent from {' and '.join(r['partner'] for r in b)}. ", ("ref", sorted(refs.values()))]


def market_page(rep: Report, level: int, notes: Notes, picture: Path) -> list:
    out = [("h1", "Market context: what the trade data show")]
    views = [v for t in rep.set["trade_table"] if (v := _trade(rep, t["code"]))]
    if not views:
        return [*out, ("p", f"No trade figures for {rep.country} are in the database, so we show none.")]
    year = max(v["years"][-1] for v in views)
    out.append(("p", "Two official sources count the same goods in two ways. Origin is where the goods were mined or made. Dispatch is the EU state they were sent "
                     "from, or the origin if they came from outside the EU. We show both and never add them."))
    v = _trade(rep, rep.set["chart_code"])
    if v:
        refs = sorted(_trade_notes([v], year, notes).values())
        label = _label(rep, v["hs_code"])
        if line := market_line(rep, notes.copy()):
            out.append(("p", [*line[:-1], ("ref", refs)]))
        rows = chart.rows_for_chart(v, year)
        made = chart.draw(rows, picture, highlight=rep.set["highlight_origin"])
        if made:
            described = "; ".join(f"{r[1]}: {r[2]:,.0f} t by origin, {r[3]:,.0f} t by dispatch" for r in rows)
            out += [("h2", [f"{label} into {rep.country}, tonnes, {year} ", ("ref", refs)]), ("chart", made, described)]
        sa = next((x for x in v["south_africa"] if x["period"] == year), None)
        if sa and sa["origin"]["quantity_t"] and sa["dispatch"]["quantity_t"] is not None:
            out.append(("p", [f"South African material is already here: {sa['origin']['quantity_t']:,.0f} tonnes by origin. Only {sa['dispatch']['quantity_t']:,.0f} tonnes came "
                              "direct. ", ("ref", refs), " So a new supplier would mostly have to replace a trading hub, not another mine. ", ("mark", OUR_VIEW), " ",
                              ("ref", [notes.number(VIEW_SOURCE)])]))
    refs = _trade_notes(views, year, notes)
    first = min(v["years"][0] for v in views)

    def tonnes(view, basis, y):
        w = _world(view, basis, y)
        t = w.get("quantity_t")
        return "no weight given" if w and t is None else "no data" if not w else "not usable" if not w["usable"] else f"{t:,.0f}" if t >= 1 else f"{t:.2f}"

    def top(view, basis):
        r = _tops(view, basis, year)
        return f"{r[0]['partner']} {r[0]['share_pct']:.0f}%" if r else "no data"

    def money(view, basis):
        w = _world(view, basis, year)
        return f"{w['value'] / 1e6:,.1f}" if w.get("value") else "no data"

    head = ["Product", f"Tonnes {first}, by origin", [f"Tonnes {year}, by origin ", *_one(refs, "origin")], [f"Tonnes {year}, by dispatch ", *_one(refs, "dispatch")],
            "USD m, by origin", "EUR m, by dispatch", "Largest origin", "Largest sender"]
    rows = [[[_label(rep, x["hs_code"])], [tonnes(x, "origin", first)], [tonnes(x, "origin", year)], [tonnes(x, "dispatch", year)], [money(x, "origin")],
             [money(x, "dispatch")], [top(x, "origin")], [top(x, "dispatch")]] for x in views]
    out += [("h2", f"Main products, {rep.country}, {year}"), ("table", head, rows, [.17, .1, .1, .13, .09, .1, .16, .15])]
    warn = [w for x in views[:1] for w in x["warnings"] if "provisional" not in w and "do not add" not in w.lower() and not w.startswith(year)]
    clean = []
    for w in warn[:3 if level < 2 else 1]:
        inferred = "[inferred]" in w
        t = sentence(w.replace(" [inferred]", "").replace("[inferred]", ""))
        clean.append([t, " ", ("mark", MARKS["inferred"]), " ", ("ref", [notes.number(VIEW_SOURCE)])] if inferred else [t])
    clean.append(["Imports are not open demand. Much of this trade is probably under contract already. ", ("mark", OUR_VIEW), " ",
                  ("ref", [notes.number(VIEW_SOURCE)])])
    return [*out, ("h2", "Read with care"), ("bullets", clean)]


def _one(refs: dict, basis: str) -> list:
    return [("ref", [refs[basis]])] if basis in refs else []


def against_page(rep: Report, level: int, notes: Notes) -> list:
    out = [("h1", "What we would not pursue, and why")]
    if not rep.against:
        return [*out, ("p", "Nothing in our records is marked as advised against. That means only that we have not ruled anything out.")]
    out.append(("p", "We looked at these and advise against them today. The reasons can change."))
    for l in rep.against:
        out += [("h2", l.opp["title"]), ("p", reasons_against(rep, l, notes))]
        after = curated(rep, l.details.get("next_step") or "", l.claims)
        if level < 1 and len(after.split()) > 1:
            out.append(("p", [("b", "Next step: "), sentence(after)]))
    return out


def reasons_against(rep: Report, lead: Lead, notes: Notes) -> list:
    """The curator's reason, sentence by sentence, each tied to its claim. A sentence with no claim behind it is marked as our view."""
    out: list = []
    for t in _SENTENCES.split(" ".join(lead.opp["not_recommended"].split())):
        if not curated(rep, t, lead.claims):
            continue
        backing = [c for c in lead.claims if (m := supporting(t, [c])) or numbers_known(t, [c]) and re.search(r"\d", t)]
        whole = [c for c in backing if numbers_known(t, [c])]
        best = supporting(t, whole or backing)
        chosen = [best] if best and numbers_known(t, [best]) else backing
        covered = {w for c in chosen for w in _stems(f"{c['statement']} {c['quote_english']}")}
        for c in lead.claims:                                 # one sentence can rest on two facts: cite both
            new = (_stems(t) & _stems(f"{c['statement']} {c['quote_english']}")) - covered
            if chosen and c not in chosen and len(new) >= 2:
                chosen, covered = [*chosen, c], covered | new
        if out:
            out.append(" ")
        if chosen and numbers_known(t, chosen):
            marks = sorted({MARKS[c["label"]] for c in chosen if c["label"] in MARKS})
            out += [sentence(t), *[x for m in marks for x in (" ", ("mark", m))], " ", ("ref", sorted({notes.claim_number(c) for c in chosen}))]
        else:
            out += view(t, notes)
    return out or [lead.opp["title"] + " is marked as advised against. The reason could not be tied to a source, so it is not printed."]


# ---------------------------------------------------------------- the appendix
def appendix(rep: Report, notes: Notes, letter: str) -> list:
    """Ranked list, method and sources. This part may run over several pages."""
    rub = rep.cfg["rubric"]
    rows = []
    for l in rep.leads:
        s = l.score
        state = (f"Page {l.page}" if l.page else "Qualifies, not shown for space") if s.main_list and not l.opp["not_recommended"] else \
            "Advised against" if l.opp["not_recommended"] else "Held. " + (first_sentence(s.held_because[0]).removeprefix("Held after review ").replace("(our view): ", "Our view: ", 1) if s.held_because else "")
        spread = f"{s.rank} ({s.rank_low} to {s.rank_high})" if s.rank else "not ranked"
        rows.append([[spread], [l.opp["title"]], [rep.business(s.best_business)], [f"{s.low:.0f}"], [f"{s.high:.0f}"], [state]])
    out = [("h1", f"Appendix {letter}. Full ranked list"),
           ("p", f"Ranked by the low score. The brackets show the best and worst rank when the weights move by {float(rub['stability']['swing']):.0%}."),
           ("table", ["Rank", "Opportunity", "Best fit", "Low", "High", "Status"], rows, [.13, .29, .13, .065, .065, .32])]
    crit = sorted(rub["criteria"].values(), key=lambda c: -c["weight"])
    f = {k: float(v) for k, v in rub["evidence_factor"].items()}
    out += [("h1", f"Appendix {chr(ord(letter) + 1)}. Method, in plain words"), ("bullets", [
        [f"Each opportunity is scored from 0 to 100 for each of the {len(rub['businesses'])} businesses it could fit. The best business sets its rank."],
        [f"{len(crit)} things count, with these weights: " + ", ".join(f"{c['label'].lower()} {c['weight']:g}" for c in crit) + ". The weights are our proposal. No public source gives them."],
        [f"Points are cut by the strength of the evidence. A register entry or filing counts in full, a full document {f['full_document']:.0%}, a news article "
         f"{f['news_article']:.0%}, a search summary {f['search_summary']:.0%}. If we only inferred the fact, it counts {float(rub['inferred_factor']):.0%} of that."],
        ["What we do not know counts as nothing in the low score and as full marks in the high score."],
        ["A lead is held off the main list if the company is not identified in a register, if no full document was read, if no source states a commercial reason, or if "
         "sources conflict, or if a review found a strong objection. Insolvency or a sanctions finding stops it."],
        ["“Not checked” means that nobody has looked. It is not a pass."],
        [f"Old facts expire, most after {rub['expiry']['default']['months']} months or sooner. One event counts once."],
        ["Trade figures come from official statistics. Imports by origin and by dispatch are never added together."],
        ["Facts were gathered with the help of AI tools and Polish quotes were translated by machine. A person should open each source before relying on it."],
    ]), ("h1", f"Appendix {chr(ord(letter) + 2)}. Sources")]
    byurl: dict[str, tuple[str, list[int]]] = {}
    for n, s in enumerate(notes.items, 1):
        if s.level != "opinion":
            byurl.setdefault(s.url or s.name, (s.name, []))[1].append(n)
    out.append(("p", "The numbers are those of the notes. Each note gives the dates, the strength of the evidence and whether the source states the fact."))
    for url, (name, ns) in byurl.items():
        out.append(("source", [f"[{', '.join(map(str, ns))}] {name.rstrip('.')}. ", ("link", url, url)] if url != name else [f"[{', '.join(map(str, ns))}] {name}."]))
    return out


# ---------------------------------------------------------------- putting it together
def fit_page(notes: Notes, make, levels: int = 8, log=None) -> list:
    """Print as much as one page holds. `make(level, notes)` returns blocks."""
    for level in range(levels):
        trial = notes.copy()
        blocks = make(level, trial)
        blocks = [*blocks, ("notes", trial.end_page())]
        if fits(blocks):
            break
    else:
        if log is not None:
            log.append("a page is too long even in its shortest form and runs over: " + plain(blocks[0][1]))
    notes.items, notes.page, notes.printed = trial.items, trial.page, trial.printed
    return blocks


def build_pages(rep: Report, workdir: Path) -> tuple[list[list], int, Notes]:
    """(pages, how many come before the appendix, notes)."""
    notes = Notes(rep.accepted)
    main = rep.main
    room = max(0, int(rep.set["max_main_pages"]) - FIXED_PAGES)
    front, back = main[:room], main[room:]
    count = FIXED_PAGES + len(front)
    for i, l in enumerate(front):
        l.page = 2 + i
    for i, l in enumerate(back):
        l.page = count + 1 + i
    pages = [fit_page(notes, lambda lv, n: summary_page(rep, lv, n), log=rep.left_out)]
    for i, l in enumerate(front, 1):
        pages.append(fit_page(notes, lambda lv, n: lead_page(rep, l, f"{i}. ", lv, n), log=rep.left_out))
    pages.append(fit_page(notes, lambda lv, n: market_page(rep, lv, n, workdir / "chart.png"), log=rep.left_out))
    pages.append(fit_page(notes, lambda lv, n: against_page(rep, lv, n), log=rep.left_out))
    for i, l in enumerate(back, len(front) + 1):
        pages.append(fit_page(notes, lambda lv, n: lead_page(rep, l, f"Appendix A. {i}. ", lv, n), log=rep.left_out))
    pages.append(appendix(rep, notes, "B" if back else "A"))
    for l in main:
        if l.trimmed:
            rep.left_out.append(f"no room on the page for {l.trimmed} more fact(s) about: {l.opp['title']}")
    return pages, count, notes


def options(cfg: dict, draft: bool | None) -> dict:
    bc = cfg["briefing"]
    return {"footer": bc["footer"], "draft": bc["draft_text"] if (bc["draft_watermark"] if draft is None else draft) else "", "author": bc["author"]}


def reports_dir(cfg: dict, out_dir: str | Path | None = None) -> Path:
    out = resolve(str(out_dir or cfg["briefing"]["reports_dir"]))
    out.mkdir(parents=True, exist_ok=True)
    return out


def file_stem(cfg: dict, code: str) -> str:
    bp = (pack_for(cfg, code) or {}).get("briefing") or {}
    return bp.get("file_stem") or f"{country_name(cfg, code).replace(' ', '_')}_Briefing"


def generate_v2(con, cfg: dict, code: str, *, draft: bool | None = None, out_dir=None, today: date | None = None) -> list[Path]:
    from .email import write_email

    today = today or date.today()
    rep = collect(con, cfg, code, today)
    out, opts = reports_dir(cfg, out_dir), options(cfg, draft)
    stem = f"{file_stem(cfg, code)}_v2_{today:%Y-%m-%d}"
    with tempfile.TemporaryDirectory() as tmp:
        pages, _, notes = build_pages(rep, Path(tmp))
        title = plain(pages[0][0][1])
        made = [write_pdf(pages, out / f"{stem}.pdf", title=title, **opts), write_docx(pages, out / f"{stem}.docx", title=title, **opts)]
    made += write_email(rep, out / f"{stem}_email", **opts)
    write_checks(rep, notes, out / f"{stem}_private_checks.md")
    return made


def write_checks(rep: Report, notes: Notes, path: Path) -> Path:
    """For the user only: what to look at before sending, and what was left out."""
    weak = [c for i, c in rep.accepted.items() if i in notes.printed and c["label"] != "stated"]
    lines = ["# Check before sending (private, not part of the briefing)", "", "## Inferred or unverified facts that are printed", ""]
    lines += [f"- [{c['label']}] {c['statement']} {c['source_url']}" for c in weak] or ["- none"]
    lines += ["", "## Left out of the reports, and why", ""] + ([f"- {t}" for t in rep.left_out] or ["- nothing"])
    lines += ["", "## Every source to open once", ""] + [f"- [{n}] {s.name} {s.url}" for n, s in enumerate(notes.items, 1) if s.url]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def generate_email(country: str = "poland", draft: bool | None = None, out_dir: str | None = None) -> list[Path]:
    """Only the email version, for a country with scored opportunities."""
    from .email import write_email

    cfg = load_config()
    code, con, today = country_code(cfg, country), db.connect(), date.today()
    sync_curated(con, cfg)
    return write_email(collect(con, cfg, code, today), reports_dir(cfg, out_dir) / f"{file_stem(cfg, code)}_v2_{today:%Y-%m-%d}_email", **options(cfg, draft))


def generate(country: str = "poland", draft: bool | None = None, out_dir: str | None = None) -> list[Path]:
    cfg = load_config()
    code = country_code(cfg, country)
    con = db.connect()
    sync_curated(con, cfg)
    if any(o["country"] == code for o in store.list_opportunities(con)):
        return generate_v2(con, cfg, code, draft=draft, out_dir=out_dir)
    from .country_note import generate as older_note

    return older_note(country=country, draft=draft, out_dir=out_dir)
