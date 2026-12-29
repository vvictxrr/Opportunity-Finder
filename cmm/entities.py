"""Company identity: who a name in a document really is.

Order of matching (research/methods.md, section 4.3):
  1. the same KRS, NIP or REGON number            -> matched
  2. exact normalised name (every word, both ways) -> matched
  3. a listed safe short name ("KGHM")             -> matched
  4. only similar                                  -> review queue, never merged
  5. nothing                                       -> new, unverified entity

"Exact normalised" means: accents folded, legal form removed (but remembered),
listed inflected words reduced to their base form. There is no matching on part
of a name anywhere in the tool."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from functools import lru_cache

from .prefilter import fold

# ---------------------------------------------------------------- identifiers
def _digits(s: str) -> str:
    return re.sub(r"\D", "", str(s or ""))


def valid_krs(s: str) -> bool:
    return bool(re.fullmatch(r"\d{10}", str(s or ""))) and str(s) != "0" * 10


def valid_nip(s: str) -> bool:
    d = _digits(s)
    if len(d) != 10 or d == "0" * 10:
        return False
    r = sum(int(a) * w for a, w in zip(d, (6, 5, 7, 2, 3, 4, 5, 6, 7))) % 11
    return r != 10 and r == int(d[9])


def regon9(s: str) -> str:
    """The first 9 digits (the rest of a 14-digit REGON marks a local unit), or ''."""
    d = _digits(s)
    if len(d) not in (9, 14):
        return ""
    r = sum(int(a) * w for a, w in zip(d, (8, 9, 2, 3, 4, 5, 6, 7))) % 11 % 10
    return d[:9] if r == int(d[8]) else ""


def find_identifiers(text: str) -> dict[str, set[str]]:
    """Labelled, valid register numbers printed in a text."""
    out: dict[str, set[str]] = {"krs": set(), "nip": set(), "regon9": set()}
    for m in re.finditer(r"\bKRS\b[^0-9\n]{0,25}(\d{10})(?!\d)", text or ""):
        if valid_krs(m[1]):
            out["krs"].add(m[1])
    for m in re.finditer(r"\bNIP\b[^0-9\n]{0,10}(\d[\d -]{8,12}\d)(?!\d)", text or ""):
        if valid_nip(m[1]):
            out["nip"].add(_digits(m[1]))
    for m in re.finditer(r"\bREGON\b[^0-9\n]{0,10}(\d{14}|\d{9})(?!\d)", text or ""):
        if regon9(m[1]):
            out["regon9"].add(regon9(m[1]))
    return out


# ---------------------------------------------------------------- names
_LEGAL = [
    ("S.K.A.", r"s\.? ?k\.? ?a\.?|spolk\w+ komandytowo[- ]akcyjn\w+"),
    ("P.S.A.", r"p\.? ?s\.? ?a\.?|prost\w+ spolk\w+ akcyjn\w+"),
    ("sp. z o.o.", r"(?:sp\.?|spolk\w+) ?z\.? ?(?:o\.? ?o\.?|ograniczona odpowiedzialnoscia)"),
    ("sp.k.", r"sp\.? ?k\.?|spolk\w+ komandytow\w+"),
    ("sp.j.", r"sp\.? ?j\.?|spolk\w+ jawn\w+"),
    ("S.A.", r"s\.? ?a\.?|spolk\w+ akcyjn\w+"),
    ("Ltd", r"(?:pty\.? )?(?:ltd|limited)\.?"), ("plc", r"p\.?l\.?c\.?"), ("Inc", r"inc(?:orporated)?\.?"),
    ("Corp", r"corp(?:oration)?\.?"), ("Co", r"co\.|company"), ("GmbH", r"gmbh"), ("AG", r"ag"), ("AB", r"ab"),
    ("ASA", r"asa"), ("N.V.", r"n\.?v\.?"), ("B.V.", r"b\.?v\.?"), ("LLC", r"l\.?l\.?c\.?"), ("NL", r"nl"), ("SE", r"se"),
]
_LEGAL_RE = [(form, re.compile(rf"(?:^|[\s,]+)(?:{pat})$")) for form, pat in _LEGAL]

# Words that never identify a company on their own (packs and config add theirs).
GENERIC_WORDS = {"group", "holding", "holdings", "company", "metals", "metal", "mining", "minerals", "recycling",
                 "battery", "batteries", "materials", "resources", "capital", "industries", "project", "plant", "mine",
                 "the", "and", "of", "international", "global", "energy", "steel", "works", "technologies", "technology"}


@lru_cache(maxsize=1)
def _settings() -> tuple[dict, frozenset, frozenset, frozenset]:
    from .config import load_config

    m = load_config().get("entity_matching") or {}
    bases = {}
    for base, forms in (m.get("word_forms") or {}).items():
        for f in forms:
            bases[fold(f)] = fold(base)
    generic = frozenset(GENERIC_WORDS | {fold(w) for w in m.get("generic_words") or []})
    return (bases, generic, frozenset(fold(n) for n in m.get("safe_short_names") or []),
            frozenset(fold(n) for n in m.get("unsafe_names") or []))


def split_legal_form(name: str) -> tuple[str, str]:
    """('Huta X spółka akcyjna') -> ('huta x', 'S.A.'), folded."""
    s = re.sub(r"\([^)]*\)", " ", name or "")
    s = re.sub(r"[\"'„”“‘’«»]", "", fold(s))
    s = re.sub(r"\s+", " ", s).strip(" ,;:-")
    form = ""
    for _ in range(2):                               # "GmbH & Co. KG" style tails are left alone
        for f, rx in _LEGAL_RE:
            m = rx.search(s)
            if m and m.start() > 0:
                s, form = s[:m.start()].strip(" ,"), form or f
                break
        else:
            break
    return s, form


def name_key(name: str) -> str:
    """Comparison key. Two names match exactly when their keys are equal."""
    bases = _settings()[0]
    core, _ = split_legal_form(name)
    words = [w for w in re.split(r"[^a-z0-9]+", core) if w]
    return " ".join(bases.get(w, w) for w in words)


def is_generic(name: str) -> bool:
    """True when nothing in the name identifies a particular company."""
    generic = _settings()[1]
    words = name_key(name).split()
    return not words or all(w in generic or len(w) < 2 for w in words)


def auto_matchable(name: str) -> bool:
    """May this name match on its own? Several words: yes, unless generic or
    listed as unsafe. One word: only if it is on the safe list."""
    _, _, safe, unsafe = _settings()
    f = fold(re.sub(r"\([^)]*\)", " ", name)).strip()
    if f in unsafe or name_key(name) in unsafe or is_generic(name):
        return False
    if len(name_key(name).split()) == 1:
        return f in safe or name_key(name) in safe
    return True


@dataclass
class Match:
    status: str                       # matched | review | none
    entity_id: str = ""
    how: str = ""                     # krs | nip | regon | name | short_name | decision
    candidates: list[str] = field(default_factory=list)
    reason: str = ""


class EntityIndex:
    """In-memory index over entities. Each entity is a dict with `id`, optional
    `krs`, `nip`, `regon`/`regon9`, `legal_form`, `country`, and `names`: a list
    of {name, type, auto_match}."""

    def __init__(self, entities: list[dict] | None = None):
        self.entities: dict[str, dict] = {}
        self._ids: dict[tuple[str, str], set[str]] = {}
        self._keys: dict[str, dict[str, bool]] = {}      # key -> {entity id: may match automatically}
        self._types: dict[tuple[str, str], str] = {}
        self._forms: dict[tuple[str, str], set[str]] = {}   # legal forms written in the entity's own names
        for e in entities or []:
            self.add(e)

    def add(self, e: dict) -> None:
        eid = e["id"]
        self.entities.setdefault(eid, {}).update({k: v for k, v in e.items() if v not in (None, "", [])})
        for kind, value in (("krs", e.get("krs") or ""), ("nip", _digits(e.get("nip"))),
                            ("regon9", regon9(e.get("regon9") or e.get("regon")))):
            if value:
                self._ids.setdefault((kind, value), set()).add(eid)
        for n in e.get("names") or []:
            key = name_key(n["name"])
            if not key:
                continue
            slot = self._keys.setdefault(key, {})
            slot[eid] = slot.get(eid, False) or bool(n.get("auto_match"))
            self._types.setdefault((key, eid), n.get("type", "legal"))
            form = split_legal_form(n["name"])[1]
            if form:
                self._forms.setdefault((key, eid), set()).add(form)

    # -- matching ---------------------------------------------------------
    def match(self, name: str, *, krs: str = "", nip: str = "", regon: str = "", country: str = "") -> Match:
        """`krs`, `nip`, `regon`: numbers the document prints for this company."""
        hits: dict[str, str] = {}
        for kind, value in (("krs", str(krs or "")), ("nip", _digits(nip)), ("regon9", regon9(regon))):
            for eid in self._ids.get((kind, value), ()) if value else ():
                hits.setdefault(eid, kind.replace("9", ""))
        if len(hits) > 1:
            return Match("review", candidates=sorted(hits), reason="register numbers point to different companies")
        by_name = self._match_name(name, country)
        if hits:
            eid, how = next(iter(hits.items()))
            e = self.entities[eid]
            conflict = (krs and e.get("krs") and e["krs"] != krs) or (nip and e.get("nip") and _digits(e["nip"]) != _digits(nip))
            if conflict:
                return Match("review", candidates=[eid], reason="register numbers conflict")
            if by_name.status == "matched" and by_name.entity_id != eid:
                return Match("review", candidates=sorted({eid, by_name.entity_id}),
                             reason="register number and name point to different companies")
            return Match("matched", eid, how)
        if by_name.status == "matched":
            e = self.entities[by_name.entity_id]
            for kind, value in (("krs", krs), ("nip", _digits(nip))):
                if value and e.get(kind) and _digits(e[kind]) != _digits(value):
                    return Match("review", candidates=[by_name.entity_id], reason=f"same name, different {kind.upper()}")
        return by_name

    def _match_name(self, name: str, country: str = "") -> Match:
        if is_generic(name):
            return Match("none", reason="generic words only")
        key = name_key(name)
        form = split_legal_form(name)[1]
        found = self._keys.get(key, {})
        if form and len(found) > 1:
            # "Cognor S.A." names the one company whose own name carries that form; bare "Cognor" stays unclear.
            exact = [eid for eid in found if form in self._forms.get((key, eid), ())]
            if len(exact) == 1:
                found = {exact[0]: found[exact[0]]}
        auto = [eid for eid, ok in found.items() if ok]
        if len(auto) == 1 and len(found) == 1:
            e = self.entities[auto[0]]
            if form and e.get("legal_form") and form != e["legal_form"] and form not in self._forms.get((key, auto[0]), ()):
                return Match("review", candidates=auto, reason=f"same name, different legal form ({form})")
            if country and e.get("country") and country != e["country"]:
                return Match("review", candidates=auto, reason=f"same name, different country ({country})")
            short = self._types.get((key, auto[0])) == "short"
            return Match("matched", auto[0], "short_name" if short else "name")
        if found:
            why = "several companies share this name" if len(found) > 1 else "short or ambiguous name, not on the safe list"
            return Match("review", candidates=sorted(found), reason=why)
        similar = self.similar(name)
        if similar:
            return Match("review", candidates=similar, reason="similar name only")
        return Match("none", reason="no known company")

    def similar(self, name: str, limit: int = 5) -> list[str]:
        """Entities a person should look at. Never used to merge."""
        generic = _settings()[1]
        key = name_key(name)
        words = {w for w in key.split() if w not in generic and len(w) > 3}
        scored = {}
        for k, ids in self._keys.items():
            kw = {w for w in k.split() if w not in generic and len(w) > 3}
            ratio = SequenceMatcher(None, key, k).ratio()
            if (words & kw) or ratio >= 0.85:
                for eid in ids:
                    scored[eid] = max(scored.get(eid, 0), ratio + 0.5 * len(words & kw))
        return [eid for eid, _ in sorted(scored.items(), key=lambda x: (-x[1], x[0]))][:limit]

    # -- finding known names in running text --------------------------------
    def mentions(self, folded_text: str, eid: str) -> list[re.Match]:
        """Whole-word uses of an entity's safe names in fold(text)."""
        out = []
        for key, ids in self._keys.items():
            if ids.get(eid) and len(ids) == 1:
                out += list(_mention_re(key).finditer(folded_text))
        return sorted(out, key=lambda m: m.start())


@lru_cache(maxsize=8192)
def _mention_re(key: str) -> re.Pattern:
    bases = _settings()[0]
    forms: dict[str, list[str]] = {}
    for f, b in bases.items():
        forms.setdefault(b, []).append(f)
    words = ["(?:" + "|".join(re.escape(x) for x in [w] + forms.get(w, [])) + ")" for w in key.split()]
    # "KGHM-u", "KGHM-em": Polish endings on abbreviations
    return re.compile(r"(?<![a-z0-9])" + r"[^a-z0-9]{1,3}".join(words) + r"(?:-(?:u|em|owi|ie))?(?![a-z0-9])")


# ---------------------------------------------------------------- building an index
def entity_from_lead(lead: dict) -> dict:
    """A watchlist row as an (unverified) entity. The entity id is the lead id."""
    names = [{"name": lead["name"], "type": "legal", "auto_match": auto_matchable(lead["name"])}]
    names += [{"name": a, "type": "short" if len(name_key(a).split()) == 1 else "brand", "auto_match": auto_matchable(a)}
              for a in lead.get("aliases") or [] if a != lead["name"]]
    return {"id": lead["id"], "kind": "company", "legal_name": lead["name"], "country": lead.get("country", ""),
            "krs": lead.get("krs", ""), "nip": lead.get("nip", ""), "regon": lead.get("regon", ""),
            "legal_form": split_legal_form(lead["name"])[1], "identity_status": "unverified", "names": names}


def index_for(leads: list[dict], con=None) -> EntityIndex:
    """Index over the watchlist plus every entity stored in the database."""
    idx = EntityIndex([entity_from_lead(l) for l in leads if l.get("id") and l.get("name")])
    if con is not None:
        from . import store

        for e in store.list_entities(con):
            if e["identity_status"] == "rejected":
                continue
            idx.add(e)
    return idx


def resolve_in_document(con, index: EntityIndex, name: str, *, document_id: int = 0, krs="", nip="", regon="",
                        country="", queue: bool = True) -> Match:
    """Match a name from a document, honouring earlier decisions by a person, and
    put unclear names in match_queue."""
    from . import store

    decided = store.match_decision(con, document_id, name)
    if decided:
        if decided["decision"] == "same":
            return Match("matched", decided["decided_entity_id"], "decision")
        if decided["decision"] == "different":
            return Match("none", reason="a person said this is another company")
    m = index.match(name, krs=krs, nip=nip, regon=regon, country=country)
    if m.status == "review" and queue and not decided:
        store.queue_match(con, document_id=document_id, name_as_written=name, candidate_ids=m.candidates, reason=m.reason)
    return m


def new_entity_id(name: str) -> str:
    """Stable id for a company first seen in a document."""
    return "scan-" + re.sub(r"[^a-z0-9]+", "-", name_key(name) or fold(name)).strip("-")[:48]


