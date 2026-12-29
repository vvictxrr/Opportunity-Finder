"""What the reports may print: accepted claims, each with a note that names its
source, dates, evidence level and label.

Text is a list of runs: a plain string, or one of
  ("ref", [1, 2])            note numbers
  ("mark", "Inferred")       a warning shown in the text itself
  ("b", text), ("i", text)   bold, italic
  ("link", text, url)"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..fit import cite
from ..safe import safe_url

LEVELS = {"register_filing": "register or filing", "full_document": "full document read", "news_article": "news article read",
          "search_summary": "search summary only, page not opened", "statistics": "official statistics"}
LABELS = {"stated": "stated by the source", "inferred": "inferred by us", "unverified": "not verified"}
MARKS = {"inferred": "Inferred", "unverified": "Not verified"}
ASSERTIONS = {"planned": "a plan, not done", "conditional": "conditional", "reported_by_others": "reported by another party",
              "ended": "ended", "negated": "the source says it did not happen"}
LANGUAGES = {"pl": "Polish", "de": "German", "cs": "Czech", "fr": "French", "es": "Spanish"}
OUR_VIEW = "Our view"
_MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def day(text: str) -> str:
    """2026-07-22 -> 22 Jul 2026. Shorter dates and other words stay readable."""
    m = re.fullmatch(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?", (text or "").strip()[:10])
    if not m:
        return (text or "").strip()
    y, mo, d = m.groups()
    return " ".join(filter(None, [str(int(d)) if d else "", _MONTHS[int(mo) - 1] if mo else "", y]))


def sentence(text: str) -> str:
    """One clean line that ends in a full stop."""
    t = " ".join((text or "").split()).replace(" \u2014 ", ", ").replace("\u2014", ", ")
    return t if not t or t[-1] in ".?!" else t + "."


def plain(runs) -> str:
    """The words of a text, with note numbers and marks in brackets."""
    out = []
    for r in [runs] if isinstance(runs, str) else runs:
        if isinstance(r, str):
            out.append(r)
        elif r[0] == "ref":
            out.append(ref_text(r[1]))
        elif r[0] == "mark":
            out.append(f"[{r[1]}]")
        else:
            out.append(r[1])
    return "".join(out)


def ref_text(numbers) -> str:
    return "[" + ", ".join(str(n) for n in numbers) + "]"


def bound(runs) -> list:
    """The same text with no line break just before a note number or a mark, or inside a mark."""
    out = [runs] if isinstance(runs, str) else list(runs)
    for i, r in enumerate(out):
        if isinstance(r, str) and i + 1 < len(out) and not isinstance(out[i + 1], str) and out[i + 1][0] in ("ref", "mark") and r.endswith(" "):
            out[i] = r[:-1] + "\u00a0"
        elif not isinstance(r, str) and r[0] == "mark":
            out[i] = ("mark", r[1].replace(" ", "\u00a0"))
    return out


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    published: str = ""
    accessed: str = ""
    level: str = "full_document"          # a key of LEVELS, or "opinion"
    label: str = "stated"
    extra: str = ""                       # said at the end of the note


@dataclass
class Notes:
    """Numbers the notes of one document. The same source, dates and label keep
    one number. Each page prints the notes it uses."""
    accepted: dict[int, dict]                              # claim id -> claim; nothing else can be cited
    items: list[Source] = field(default_factory=list)
    page: set[int] = field(default_factory=set)
    printed: set[int] = field(default_factory=set)         # claim ids

    def copy(self) -> "Notes":
        return Notes(self.accepted, list(self.items), set(self.page), set(self.printed))

    def number(self, s: Source) -> int:
        if s not in self.items:
            self.items.append(s)
        n = self.items.index(s) + 1
        self.page.add(n)
        return n

    def claim_number(self, c: dict) -> int:
        """Raises if the claim is not accepted: a report cannot print it."""
        c = self.accepted.get(c["id"])
        if c is None:
            raise ValueError("this claim is not accepted, so it cannot be printed")
        self.printed.add(c["id"])
        extra = ASSERTIONS.get(c["assertion"], "")
        if c["label"] == "inferred":
            by_ref = {x["evidence_ref"]: x for x in self.accepted.values() if x["evidence_ref"]}
            refs = [r.strip() for t in c["reasons"] or [] if t.startswith("inferred from:") for r in t[14:].split(",")]
            names = list(dict.fromkeys(by_ref[r]["source_name"] for r in refs if r in by_ref))
            names = [n for n in names if n != c["source_name"]]
            extra = "; ".join(filter(None, [extra, "it also rests on " + " and ".join(names) if names else ""]))
        if c["url_uncertain"]:
            extra = "; ".join(filter(None, [extra, "address not certain"]))
        return self.number(Source(c["source_name"] or c["source_url"] or "Source not named", c["source_url"], c["published_date"],
                                  c["accessed_date"], c["evidence_level"], c["label"], extra))

    def end_page(self) -> list[tuple[int, list]]:
        out = [(n, note_runs(self.items[n - 1])) for n in sorted(self.page)]
        self.page = set()
        return out


def note_runs(s: Source) -> list:
    name = " ".join(s.name.split()).rstrip(".")
    if s.level == "opinion":
        return [f"{name}."]
    url = safe_url(s.url)
    when = f"published {day(s.published)}" if s.published else "" if "undated" in name else "undated"
    bits = filter(None, [when, f"read {day(s.accessed)}" if s.accessed else "access date not recorded", LEVELS[s.level], LABELS[s.label], s.extra])
    return [("link", name, url) if url else name, "; " + "; ".join(bits) + "."]


VIEW_SOURCE = Source("Our own judgement or general knowledge of the trade. No source states it", "", level="opinion")


def said(c: dict, notes: Notes, *, text: str = "") -> list:
    """The claim in one plain sentence, its warning mark and its note."""
    words = sentence(text or c["statement"] or c["quote_english"] or c["quote_original"])
    ref = ("ref", [notes.claim_number(c)])
    mark = MARKS.get(c["label"])
    return [words, " ", ("mark", mark), " ", ref] if mark else [words, " ", ref]


def view(text: str, notes: Notes) -> list:
    return [sentence(text), " ", ("mark", OUR_VIEW), " ", ("ref", [notes.number(VIEW_SOURCE)])]


def quote(c: dict, notes: Notes) -> list | None:
    """The source's own words. A translation is marked as one."""
    lang = (c["quote_lang"] or "en").lower()
    words = c["quote_original"] if lang == "en" else c["quote_english"]
    if c["label"] != "stated" or not words or len(words) > 260 or len(words.split()) < 6 or words.startswith(("(", "\"")):
        return None
    out = ["In the source’s words: “" + " ".join(words.split()).rstrip(".") + ".”"]
    if lang != "en":
        how = "Translation" if c["translation_status"] == "human" else "Machine translation"
        out.append(f" ({how} from {LANGUAGES.get(lang, lang)}.)")
    return [*out, " ", ("ref", [notes.claim_number(c)])]


# ---------------------------------------------------------------- tying curated text to claims
_COMMON = set("""about after again against also always another because been before being below between both cannot could does down each
every from full further give given gives have held help here into itself keep know known last less like long look made make makes many
more most much must need needs never none only other over part said same says seen shall should since small some still such take than that
their them then there these they thing this those through time under until upon very want wants well were what when where which while will
with within would year years your company companies group source sources opened polish poland""".split())


def _numbers(text: str) -> set[str]:
    t = re.sub(r"(?<=\d)[ ,\u00a0](?=\d{3}\b)", "", text or "")
    return {n.rstrip("0").rstrip(".") if "." in n else n for n in re.findall(r"\d+(?:\.\d+)?", t)}


def _stems(text: str) -> set[str]:
    return {w[:5] for w in re.findall(r"[^\W\d_]{4,}", (text or "").lower()) if w not in _COMMON}


def supporting(text: str, claims: list[dict]) -> dict | None:
    """The claim this curated sentence is about, or None if that is not clear.
    Used to choose which claim to print, never to vouch for the sentence."""
    want, nums, best, top = _stems(text), _numbers(text), None, 0.0
    for c in claims:
        body = f"{c['statement']} {c['quote_english']}"
        shared = len(want & _stems(body))
        dates = f"{c['date_start']} {c['published_date']}"
        score = shared + 1.5 * len(nums & (_numbers(body) | _numbers(dates.replace("-", " "))))
        if shared >= 2 and score >= 0.34 * len(want) and score > top:
            best, top = c, score
    return best


def numbers_known(text: str, claims: list[dict]) -> bool:
    """True if every number in the text is in the claims."""
    have = set()
    for c in claims:
        have |= _numbers(" ".join(str(c[k] or "") for k in ("statement", "quote_original", "quote_english", "value_text", "date_text")))
        have |= {str(int(x)) for d in (c["date_start"], c["date_end"], c["published_date"]) for x in re.findall(r"\d+", d or "")}
    return _numbers(text) <= have


# ---------------------------------------------------------------- the "why it fits" paragraph
_WEB = re.compile(r"\s*\((?P<name>[^()]*?),\s*(?P<url>https?://[^\s,)]+)(?P<more>[^,)]*), read (?P<date>[^)]+)\)")


@dataclass
class Fit:
    key: list[dict]                       # the claims the paragraph rests on, in its order
    reasons: list[list]                   # runs: why the material suits this business
    missing: str
    against: list[dict]                   # claims, or
    against_text: str                     # words, if no single claim carries it


def read_fit(paragraph: str, claims: list[dict], notes: Notes) -> Fit:
    """Takes the scorer's paragraph apart, so that its brackets become notes."""
    body, _, against = paragraph.partition("The strongest reason against: ")
    body, _, missing = body.partition("Still to find out: ")

    def pull(text: str) -> tuple[list[dict], str]:
        found = []
        for c in sorted(claims, key=lambda c: -len(c["statement"])):
            words = " ".join((c["statement"] or c["quote_english"] or c["quote_original"]).split()).rstrip(". ")
            start = f"{words} {cite({**c, 'about': ''})[:-1]}"
            m = words and re.search(re.escape(start) + r"(?:; about [^;]*?)?\)\.?", text, re.I)
            if m:
                found.append((m.start(), c))
                text = text[:m.start()] + " " * (m.end() - m.start()) + text[m.end():]
        return [c for _, c in sorted(found, key=lambda f: f[0])], text

    key, rest = pull(body)
    against_claims, against_rest = pull(against)
    reasons, pos = [], 0
    for m in _WEB.finditer(rest):
        n = notes.number(Source(m["name"].strip(), m["url"], "", _iso(m["date"])))
        reasons.append([sentence(rest[pos:m.start()]), " ", ("ref", [n])])
        pos = m.end() + (rest[m.end():m.end() + 1] == ".")
    if tail := " ".join(rest[pos:].split()):
        reasons.append([tail])
    return Fit(key, reasons, " ".join(missing.split()), against_claims, " ".join(against_rest.split()))


def _iso(text: str) -> str:
    """28 December 2026 -> 2026-12-28; anything else unchanged."""
    m = re.fullmatch(r"(\d{1,2}) (\w{3})\w* (\d{4})", text.strip())
    return f"{m[3]}-{_MONTHS.index(m[2]) + 1:02d}-{int(m[1]):02d}" if m and m[2] in _MONTHS else text.strip()
