"""Scores each opportunity from 0 to 100, separately for the four businesses.

    score_opportunities(con, cfg, *, weights=None, today=None) -> [OpportunityScore], best first
    score_opportunity(con, id, cfg, ...) -> OpportunityScore

Every rule, weight, cap and expiry time is in config/scoring.yaml -> rubric.
How it works:
1. Collect the accepted claims about the company and those the opportunity cites.
2. Set aside what is out of date, overruled by better or newer evidence, or in conflict.
3. Each rule finds its value in a curated input or a claim. A rule with no usable
   evidence is unknown: nothing in the low score, full marks in the high score.
4. One real event earns points under one rule only, where it is worth most.
5. Gates cap, stop or hold. They never add.

The end of this file holds the old model (score_lead), still used by
leads.build_leads until the dashboard and the briefings have moved over."""
from __future__ import annotations

import calendar
import itertools
import json
import random
import re
from dataclasses import dataclass, field, replace
from datetime import date

from . import store
from .claim_fields import SPECS
from .config import load_config
from .score_model import BusinessScore, CriterionScore, GateResult, OpportunityScore
from .scoring_links import OTHER, OWN, PARENT, PARTNER, PROJECT, SUBSIDIARY, identity, related, trouble_kind, words_for

LEVEL_LABELS = {"register_filing": "register or filing", "full_document": "full document", "news_article": "news article",
                "search_summary": "search summary only"}


# ---------------------------------------------------------------- settings
def rubric_weights(cfg: dict, weights: dict | None = None) -> dict[str, float]:
    """The seven weights, scaled to add up to 100. `weights` (slider values) replaces any of them; cfg is not changed."""
    out = {k: float(c["weight"]) for k, c in cfg["rubric"]["criteria"].items()}
    unknown = set(weights or {}) - set(out)
    if unknown:
        raise ValueError(f"unknown criterion: {', '.join(sorted(unknown))}")
    out.update({k: float(v) for k, v in (weights or {}).items()})
    total = sum(out.values())
    if any(not 0 <= v < float("inf") for v in out.values()) or total <= 0:
        raise ValueError("weights must be zero or more, and at least one must be above zero")
    return {k: v * 100 / total for k, v in out.items()}


def evidence_factor(claim: dict, cfg: dict) -> float:
    r = cfg["rubric"]
    f = float(r["evidence_factor"][claim["evidence_level"]])
    if claim["label"] == "inferred":
        return f * float(r["inferred_factor"])
    if claim["label"] == "unverified":
        return min(f, float(r["evidence_factor"]["search_summary"]))
    return f


def families_of(names, rub: dict) -> tuple[set[str], list[str]]:
    """(material families, names that are not in the config)."""
    look = {n.lower(): fam for fam, ns in rub["families"].items() for n in (fam, *ns)}
    names = names if isinstance(names, (list, tuple)) else str(names or "").split(",")
    found, missing = set(), []
    for n in (str(x).strip().lower() for x in names):
        if n in look:
            found.add(look[n])
        elif n:
            missing.append(n)
    return found, missing


def _related(a: set[str], b: set[str], rub: dict) -> bool:
    wide = rub["broader"]
    return bool(a & b) or any(y in wide.get(x, ()) or x in wide.get(y, ()) for x in a for y in b)


# ---------------------------------------------------------------- dates
def _day(text: str, end: bool = False) -> date | None:
    """ISO text, possibly only a year or a month, as its first or last day."""
    m = re.match(r"(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?", text or "")
    if not m:
        return None
    y, mo, d = int(m[1]), int(m[2] or (12 if end else 1)), m[3]
    try:
        return date(y, mo, int(d) if d else (calendar.monthrange(y, mo)[1] if end else 1))
    except ValueError:
        return None


def _months_between(a: date, b: date) -> float:
    return (b.year - a.year) * 12 + b.month - a.month + (b.day - a.day) / 31


def _expiry(claim: dict, rub: dict) -> dict:
    return {**rub["expiry"]["default"], **rub["expiry"].get(claim["field"], {})}


def as_of(claim: dict, rub: dict, today: date) -> date | None:
    """When the claim was true: the event's own date if it has passed, else the
    publication date, else (for standing statements) the day we read it."""
    start, end = _day(claim["date_start"]), _day(claim["date_end"] or claim["date_start"], end=True)
    published = _day(claim["published_date"], end=True)
    if end and end <= today:
        return end
    if published:
        return min(published, today)
    if start and start <= today:
        return start
    return _day(claim["accessed_date"]) if _expiry(claim, rub)["undated"] == "accessed" else None


def event_id(claim: dict) -> str:
    """Claims with the same id are one real event. The automatic key cannot tell
    undated facts apart, so those count as separate unless a key was given."""
    key = claim["event_key"] or ""
    signal = claim["field"] in SPECS and SPECS[claim["field"]].signal
    automatic = not key or key.endswith(f"|{claim['field']}|{claim['date_start'] or ''}")
    if not automatic or signal and claim["date_start"]:
        return key or f"{claim['entity_id']}|{claim['field']}|{claim['date_start']}"
    return f"{claim['entity_id']}|{claim['field']}|{claim['commodity']}" if signal else f"claim:{claim['id']}"


# ---------------------------------------------------------------- the evidence of one opportunity
_CLASS = {"stated": 2, "inferred": 1, "unverified": 0}


@dataclass
class Evidence:
    """Accepted claims, sorted by whether they may be used."""
    claims: list[dict]
    today: date
    rub: dict
    families: set[str] = field(default_factory=set)     # of the opportunity
    expired: set[int] = field(default_factory=set)
    undated: set[int] = field(default_factory=set)
    overruled: set[int] = field(default_factory=set)
    disputed: dict[int, str] = field(default_factory=dict)
    conflicts: list[tuple[str, list[int]]] = field(default_factory=list)
    main_risk: dict | None = None                       # named by the curator, input `main_risk`
    risks: list[tuple[dict, dict]] = field(default_factory=list)      # sourced facts against the lead: (kind, claim)

    def __post_init__(self):
        for c in self.claims:
            if c["field"] in self.rub["lasting_fields"]:
                continue
            when = as_of(c, self.rub, self.today)
            if when is None:
                self.undated.add(c["id"])
            elif _months_between(when, self.today) > _expiry(c, self.rub)["months"]:
                self.expired.add(c["id"])
        current = [c for c in self.claims if c["id"] not in self.expired]
        for a, b in itertools.combinations(current, 2):
            if a["entity_id"] == b["entity_id"] and a["field"] == b["field"] and self._contradict(a, b):
                self._settle(a, b)
        # A later claim can overrule one side of a dispute.
        self.conflicts = [(t, ids) for t, ids in self.conflicts if not self.overruled & set(ids)]
        left = {i for _, ids in self.conflicts for i in ids}
        self.disputed = {i: t for i, t in self.disputed.items() if i in left}

    def about_this(self, c: dict) -> bool:
        """False if the claim names another material than the opportunity's."""
        fams = families_of(c["commodity"], self.rub)[0]
        return not (c["commodity"] and self.families) or _related(fams, self.families, self.rub)

    def _contradict(self, a: dict, b: dict) -> bool:
        sign = {"asserted": 1, "negated": -1, "ended": -1}
        sa, sb = sign.get(a["assertion"], 0), sign.get(b["assertion"], 0)
        fa, fb = (families_of(c["commodity"], self.rub)[0] for c in (a, b))
        if a["field"] == "stage":
            return sa == sb == 1 and bool(a["value_normalised"] and b["value_normalised"]) and a["value_normalised"] != b["value_normalised"]
        if not SPECS.get(a["field"]) or not SPECS[a["field"]].signal or fa and fb and not _related(fa, fb, self.rub):
            return False
        if a["counterparty_name"] and b["counterparty_name"] and _same_name(a["counterparty_name"], b["counterparty_name"]) is False:
            return False
        if sa * sb == -1:
            one_off = _expiry(a, self.rub)["undated"] == "hold"        # two dated events are two events
            return not (one_off and a["date_start"] and b["date_start"] and event_id(a) != event_id(b))
        x, y = a["value_num"], b["value_num"]
        return bool(sa == sb == 1 and x and y and event_id(a) == event_id(b) and a["value_unit"] == b["value_unit"]
                    and a["value_currency"] == b["value_currency"]
                    and abs(x - y) > float(self.rub["number_tolerance"]) * max(abs(x), abs(y)))

    def _settle(self, a: dict, b: dict) -> None:
        """Stated beats inferred; then the clearly newer one stands; otherwise a person decides."""
        ca, cb = _CLASS[a["label"]], _CLASS[b["label"]]
        if ca != cb:
            self.overruled.add((a if ca < cb else b)["id"])
            return
        da, db = as_of(a, self.rub, self.today), as_of(b, self.rub, self.today)
        if da and db and abs((da - db).days) > int(self.rub["conflict_window_days"]):
            self.overruled.add((a if da < db else b)["id"])
            return
        text = f"Sources disagree on {_label(a['field'])}: {_source(a)} and {_source(b)}"
        self.conflicts.append((text, [a["id"], b["id"]]))
        self.disputed.update({a["id"]: text, b["id"]: text})

    def usable(self, c: dict, lasting: bool = False) -> bool:
        i = c["id"]
        return i not in self.overruled and i not in self.disputed and (lasting or i not in self.expired and i not in self.undated)

    def why_not(self, c: dict) -> str:
        i = c["id"]
        if i in self.disputed:
            return "sources disagree"
        if i in self.overruled:
            return "better or newer evidence says otherwise"
        if i in self.expired:
            return f"the evidence is out of date ({c['date_text'] or c['date_end'] or c['published_date'] or c['accessed_date']})"
        if i in self.undated:
            return "the event has no date"
        return {"planned": "it is only planned", "conditional": "it is conditional", "reported_by_others": "it is only reported by others",
                "negated": "the source says it did not happen", "ended": "it has ended"}.get(c["assertion"], "")


def _label(name: str) -> str:
    label = SPECS[name].label if name in SPECS else name
    return label[:1].lower() + label[1:]


def _source(c: dict) -> str:
    about = f", about {c['about']}" if c.get("about") else ""
    return f"{c['source_name'] or c['source_url'] or 'unnamed source'} ({c['published_date'] or c['accessed_date'] or 'no date'}){about}"


def _same_name(a: str, b: str) -> bool:
    from .entities import name_key

    return bool(name_key(a)) and name_key(a) == name_key(b)


# ---------------------------------------------------------------- one rule
@dataclass
class Option:
    """One way a rule could be answered."""
    share: float                 # of the rule's points, 0 to 1
    factor: float                # evidence factor
    claim: dict | None
    text: str                    # the value, in words
    event: str = ""              # "" if it does not spend an event
    tag: str = ""


@dataclass
class RuleResult:
    rule: dict
    options: list[Option]
    note: str = ""               # why it is not known
    used: Option | None = None
    spent_on: str = ""           # the only evidence already counts elsewhere

    @property
    def low(self) -> float:
        return self.used.share * self.used.factor if self.used else 0.0

    @property
    def high(self) -> float:
        return self.low if self.used else 1.0


class Scorer:
    """Everything needed to score one opportunity once."""

    def __init__(self, con, opp: dict, cfg: dict, today: date):
        self.con, self.opp, self.cfg, self.rub, self.today = con, opp, cfg, cfg["rubric"], today
        self.entity = store.get_entity(con, opp["entity_id"]) or {}
        every = store.list_claims(con)
        refs = set(opp["evidence_refs"] or []) | {r for v in (opp["inputs"] or {}).values() for r in (v or {}).get("evidence") or []}
        self.links = related(con, opp["entity_id"])
        claims = [c for c in every if c["entity_id"] in self.links or c["evidence_ref"] and c["evidence_ref"] in refs]
        names = {}
        for c in claims:
            role, words = self.links.get(c["entity_id"], (OTHER, ""))
            c["role"], c["about"] = role, ""
            if role != OWN:
                e = names.setdefault(c["entity_id"], store.get_entity(con, c["entity_id"]) or {})
                name = e.get("legal_name") or c["name_as_written"] or "a company that is not named"
                c["about"] = name if e.get("kind") == "other" else f"{name}, {words_for(words)}"
        self.by_ref = {c["evidence_ref"]: c for c in claims if c["evidence_ref"]}
        self.flags: list[str] = []
        self.ev = Evidence(claims, today, self.rub)
        self.ev.conflicts = [(t, ids) for t, ids in self.ev.conflicts if next(c for c in claims if c["id"] == ids[0])["role"] != OTHER]
        names = [o.text for o in self._input_options("commodity", lambda v: (1.0, str(v), ""))[0]]
        self.ev.families, missing = families_of(names, self.rub)
        if missing:
            self.flags.append(f"Material not in the scoring table: {', '.join(missing)}")
        risks = [self.by_ref.get(r) for r in self._input("main_risk").get("evidence") or []]
        self.ev.main_risk = next((c for c in risks if c and self.ev.usable(c)), None)
        self.ev.risks = self.sourced_risks()

    # -------- finding values
    def _input(self, name: str) -> dict:
        for n in (name, *self.rub["input_aliases"].get(name, ())):
            v = (self.opp["inputs"] or {}).get(n)
            if v and v.get("value") not in (None, "", "unknown", []):
                return v
        return {}

    def _input_options(self, name: str, read) -> tuple[list[Option], str]:
        """`read(value)` gives (share, words, tag) or None. A value earns only what its evidence allows."""
        inp = self._input(name)
        if not inp:
            return [], ""
        lasting = name in self.rub["lasting_inputs"]
        values = inp["value"] if isinstance(inp["value"], list) else [inp["value"]]
        if any(isinstance(v, bool) for v in values):
            values = [("yes" if v else "no") if isinstance(v, bool) else v for v in values]
        out, notes = [], []
        refs = inp.get("evidence") or []
        for v in values:
            got = read(v)
            if got is None:
                notes.append(f"'{v}' is not a value this rule knows")
                known = str(v).lower() in self._all_choices(name)       # another rule may know it
                if not known and f"Input {name}: '{v}' is not in the scoring table" not in self.flags:
                    self.flags.append(f"Input {name}: '{v}' is not in the scoring table")
                continue
            share, words, tag = got
            own = families_of([v], self.rub)[0] if name == "commodity" else set()     # evidence that names this very material comes first
            exact = [r for r in refs if own and r in self.by_ref and own & families_of(self.by_ref[r]["commodity"], self.rub)[0]]
            for ref in exact or refs:
                c = self.by_ref.get(ref)
                if c is not None and name in self.rub["material_inputs"] and not self.ev.about_this(c):
                    notes.append(f"the evidence is about another material ({c['commodity']})")
                elif c is None:
                    notes.append("its evidence is not accepted")
                elif not self.ev.usable(c, lasting) or c["assertion"] != "asserted" and share > 0:
                    notes.append(self.ev.why_not(c))
                else:
                    out.append(Option(share, evidence_factor(c, self.cfg), c, words, event_id(c), tag))
        return out, "; ".join(dict.fromkeys(n for n in notes if n))

    def _claims(self, fields) -> list[dict]:
        return [c for c in self.ev.claims if c["field"] in fields and self.own(c) and self.ev.usable(c) and self.ev.about_this(c)]

    @staticmethod
    def own(c: dict) -> bool:
        """About the company behind the lead, or its project, or the company that runs the project."""
        return c["role"] in (OWN, PROJECT)

    def counts(self, c: dict) -> bool:
        return self.own(c) or c["role"] in (PARENT, SUBSIDIARY) and c["field"] in self.rub["linked_fields"]

    def speaks_for(self, c: dict) -> bool:
        """May state the reason for the deal: this company, its project, or its parent or a subsidiary."""
        return self.own(c) or c["role"] in (PARENT, SUBSIDIARY)

    def sourced_risks(self) -> list[tuple[dict, dict]]:
        """(kind, claim) for each fact a source states against the lead, most serious first."""
        out = []
        for kind in self.rub["sourced_risks"]:
            for c in self.ev.claims:
                text = f"{c['statement']} {c['quote_english']}"
                if (self.speaks_for(c) and c["label"] == "stated" and c["assertion"] == "asserted" and self.ev.usable(c)
                        and c["evidence_level"] in self.rub["read_levels"] and c["field"] in kind.get("fields", [c["field"]])
                        and ("fields" not in kind or self.ev.about_this(c)) and any(re.search(w, text, re.I) for w in kind["words"])):
                    out.append((kind, c))
        return sorted(out, key=lambda x: (self.rub["sourced_risks"].index(x[0]), not self.own(x[1]), x[1]["id"]))

    def strength(self, c: dict) -> float:
        """A parent's or subsidiary's claim says something about the lead only by our inference."""
        f = evidence_factor(c, self.cfg)
        return f if self.own(c) or c["label"] == "inferred" else f * float(self.rub["inferred_factor"])

    def _all_choices(self, name: str) -> set[str]:
        return {str(k).lower() for b in self.rub["businesses"].values() for rules in b["criteria"].values() for rule in rules
                for src in rule["from"] if src.get("input") == name for k in src.get("choice", ())}

    def _reader(self, src: dict, points: float):
        """Turns a source line of the config into read(value) -> (share, words, tag) or None."""
        if "commodity_table" in src:
            def read(v):
                fams, _ = families_of([v], self.rub)
                if not fams:
                    return None
                best = max((t["points"] for t in self.rub["commodity_tables"][src["commodity_table"]] if fams & set(t["families"])), default=0)
                return best / points, str(v), ""
        elif "choice" in src:
            table = {("yes" if k is True else "no" if k is False else str(k)).lower(): p for k, p in src["choice"].items()}

            def read(v):
                return (table[str(v).lower()] / points, str(v).replace("_", " "), "") if str(v).lower() in table else None
        elif "tiers" in src:
            def read(v):
                t = next(t for t in src["tiers"] if str(v).upper() in t.get("values", [str(v).upper()]))
                return t["points"] / points, str(v), ""
        elif "bands" in src:
            def read(v):
                if isinstance(v, bool) or not isinstance(v, (int, float)):
                    return None
                b = next(b for b in src["bands"] if ("below" not in b or v < b["below"]) and ("max" not in b or v <= b["max"]))
                return b["points"] / points, f"{v:,.10g}", b.get("tag", "")
        else:
            def read(v):
                return src["any_value"] / points, str(v), ""
        return read

    def _source_options(self, src: dict, rule: dict, business: str) -> tuple[list[Option], str]:
        points = float(rule["points"])
        if any(str(self._input(n).get("value")).lower() in v for n, v in (src.get("unless") or {}).items()):
            return [], ""
        if "market" in src:
            return self._market(src["market"], business), ""
        if "signals" in src:
            return self._signals(src["signals"], points)
        read = self._reader(src, points)
        if src.get("needs_need") and not self._has_need(business):
            plain = read
            waits = "the stage counts only if the company needs money, and that is not known"

            def read(v):
                return None if str(v).lower() in src["needs_need"] else plain(v)
            if "input" in src and str(self._input(src["input"]).get("value")).lower() in src["needs_need"]:
                return [], waits
        if "input" in src:
            for name, allowed in (src.get("only_if") or {}).items():
                if str(self._input(name).get("value")) not in allowed:
                    return [], f"no threshold is known unless {name.replace('_', ' ')} is {' or '.join(allowed)}"
            return self._input_options(src["input"], read)
        out, notes = [], []
        fields = src.get("claims") or src["months_to"]
        for c in self.ev.claims:
            if c["field"] not in fields or not self.counts(c) or not (src.get("any_material") or self.ev.about_this(c)):
                continue
            if c["assertion"] != "asserted" or not self.ev.usable(c):
                notes.append(self.ev.why_not(c))
                continue
            if "months_to" in src:
                due = _day(c["date_end"] or c["date_start"], end=True)
                values = [round(max(0.0, _months_between(self.today, due)), 1)] if due else []
            elif "commodity_table" in src:
                values = [v.strip() for v in (c["commodity"] or c["value_normalised"]).split(",") if v.strip()]
            else:
                values = [c["value_normalised"] or c["value_text"] or c["statement"]]
            for got in filter(None, map(read, values)):
                out.append(Option(got[0], self.strength(c), c, got[1], event_id(c), got[2]))
        return out, "; ".join(dict.fromkeys(n for n in notes if n))

    def _has_need(self, business: str) -> bool:
        rule = next(r for r in self.rub["businesses"][business]["criteria"]["actionability"] if r.get("need"))
        return any(o.share > 0 for o in self.evaluate(rule, business).options)

    def _signals(self, table: dict, points: float) -> tuple[list[Option], str]:
        out, notes = [], []
        for c in self.ev.claims:
            if c["field"] not in table or not self.counts(c) or not self.ev.about_this(c):
                continue
            if not self.ev.usable(c):
                notes.append(f"{_label(c['field'])}: {self.ev.why_not(c)}")
            elif c["assertion"] == "asserted":
                out.append(Option(table[c["field"]] / points, self.strength(c), c, _label(c["field"]), event_id(c)))
            elif c["assertion"] == "negated":
                out.append(Option(0.0, self.strength(c), c, f"the source says there is none ({_label(c['field'])})", event_id(c)))
            else:
                notes.append(f"{_label(c['field'])}: {self.ev.why_not(c)}")
        return out, "; ".join(dict.fromkeys(notes))

    def _market(self, kind: str, business: str) -> list[Option]:
        """Our own rating of the market, for a material the evidence supports."""
        rating = self.rub["market_rating"]
        own = float(self.rub["evidence_factor"][rating["evidence_level"]]) * (float(self.rub["inferred_factor"]) if rating["inferred"] else 1)
        material = [o for o in self.material_rule(business).options if o.share > 0 or business in ("trading", "xcelsior")]
        out = []
        for area in self.rub["markets"].get(self.opp["country"], []):
            if business not in area.get("businesses", ("trading", "xcelsior")):
                continue
            for o in material:
                if "families" in area and not families_of([o.text], self.rub)[0] & set(area["families"]):
                    continue
                share = self.rub["crowding_share"][area["crowding"]] if kind == "crowding" else self.rub["edge_share"][area["edge"]]
                words = f"{area['area']}, " + (f"crowding {area['crowding']} of 5" if kind == "crowding" else f"edge: {area['edge']}")
                out.append(Option(share, min(own, o.factor), o.claim, f"{words}, {rating['source']}, inferred"))
        return out

    def material_rule(self, business: str) -> RuleResult:
        rule = self.rub["businesses"][business]["criteria"]["commodity_fit"][0]
        return self.evaluate(rule, business)

    def evaluate(self, rule: dict, business: str) -> RuleResult:
        options, notes = [], []
        for src in rule["from"]:
            got, note = self._source_options(src, rule, business)
            options += got
            notes.append(note)
            if got and "input" in src and not rule.get("pool"):
                break                                        # a curated value stands before the claims
        options = [replace(o, event="") if rule.get("trait") or not o.share else o for o in options]
        positive = [o for o in options if o.share > 0]
        options = positive or options                        # "no" counts only if nothing says yes
        options.sort(key=lambda o: (-o.share * o.factor, -o.factor, o.claim["id"] if o.claim else 0))
        return RuleResult(rule, options, "; ".join(dict.fromkeys(n for n in notes if n)))

    # -------- one business
    def results(self, business: str, weights: dict) -> dict[str, list[RuleResult]]:
        out = {k: [self.evaluate(r, business) for r in rules] for k, rules in self.rub["businesses"][business]["criteria"].items()}
        value = {}
        for k, rs in out.items():
            total = sum(r.rule["points"] for r in rs)
            for r in rs:
                value[id(r)] = weights[k] * r.rule["points"] / total
        _assign([r for rs in out.values() for r in rs], value)
        return out


def _assign(results: list[RuleResult], value: dict[int, float]) -> None:
    """Choose one option per rule so that no event is used twice and the total is
    as high as possible. Better evidence can therefore never lower the total."""
    free = []
    for r in results:
        if any(o.event for o in r.options):
            free.append(r)
        elif r.options:
            r.used = r.options[0]
    menus = []
    for r in free:                                           # the best option of each event; more than one per rule cannot be needed
        best = {}
        for o in r.options:
            best.setdefault(o.event, o)
        menus.append([*list(best.values())[:len(free)], None])
    top, chosen = (-1.0, -1), None
    for combo in itertools.product(*menus):
        events = [o.event for o in combo if o]
        if len(events) != len(set(events)):
            continue
        worth = (sum(value[id(r)] * o.share * o.factor for r, o in zip(free, combo) if o), len(events))
        if worth > top:
            top, chosen = worth, combo
    holder = {o.event: r for r, o in zip(free, chosen or ()) if o}
    for r, o in zip(free, chosen or ()):
        r.used = o
        if o is None:
            r.spent_on = holder[r.options[0].event].rule["label"]


# ---------------------------------------------------------------- gates
def _firm(claim: dict) -> bool:
    return claim["label"] == "stated"


def _gates(s: Scorer, business: str, final: dict | None) -> list[tuple[GateResult, bool]]:
    """Each gate, and whether its cap also limits the high score (only if the evidence is firm and current)."""
    rub, out = s.rub, []

    def add(key, label, outcome, reason, claims=(), cap=None, firm=True):
        out.append((GateResult(key, label, outcome, cap, reason, [c["id"] for c in claims if c]), firm))

    ok, why = identity(s.con, s.entity, s.ev.claims)
    add("identity_confirmed", "Identity confirmed", "pass" if ok else "hold", why)
    _trouble_gates(s, add)

    finding = s._input("sanctions_finding")
    if finding:
        opts, note = s._input_options("sanctions_finding", lambda v: (0.0, str(v), ""))
        bad = str(finding["value"]).lower() not in ("none", "no", "false")
        cl = [o.claim for o in opts]
        if bad:
            sure = any(_firm(c) and c["assertion"] == "asserted" for c in cl)
            add("sanctions", "Sanctions", "stop" if sure else "hold", "An open sanctions, forced labour or conflict mineral finding."
                + ("" if sure else " The evidence is not firm, so a person must check."), cl)
        else:
            add("sanctions", "Sanctions", "pass" if cl else "not_checked",
                "Checked, nothing found." if cl else f"Not checked: {note or 'no evidence of a check'}.", cl)
    else:
        add("sanctions", "Sanctions", "not_checked", "Not checked: no sanctions check is recorded.")

    _reason_gate(s, business, add)
    _partner_gate(s, business, add)
    for g in rub["input_gates"]:
        if business in g["businesses"]:
            _input_gate(s, g, add)
    if business == "finetech":
        u = rub["finetech_unmeasured_cap"]
        missing = [n for n in u["inputs"] if not s._input_options(n, lambda v: (1.0, str(v), ""))[0]]
        if missing:
            add("F-0", "Not measured", "cap", f"No measured {' or '.join(u['inputs'][m] for m in missing)}. The low score cannot pass {u['cap']}.",
                cap=u["cap"], firm=False)
    for text, ids in s.ev.conflicts:
        out.append((GateResult("conflict", "Sources disagree", "hold", None, text + ". A person must decide.", ids), True))
    if final is not None and not final["up_to_date"]:
        if final["hold"]:            # a flag stands until a new check or a person clears it; the score is not changed
            why = "; ".join(p["text"] for p in final["problems"]) or "no reason given"
            add("final_check", "Final check", "hold", f"The final check of {final['created_at'][:10]} flagged this lead ({why}). The evidence has "
                "changed since. It stays held until the check is run again.")
        else:
            add("final_check", "Final check", "not_checked", f"The evidence has changed since the final check of {final['created_at'][:10]}, so it has no effect. Run it again.")
    elif final is not None:
        why = "; ".join(p["text"] for p in final["problems"]) or "no problem found"
        ids = [{"id": i} for p in final["problems"] for i in p["claim_ids"]]
        add("final_check", "Final check", "hold" if final["hold"] else "cap" if final["score_factor"] < 1 else "pass",
            f"Final check by AI: {final['verdict']} ({why}). Score multiplied by {min(1.0, final['score_factor']):g}.", ids)
    return out


def _reason_gate(s: Scorer, business: str, add) -> None:
    """Does anybody state the reason for the deal? Our inference is an idea to check, not a lead for the main list."""
    r = s.rub["commercial_reason"]
    buyer = str(s._input("role").get("value", "")).lower() == "buyer"
    fields = r[business] + ([] if buyer else r["sells"])
    found = [c for c in s.ev.claims if c["field"] in fields and s.speaks_for(c) and c["label"] == "stated"
             and c["evidence_level"] in s.rub["read_levels"] and s.ev.about_this(c)]

    def register(c) -> bool:
        return (any(u in (c["source_url"] or "") for u in r["register_entry"]["urls"])
                or any(n in (c["source_name"] or "").lower() for n in r["register_entry"]["names"]))

    good = [c for c in found if not register(c) and c["assertion"] == "asserted" and s.ev.usable(c)]
    if good:
        add("commercial_reason", "Reason stated by a source", "pass", f"{_label(good[0]['field']).capitalize()}: {_source(good[0])}.", good)
        return
    why = ""
    old = next((c for c in found if c["id"] in s.ev.expired and c["assertion"] == "asserted" and not register(c)), None)
    if old:
        why = f" A source said so once, but it is out of date: {_source(old)}."
    elif any(register(c) for c in found):
        why = " Only a register entry about its type of activity points to it."
    else:                                    # a source states something, but for another kind of deal
        near = next((c for c in s.ev.claims if any(c["field"] in r[b] for b in store.BUSINESSES) and s.speaks_for(c) and c["label"] == "stated"
                     and c["assertion"] == "asserted" and s.ev.about_this(c) and c["evidence_level"] in s.rub["read_levels"]), None)
        if near:
            why = f" A source does say: {near['statement'].rstrip('.')} ({_source(near)}). That does not show this need."
    add("commercial_reason", "Reason stated by a source", "hold",
        f"No opened source says {'now ' if old else ''}that the company {r['asks'][business]}. Ask first.{why}")


def _register_check(s: Scorer) -> tuple[str, str]:
    """(outcome, reason) from the court register extracts we read of the company, or of the company that runs the project."""
    seen, missing = [], []
    for i, (role, _) in s.links.items():
        e = store.get_entity(s.con, i) if role in (OWN, PROJECT) else None
        if not e or e["kind"] in ("project", "site"):
            continue
        x = s.con.execute("SELECT accessed_date, source_url, proceedings FROM krs_extracts WHERE entity_id=? OR krs=? ORDER BY accessed_date DESC",
                          (i, e["krs"] or None)).fetchone()
        read = _day(x["accessed_date"]) if x else None
        entries = json.loads(x["proceedings"] or "[]") if x else []
        if read is None or read > s.today:
            missing.append(f"no court register extract of {e['legal_name']} is stored")
        elif (s.today - read).days > int(s.rub["register_check_days"]):
            missing.append(f"the KRS extract of {e['legal_name']} is old ({x['accessed_date']})")
        elif any(not p.get("closed") or p["closed"] > s.today.isoformat() for p in entries):
            return "hold", (f"The KRS extract of {x['accessed_date']} for {e['legal_name']} shows a proceedings entry with no end that is not "
                            f"settled in our claims. A person must check: {x['source_url']}.")
        else:
            old = "; ".join(f"{p['kind']}, closed {p['closed']}" for p in entries)
            seen.append(f"{e['legal_name']}: no {'open ' if old else ''}entry in the KRS extract of {x['accessed_date']} ({x['source_url']})"
                        + (f". Ended: {old}" if old else ""))
    if missing or not seen:
        return "not_checked", f"Not checked: {'; '.join(missing) or 'no company is recorded behind this lead'}."
    return "pass", "; ".join(seen) + "."


def _trouble_gates(s: Scorer, add) -> None:
    """Insolvency is never ignored, but only for this company and those linked to it.
    Weak, old or unclear evidence holds the lead for a person."""
    kinds = s.rub["trouble_kinds"]
    claims = [c for c in s.ev.claims if c["field"] in s.rub["insolvency_fields"] and c["role"] != OTHER and c["id"] not in s.ev.overruled]
    current = [c for c in claims if c["assertion"] not in ("negated", "ended")]
    rank = {"stop": 0, "hold": 1, "pass": 2}
    for own in (True, False):
        key, label = ("insolvency", "Insolvency") if own else ("linked_insolvency", "Insolvency of a linked company")
        rows = []
        for c in current:
            if s.own(c) != own:
                continue
            who = s.entity.get("legal_name", "This company") if c["role"] == OWN else c["about"]
            kind = trouble_kind(c, kinds)
            what = kinds[kind]["label"] if kind in kinds else "insolvency or restructuring of a kind the evidence does not make clear"
            sure = c["assertion"] == "asserted" and _firm(c) and s.ev.usable(c)
            outcome = kinds[kind]["own" if own else "linked"] if sure and kind in kinds else "hold"
            doubt = "" if sure else f" This is not firm: {s.ev.why_not(c) or c['label'] + ', ' + LEVEL_LABELS[c['evidence_level']]}."
            said = (c["statement"] or c["quote_english"]).strip().rstrip(".")
            rows.append((rank[outcome], outcome, f"{who}: {what}. {said} ({_source({**c, 'about': ''})}).{doubt}"
                         + (" A person must check." if outcome == "hold" else ""), c))
        if rows:
            rows.sort(key=lambda x: (x[0], x[3]["id"]))
            add(key, label, rows[0][1], rows[0][2], [x[3] for x in rows])
        elif own:
            clear = [c for c in claims if s.own(c) and c["assertion"] in ("negated", "ended") and s.ev.usable(c)]
            if clear:
                add(key, label, "pass", f"A source says there is none, or that it has ended: {_source(clear[0])}.", clear)
            else:
                add(key, label, *_register_check(s))


def _partner_gate(s: Scorer, business: str, add) -> None:
    p = s.rub["partner_gate"]
    if business not in p["businesses"]:
        return
    # Finance is repaid from the borrower's own sales, so there every sales partner counts, whatever the role or the material.
    lender = business == "xcelsior"
    buyer = not lender and str(s._input("role").get("value", "")).lower() == "buyer"
    found = [c for c in s.ev.claims if c["field"] in p["fields_for_buyers" if buyer else "fields"] and s.own(c)
             and c["assertion"] == "asserted" and c["id"] not in s.ev.overruled and (lender or s.ev.about_this(c))]
    all_sold, _ = s._input_options("offtake_status", lambda v: (0.0, str(v), ""))
    all_sold = [o.claim for o in all_sold if o.text == "committed" and o.claim["assertion"] == "asserted"]
    if all_sold:
        add("G2", "Output committed", "cap", f"All output is already committed: {_source(all_sold[0])}.", all_sold, p["committed_cap"],
            any(map(_firm, all_sold)))
    if found:
        found.sort(key=lambda c: (not (_firm(c) and s.ev.usable(c)), not c["counterparty_name"], c["id"]))
        c = found[0]
        firm = _firm(c) and s.ev.usable(c)
        names = list(dict.fromkeys(x["counterparty_name"] for x in found if x["counterparty_name"]))
        who = ", ".join(names) or "not named by the source"
        add("trading_partner", "Existing trading partner", "cap", f"A trading partner is already in place: {who}. Source: {_source(c)}."
            + ("" if firm else f" Not confirmed ({s.ev.why_not(c) or LEVEL_LABELS[c['evidence_level']] + ', ' + c['label']}), so only the low score is capped."),
            found, p["cap"], firm)
    elif not all_sold:
        none = [c for c in s._claims(p["fields"]) if c["assertion"] in ("negated", "ended")]
        add("trading_partner", "Existing trading partner", "pass" if none else "not_checked",
            f"A source says there is none, or that it has ended: {_source(none[0])}." if none
            else "Not checked: no partner for this material was found in what we read. That is not proof that there is none.", none)


def _input_gate(s: Scorer, g: dict, add) -> None:
    name, note = g["input"], ""
    if s._input(name):
        opts, note = s._input_options(name, lambda v: (1.0, str(v), ""))
        found = [(o.text, o.claim) for o in opts]
        written = s._input(name)["value"]
        found_all = [str(v) for v in (written if isinstance(written, list) else [written])]
    else:                                    # the stage or the material may come from claims instead
        fields = {"stage": ["stage"], "commodity": ["commodity", "recovered_product"]}.get(name, [])
        found = [(v.strip(), c) for c in s._claims(fields) if c["assertion"] == "asserted"
                 for v in (c["commodity"] or c["value_normalised"]).split(",") if v.strip()]
        found_all = []

    def hits(values: list[str]) -> bool:
        if "only_families" in g:
            fams = [families_of([v], s.rub)[0] for v in values]
            return bool(fams) and all(f and f <= set(g["only_families"]) for f in fams)
        return any(("yes" if v == "True" else "no" if v == "False" else v.lower()) in g["values"] for v in values)

    if hits([v for v, _ in found]):
        claims = list({c["id"]: c for _, c in found}.values())
        firm, stop = any(map(_firm, claims)), g.get("stop")
        add(g["key"], g["label"], ("stop" if firm else "hold") if stop else "cap",
            g["reason"] + f" ({_source(claims[0])})." + ("" if firm else " The evidence is not firm."), claims, None if stop else g["cap"], firm)
    elif not found and hits(found_all):
        add(g["key"], g["label"], "pass", f"Not known: the file says so, but {note or 'no usable evidence is cited'}.")


# ---------------------------------------------------------------- putting it together
def _limit(low: float, high: float, gates: list[tuple[GateResult, bool]], final: dict | None) -> tuple[float, float]:
    if any(g.outcome == "stop" for g, _ in gates):
        return 0.0, 0.0
    if final and final["up_to_date"]:
        f = min(1.0, float(final["score_factor"]))
        low, high = low * f, high * f
    for g, firm in gates:
        if g.outcome == "cap" and g.cap is not None:
            low = min(low, g.cap)
            high = min(high, g.cap) if firm else high
    return low, max(low, high)


def _age(c: dict, rub: dict, today: date) -> str:
    """Said for anything a year old or more, so that nobody takes it for news."""
    when = as_of(c, rub, today)
    months = int(_months_between(when, today)) if when else 0
    return f", {months} months old" if months >= 12 else ""


def _rule_words(r: RuleResult, rub: dict, today: date) -> str:
    label = r.rule["label"]
    if r.used:
        o = r.used
        rated = any("market" in src for src in r.rule["from"])
        how = "" if o.claim is None or rated else f" ({LEVEL_LABELS[o.claim['evidence_level']]}{', ' + o.claim['label'] if o.claim['label'] != 'stated' else ''}{_age(o.claim, rub, today)}{'; about ' + o.claim['about'] if o.claim['about'] else ''})"
        return f"{label}: {o.text}{how}, {o.share:.0%} of its points before evidence strength" if o.share else f"{label}: {o.text}{how}, so no points"
    if r.spent_on:
        return f"{label}: not known separately, because the same event already counts under {r.spent_on.lower()}"
    return f"{label}: not known" + (f" ({r.note})" if r.note else "")


def _criterion(key: str, label: str, weight: float, results: list[RuleResult], rub: dict, today: date) -> CriterionScore:
    total = sum(r.rule["points"] for r in results)
    low = sum(r.low * r.rule["points"] for r in results) / total
    high = sum(r.high * r.rule["points"] for r in results) / total
    plain = sum(r.used.share * r.rule["points"] for r in results if r.used) / total
    used = [r.used for r in results if r.used]
    factor = low / plain if plain else max((o.factor for o in used), default=0.0)
    ids = list(dict.fromkeys(o.claim["id"] for o in used if o.claim))
    return CriterionScore(key, label, round(weight, 2), round(weight * low, 2), round(weight * high, 2), bool(used), round(factor, 3),
                          ". ".join(_rule_words(r, rub, today) for r in results) + ".", ids)


def _band(low: float, rub: dict) -> str:
    return next((b["label"] for b in rub["bands"] if low >= b["min"]), "")


@dataclass
class _Scored:
    """An opportunity, plus what the ranking and the flags need."""
    score: OpportunityScore
    shares: dict[str, tuple[dict[str, float], list, dict | None]]     # business -> criterion shares, gates, final check
    listed: list[str]
    traits: dict
    against: bool = False                                             # marked as not recommended


def _final_check(con, opp_id: str, cfg: dict) -> dict | None:
    from . import final_check

    return final_check.latest(con, opp_id, cfg)


_NOT_CHECKED = {"sanctions": "Sanctions: not checked. Check the company and its owners before contact.",
                "insolvency": "Insolvency: not checked. Read the court register extract.",
                "trading_partner": "Trading partner: none found, which is not proof that there is none. Who buys, sells or supplies for the company now?",
                "final_check": "Final check by AI: out of date, because the evidence has changed since. Run it again."}


def _score_one(con, opp: dict, cfg: dict, weights: dict, today: date) -> _Scored:
    from .curated import opportunity_details
    from .fit import why_it_fits

    rub, s = cfg["rubric"], Scorer(con, opp, cfg, today)
    final = _final_check(con, opp["id"], cfg)
    listed = [b for b in store.BUSINESSES if b in (opp["businesses"] or [])] or list(store.BUSINESSES)
    businesses, results, shares, tags = [], {}, {}, {}
    for b in store.BUSINESSES:
        res = results[b] = s.results(b, weights)
        gates = _gates(s, b, final)
        crit = [_criterion(k, rub["criteria"][k]["label"], weights[k], res[k], rub, today) for k in rub["criteria"]]
        frac = {k: sum(r.low * r.rule["points"] for r in res[k]) / sum(r.rule["points"] for r in res[k]) for k in res}
        full = {k: sum(r.high * r.rule["points"] for r in res[k]) / sum(r.rule["points"] for r in res[k]) for k in res}
        low, high = _limit(sum(weights[k] * v for k, v in frac.items()), sum(weights[k] * v for k, v in full.items()), gates, final)
        low, high = round(low, 1), round(high, 1)
        shares[b] = (frac, gates, final)
        tags[b] = [r.used.tag for rs in res.values() for r in rs if r.used and r.used.tag]
        tags[b] += [g.reason for g, _ in gates if g.key == "T-X2"]
        businesses.append(BusinessScore(b, low, high, crit, [g for g, _ in gates], _band(low, rub) if b in listed else rub["not_proposed_label"]))
    best = max((x for x in businesses if x.business in listed), key=lambda x: (x.low, x.high, -store.BUSINESSES.index(x.business)))
    best_results = results[best.business]
    used = {o.claim["id"]: o.claim for rs in best_results.values() for r in rs if (o := r.used) and o.claim}
    held = [g.reason for g in best.gates if g.outcome in ("hold", "stop")]
    read = [c for c in used.values() if c["evidence_level"] in rub["read_levels"] and c["label"] != "unverified"
            and c["field"] not in rub["not_about_the_deal"]]
    if read:
        gate = GateResult("document_read", "A full document read", "pass", None, f"Read: {_source(read[0])}.", [c["id"] for c in read])
    else:
        gate = GateResult("document_read", "A full document read", "hold", None, "No full document about this opportunity has been read and used.")
        held.append(gate.reason)
    for x in businesses:
        x.gates.insert(1, gate)
    if judged := " ".join(str(opportunity_details(con, opp["id"]).get("hold_reason") or "").split()):
        held.insert(0, f"Held after review (our view): {judged}")
    if opp["not_recommended"]:
        held.append(f"Marked as not recommended: {opp['not_recommended']}")
    if opp["pipeline_status"] in ("Rejected", "Parked"):
        held.append(f"Pipeline status: {opp['pipeline_status']}.")
    flags = list(s.flags)
    by = {x.business: x for x in businesses}
    if min(by["trading"].low, by["xcelsior"].low) >= rub["larvotto_pattern_min"]:
        flags.append("Larvotto pattern: finance and trade both score "
                     f"{rub['larvotto_pattern_min']} or more. A loan tied to sales rights may fit.")
    flags += tags[best.business] + _partner_notes(s)
    if used and all(c["label"] != "stated" for c in used.values()):
        flags.append("Every point rests on our own inference or on unverified claims. No source states the case.")
    waiting = [c for c in store.list_claims(con, entity_id=opp["entity_id"], status="review")]
    if waiting:
        flags.append(f"{len(waiting)} claim(s) about this company wait for a person's decision and are not used.")
    flags += [f"{k['label']}: {_source(c)}." for k, c in s.ev.risks]
    paragraph = why_it_fits(opp, s.ev.claims, cfg, score=best, results=best_results, evidence=s.ev)
    known_country = bool(opp["country"])                     # the file names it; only a sourced claim is missing
    lost = [(weights[k] * r.rule["points"] / sum(x.rule["points"] for x in rs), r) for k, rs in best_results.items() for r in rs
            if not r.used and not (known_country and r.rule["from"][0].get("input") == "country")]
    unknowns = list(dict.fromkeys(r.rule["ask"] for _, r in sorted(lost, key=lambda t: -t[0])))
    unknowns += [_NOT_CHECKED[g.key] for g in best.gates if g.outcome == "not_checked"]
    ids = sorted(set(used) | {i for g in best.gates for i in g.claim_ids})
    linked = [f"{c['statement'] or c['quote_original']} ({_source(c)})" for c in s.ev.claims
              if c["role"] in (PARENT, SUBSIDIARY, PARTNER) and c["id"] not in used and s.ev.usable(c) and c["assertion"] == "asserted"]
    history = [f"{c['statement'] or c['quote_original'] or _label(c['field'])} ({_source(c)}). Out of date, not scored."
               for c in s.ev.claims if c["id"] in s.ev.expired and c["id"] not in used]
    score = OpportunityScore(opp["id"], opp["entity_id"], best.low, best.high, best.business, businesses, not held, held, paragraph, unknowns,
                             ids, rubric_version=rub["version"], flags=flags,
                             linked_facts=linked, history=history)
    need = next((r for r in best_results["actionability"] if r.rule.get("need")), None)
    points = {c.key: c for c in best.criteria}
    traits = {"business": best.business, "families": set(s.ev.families), "gates": {g.key for g in best.gates if g.outcome not in ("pass", "not_checked")},
              "weak": bool(used) and not read,
              "too_small": any(r.used and r.used.share < 0.5 for r in best_results["deal_size"]),
              "no_need": not (need and need.used and need.used.share == 1 and need.used.claim["label"] == "stated"),
              "crowded": points["competitive_intensity"].known and points["competitive_intensity"].low < 0.15 * points["competitive_intensity"].weight,
              "too_slow": points["time_to_revenue"].known and points["time_to_revenue"].high < 0.35 * points["time_to_revenue"].weight}
    return _Scored(score, shares, listed, traits, bool(opp["not_recommended"]))


def _partner_notes(s: Scorer) -> list[str]:
    """Neutral prompts. Only whole names count, and a match is never stated as a fact."""
    out = []
    fields = [*s.rub["partner_gate"]["fields"], "current_supplier", "existing_debt_or_prepayment"]
    for c in s.ev.claims:
        if c["field"] not in fields or c["assertion"] != "asserted" or not s.own(c) or c["id"] in s.ev.overruled:
            continue
        name, what = c["counterparty_name"], _label(c["field"])
        if not name:
            if c["field"] in s.rub["partner_gate"]["fields"]:
                out.append(f"The source does not name the other side ({what}). It could be anyone, the group included. Ask before contact.")
        elif any(_same_name(name, k) for k in s.rub["known_names"]["group"]):
            out.append(f"The name '{name}' ({what}) matches a company in or linked to the group. Check with colleagues before contact.")
        elif any(_same_name(name, k) for k in s.rub["known_names"]["competitor"]):
            out.append(f"The name '{name}' ({what}) matches a trader or competitor on our list. Check that it is the same company.")
    return list(dict.fromkeys(out))


# ---------------------------------------------------------------- rejected leads
def _weaknesses(t: dict) -> set[str]:
    gates = t["gates"]
    return {k for k, v in {"too_small": t["too_small"], "partner": bool(gates & {"trading_partner", "G2"}), "weak_evidence": t["weak"],
                           "no_need": t["no_need"], "insolvency": "insolvency" in gates, "crowded": t["crowded"], "too_slow": t["too_slow"]}.items() if v}


def _flag_like_rejected(con, scored: list[_Scored], opps: dict[str, dict], cfg: dict) -> None:
    """Point at similar weak leads. The score is not changed."""
    rub = cfg["rubric"]
    ready = float(rub["bands"][0]["min"])
    rejected = []
    for x in scored:
        if opps[x.score.opportunity_id]["pipeline_status"] == "Rejected":
            last = [h for h in store.status_history(con, x.score.opportunity_id) if h["new_status"] == "Rejected"]
            reason = last[-1]["reason"] if last else ""
            words = set(re.findall(r"\w+", reason.lower()))
            rejected.append((x, reason, {k for k, r in rub["rejection_reasons"].items() if words & set(r["words"])}))
    for x in scored:
        if x.against or x.score.low >= ready or opps[x.score.opportunity_id]["pipeline_status"] == "Rejected":
            continue
        for r, reason, causes in rejected:
            same = [rub["rejection_reasons"][k]["label"] for k in rub["rejection_reasons"] if k in causes & _weaknesses(x.traits)]
            alike = []
            if x.traits["families"] & r.traits["families"]:
                alike.append("the same material (" + ", ".join(sorted(x.traits["families"] & r.traits["families"])) + ")")
            if x.traits["business"] == r.traits["business"]:
                alike.append("the same business")
            if x.traits["weak"] and r.traits["weak"] and "weak evidence" not in same:
                alike.append("the same weak evidence")
            if same and alike or len(alike) >= 2:
                x.score.flags.append(f"Similar to '{opps[r.score.opportunity_id]['title']}', which was rejected"
                                     + (f" because: {reason.rstrip('.')}" if reason else " (no reason given)")
                                     + f". In common: {', '.join(same + alike)}. The score is not changed.")


# ---------------------------------------------------------------- ranking
def _order(rows: list[tuple[float, float, str]]) -> list[str]:
    return [i for _, _, i in sorted(rows, key=lambda r: (-r[0], -r[1], r[2]))]


def _rank(scored: list[_Scored], weights: dict, rub: dict) -> None:
    """Ranks by the low score, and the range of ranks when the weights move."""
    order = _order([(x.score.low, x.score.high, x.score.opportunity_id) for x in scored])
    by_id = {x.score.opportunity_id: x for x in scored}
    for n, i in enumerate(order, 1):
        by_id[i].score.rank = by_id[i].score.rank_low = by_id[i].score.rank_high = n
    st, rng = rub["stability"], random.Random(rub["stability"]["seed"])
    swing = float(st["swing"])
    for _ in range(int(st["draws"])):
        w = {k: v * rng.uniform(1 - swing, 1 + swing) for k, v in weights.items()}
        total = sum(w.values())
        w = {k: v * 100 / total for k, v in w.items()}
        rows = []
        for x in scored:
            low = max(_limit(sum(w[k] * v for k, v in x.shares[b][0].items()), 100.0, x.shares[b][1], x.shares[b][2])[0] for b in x.listed)
            rows.append((round(low, 1), x.score.high, x.score.opportunity_id))
        for n, i in enumerate(_order(rows), 1):
            sc = by_id[i].score
            sc.rank_low, sc.rank_high = min(sc.rank_low, n), max(sc.rank_high, n)
    scored.sort(key=lambda x: x.score.rank)


def score_opportunities(con, cfg: dict | None = None, *, weights: dict | None = None, today: date | None = None) -> list[OpportunityScore]:
    """Every opportunity, best first. Those we advise against follow at the end with
    rank 0. `weights` maps criterion keys to slider values."""
    cfg = cfg or load_config()
    w, today = rubric_weights(cfg, weights), today or date.today()
    opps = {o["id"]: o for o in store.list_opportunities(con)}
    scored = [_score_one(con, o, cfg, w, today) for o in opps.values()]
    _flag_like_rejected(con, scored, opps, cfg)
    ranked = [x for x in scored if not x.against]
    _rank(ranked, w, cfg["rubric"])
    against = sorted((x.score for x in scored if x.against), key=lambda x: x.opportunity_id)
    return [x.score for x in ranked] + against


def score_opportunity(con, opportunity_id: str, cfg: dict | None = None, *, weights: dict | None = None,
                      today: date | None = None) -> OpportunityScore:
    """One opportunity. All are scored, because its rank depends on the others."""
    for s in score_opportunities(con, cfg, weights=weights, today=today):
        if s.opportunity_id == opportunity_id:
            return s
    raise ValueError(f"no opportunity {opportunity_id!r}")


# ================================================================ the old model
# Weights: config.yaml -> scoring. Kept until B6 and B7 have moved to the functions above.
PARTS = ("financing", "trading", "processing")


def _sig(lead: dict, key: str) -> tuple[bool, bool]:
    s = (lead.get("signals") or {}).get(key) or {}
    return bool(s.get("value")), bool(s.get("inferred"))


def _commodity_hits(lead: dict, wanted: list[str]) -> list[str]:
    """Whole words only: "chrome" matches "chrome ore", "tin" does not match "platinum"."""
    have = {c.lower() for c in lead.get("commodities") or []}
    wanted_sets = [set(w.lower().split()) for w in wanted]
    return sorted({c for c in have if any(set(c.split()) <= w or w <= set(c.split()) for w in wanted_sets)})


def score_part(lead: dict, part: str, cfg: dict) -> dict:
    sc = cfg["scoring"]
    w = sc["weights"][part]
    factor = float(sc.get("inferred_signal_factor", 0.5))
    rows: list[tuple[str, float]] = []

    # Commodity fit only counts where the lead's role matters to this part:
    # a producer/offtake for financing, a buyer/seller for trading, a waste
    # source for processing.
    relevant = {"financing": {"financing", "offtake"}, "trading": {"supply", "offtake"},
                "processing": {"feedstock"}}[part]
    hits = _commodity_hits(lead, sc["commodities"][part]) if relevant & set(lead.get("opportunity_types") or []) else []
    if hits and "commodity_match" in w:
        pts = min(len(hits) * w["commodity_match"], w.get("commodity_cap", 10 ** 6))
        rows.append((f"Commodity fit: {', '.join(hits)}", pts))

    signal_rules = {
        "financing": [("raising_capital", "signal_raising_capital", "Raising capital"),
                      ("funding_gap", "signal_funding_gap", "Funding gap stated"),
                      ("grant_received", "signal_grant_received", "Grant received (co-finance needed)"),
                      ("seeking_offtake", "signal_seeking_offtake", "Seeking offtake/trading partner"),
                      ("seeking_investor", "signal_seeking_investor", "Seeking strategic investor/partner"),
                      ("production_within_24m", "signal_production_24m", "Production within 24 months"),
                      ("feasibility_study_completed", "signal_feasibility_completed", "Feasibility study (PFS/DFS) completed"),
                      ("existing_debt_or_prepayment", "signal_existing_debt", "Existing debt/prepayment ranks ahead")],
        "trading": [("buys_target_commodity", "signal_buys_target_commodity", "Buys JV commodities"),
                    ("seeking_offtake", "signal_seeking_offtake", "Seeking offtake/trading partner")],
        "processing": [("seeking_feedstock", "signal_seeking_feedstock", "Seeking feedstock")],
    }[part]
    for key, wkey, label in signal_rules:
        val, inferred = _sig(lead, key)
        if val and wkey in w:
            pts = w[wkey] * (factor if inferred else 1)
            rows.append((label + (" (inferred, half weight)" if inferred else ""), pts))

    have = set(lead.get("opportunity_types") or [])
    for t in ("financing", "offtake", "supply", "feedstock", "peer"):  # fixed order for the breakdown
        if t not in have:
            continue
        k = f"type_{t}"
        if k in w:
            rows.append((f"Opportunity type: {t}", w[k]))

    stage = lead.get("stage") or "unknown"
    if f"stage_{stage}" in w and w[f"stage_{stage}"]:
        rows.append((f"Stage: {stage}", w[f"stage_{stage}"]))

    if part == "processing" and "chromite" in (lead.get("feedstock", "") + " " + lead.get("mineralogy_note", "")).lower() \
            and "not chromite" not in lead.get("mineralogy_note", "").lower():
        rows.append(("Chromite/chrome-bearing material stated", w["chromite_mineralogy_bonus"]))

    positive = sum(p for _, p in rows)
    if positive > 0 or lead.get("context_only"):
        rows.extend(_penalties(lead, sc))
    total = sum(p for _, p in rows)
    if total < 0 and not lead.get("context_only"):
        rows.append(("Floor at zero (no fit for this part)", -total))
        total = 0.0
    return {"total": round(total, 1), "breakdown": [(r, round(p, 1)) for r, p in rows]}


def _penalties(lead: dict, sc: dict) -> list[tuple[str, float]]:
    pen = sc["penalties"]
    rows = []
    if lead.get("named_partner"):
        rows.append((f"Named trading/offtake partner: {lead['named_partner']}", pen["named_partner"]))
    elif ((lead.get("signals") or {}).get("offtake_signed") or {}).get("value") and "offtake_signed_unnamed" in pen:
        rows.append(("Offtake already signed (buyer not named)", pen["offtake_signed_unnamed"]))
    if lead.get("context_only"):
        rows.append(("Context/peer only, not a lead", pen["context_only"]))
    conf = lead.get("confidence", "medium")
    if f"confidence_{conf}" in pen:
        rows.append((f"Confidence: {conf}", pen[f"confidence_{conf}"]))
    return rows


def score_lead(lead: dict, cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    parts = {p: score_part(lead, p, cfg) for p in PARTS}
    totals = {p: parts[p]["total"] for p in PARTS}
    best = max(PARTS, key=lambda p: totals[p])
    breadth = float(cfg["scoring"]["overall"]["breadth_factor"])
    others = sum(max(0.0, totals[p]) for p in PARTS if p != best)
    overall = round(totals[best] + breadth * others, 1)
    return {
        **parts,
        "overall": {"total": overall, "best_fit": best,
                    "breakdown": [(f"Best part: {cfg['scoring']['group_parts'][best]}", totals[best]),
                                  (f"Breadth: {breadth} x other parts' positive scores", round(breadth * others, 1))]},
        "fits": [p for p in PARTS if totals[p] >= 30],
        "named_partner_flag": bool(lead.get("named_partner"))
        or bool(((lead.get("signals") or {}).get("offtake_signed") or {}).get("value")),
    }
