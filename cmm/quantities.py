"""Exact-word matching, numbers and dates, for the claim checker.

The AI returns the exact words it saw ("1,038 mld zł"). Code, not the AI, turns
them into a number, a unit and a currency. When a number can be read two ways
(1,038 = 1.038 or 1038) both readings are kept and the claim goes to review."""
from __future__ import annotations

import re
import unicodedata
from calendar import monthrange
from dataclasses import dataclass
from datetime import date

_CHARS = str.maketrans({"„": '"', "”": '"', "“": '"', "‘": "'", "’": "'", "«": '"', "»": '"', "–": "-", "—": "-",
                        "−": "-", "\u00a0": " ", "\u202f": " ", "\u2009": " "})


def norm(s: str) -> str:
    """One character in, one character out, except runs of whitespace; lower case."""
    s = unicodedata.normalize("NFC", s or "").translate(_CHARS)
    return re.sub(r"\s+", " ", s).strip().lower()


def find_phrase(phrase: str, text: str) -> tuple[int, int] | None:
    """Position of `phrase` in norm(text), as whole words and whole numbers:
    "5 mln" is not in "15 mln", and "038 mld" is not in "1,038 mld"."""
    p, t = norm(phrase), norm(text)
    if not p:
        return None
    pos = t.find(p)
    while pos >= 0:
        end = pos + len(p)
        ok = True
        if p[0].isalnum() and pos and t[pos - 1].isalnum():
            ok = False
        if p[-1].isalnum() and end < len(t) and t[end].isalnum():
            ok = False
        if p[0].isdigit() and (re.search(r"\d[.,]$", t[:pos])
                               or (re.match(r"\d{3}(?!\d)", p) and re.search(r"(?<!\d)\d{1,3} $", t[:pos]))):
            ok = False
        if p[-1].isdigit() and re.match(r"[.,]\d", t[end:]):
            ok = False
        if ok:
            return pos, end
        pos = t.find(p, pos + 1)
    return None


def phrase_in(phrase: str, text: str) -> bool:
    return find_phrase(phrase, text) is not None


# ---------------------------------------------------------------- numbers
SCALES = {"bn": 1e9, "billion": 1e9, "billions": 1e9, "mld": 1e9, "miliard": 1e9, "miliarda": 1e9, "miliardy": 1e9,
          "miliardów": 1e9, "m": 1e6, "mn": 1e6, "mm": 1e6, "million": 1e6, "millions": 1e6, "mln": 1e6, "milion": 1e6,
          "miliona": 1e6, "miliony": 1e6, "milionów": 1e6, "k": 1e3, "thousand": 1e3, "tys.": 1e3, "tys": 1e3,
          "tysiąc": 1e3, "tysiące": 1e3, "tysięcy": 1e3, "mt": None}   # Mt handled as a unit
CURRENCIES = {"us$": "USD", "usd": "USD", "$": "USD", "dolarów": "USD", "a$": "AUD", "aud": "AUD", "c$": "CAD",
              "cad": "CAD", "€": "EUR", "eur": "EUR", "euro": "EUR", "euros": "EUR", "£": "GBP", "gbp": "GBP",
              "zł": "PLN", "pln": "PLN", "złotych": "PLN", "złote": "PLN", "złoty": "PLN", "zloty": "PLN",
              "zlotys": "PLN", "zar": "ZAR", "chf": "CHF", "sek": "SEK"}
UNITS = {"t": "t", "ton": "t", "tons": "t", "tonne": "t", "tonnes": "t", "tona": "t", "tony": "t", "tonę": "t",
         "mt": "t", "kt": "t", "kg": "kg", "%": "%", "proc.": "%", "procent": "%", "percent": "%", "mw": "MW", "gwh": "GWh",
         "mwh": "MWh", "ha": "ha", "km": "km", "mm": "mm", "µm": "um", "tpa": "t", "tpy": "t", "ktpa": "t", "mtpa": "t"}
UNIT_FACTOR = {"kt": 1e3, "mt": 1e6, "ktpa": 1e3, "mtpa": 1e6}
_PER_YEAR = r"(?:\s?(?:/|per\s|a\s)\s?(?:yr|year|annum|rok|a)\b|\s(?:rocznie|w skali roku|annually|a year|pa)\b)"


def _alt(words) -> str:
    return "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))


_CUR, _SCALE, _UNIT = _alt(CURRENCIES), _alt(k for k in SCALES if k != "mt"), _alt(UNITS)
_NUM = r"\d{1,3}(?: \d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)*"
_QTY = re.compile(
    rf"(?:(?<![a-z])(?P<cur1>{_CUR})\s?)?(?<![\w.,])(?P<num>{_NUM})(?!\d)"
    rf"(?:\s?(?P<scale>{_SCALE})(?![a-zà-ž]))?"
    rf"(?:\s?(?P<cur2>{_CUR})(?![a-zà-ž]))?"
    rf"(?:\s?(?P<unit>{_UNIT})(?![a-zà-ž]))?(?P<peryear>{_PER_YEAR})?")


@dataclass(frozen=True)
class Quantity:
    raw: str
    values: tuple[float, ...]        # every possible reading; one value when it is clear
    currency: str = ""
    unit: str = ""
    per_year: bool = False
    start: int = 0
    end: int = 0

    @property
    def ambiguous(self) -> bool:
        return len(self.values) > 1

    @property
    def value(self) -> float | None:
        return self.values[0] if len(self.values) == 1 else None


def number_readings(num: str, lang: str = "") -> tuple[float, ...]:
    """'1,038' -> (1.038, 1038.0) unless the language settles it."""
    s = num.replace(" ", "")
    seps = [c for c in s if c in ".,"]
    if not seps:
        return (float(s),)
    if len(set(seps)) == 2:                          # the last separator is the decimal one
        dec = seps[-1]
        other = "," if dec == "." else "."
        return (float(s.replace(other, "").replace(dec, ".")),)
    sep = seps[0]
    thousands = float(s.replace(sep, ""))
    if len(seps) > 1:
        return (thousands,)
    head, tail = s.split(sep)
    decimal = float(f"{head}.{tail}")
    if len(tail) != 3 or head == "0" or " " in num:
        return (decimal,)
    if lang == "pl":
        return (decimal,) if sep == "," else (decimal, thousands)
    if lang == "en":
        return (thousands,) if sep == "," else (decimal,)
    return (decimal, thousands)


def guess_lang(text: str) -> str:
    """'pl', 'en' or '' (not sure). Only used where no language is recorded."""
    t = f" {norm(text)} "
    pl = len(re.findall(r"[ąćęłńóśźż]", t)) + 3 * len(re.findall(r" (?:zł|mld|mln|oraz|jest|spółka|przez|które|się|nie|dla) ", t))
    en = 3 * len(re.findall(r" (?:the|and|of|for|with|has|is|its|to|from) ", t))
    if pl > en and pl >= 2:
        return "pl"
    return "en" if en else ""


def parse_quantities(text: str, lang: str = "") -> list[Quantity]:
    """Every number in the text. Positions refer to norm(text)."""
    t = norm(text)
    out = []
    for m in _QTY.finditer(t):
        if re.search(r"(?:^|[^a-z])(?:q|h)$", t[:m.start("num")]):
            continue                                 # Q3, H1
        scale = SCALES.get(m.group("scale") or "", 1.0) or 1.0
        unit = m.group("unit") or ""
        factor = scale * UNIT_FACTOR.get(unit, 1.0)
        vals = tuple(sorted({round(v * factor, 6) for v in number_readings(m.group("num"), lang)}))
        cur = CURRENCIES.get(m.group("cur1") or "", "") or CURRENCIES.get(m.group("cur2") or "", "")
        out.append(Quantity(m.group(0).strip(), vals, cur, UNITS.get(unit, ""),
                            bool(m.group("peryear")) or unit in ("tpa", "tpy", "ktpa", "mtpa"), m.start(), m.end()))
    return out


def quantity_for(value_text: str, sentence: str, lang: str = "") -> Quantity | None:
    """The number in `sentence` that value_text points at. The whole quantity is
    read from the sentence, so "15,5" cannot lose its "mln zł"."""
    span = find_phrase(value_text, sentence)
    if span is None:
        return None
    hits = [q for q in parse_quantities(sentence, lang) if q.start < span[1] and q.end > span[0]]
    if not hits:
        return None
    return next((q for q in hits if q.currency or q.unit), hits[0])


def same_number(a: Quantity, b: Quantity) -> bool:
    close = any(abs(x - y) <= 1e-6 * max(1.0, abs(x), abs(y)) for x in a.values for y in b.values)
    return close and (not a.currency or not b.currency or a.currency == b.currency)


# ---------------------------------------------------------------- dates
_MONTHS = {}
for i, forms in enumerate([
        "january jan styczeń stycznia styczniu", "february feb luty lutego lutym", "march mar marzec marca marcu",
        "april apr kwiecień kwietnia kwietniu", "may maj maja maju", "june jun czerwiec czerwca czerwcu",
        "july jul lipiec lipca lipcu", "august aug sierpień sierpnia sierpniu",
        "september sept sep wrzesień września wrześniu", "october oct październik października październiku",
        "november nov listopad listopada listopadzie", "december dec grudzień grudnia grudniu"], 1):
    for w in forms.split():
        _MONTHS[w] = i
_MON = "|".join(sorted(_MONTHS, key=len, reverse=True))
_QUARTER = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "1": 1, "2": 2, "3": 3, "4": 4, "first": 1, "second": 2, "third": 3,
            "fourth": 4, "pierwszym": 1, "drugim": 2, "trzecim": 3, "czwartym": 4}


_DATES = re.compile(
    rf"(?<!\d)\d{{4}}-\d{{2}}-\d{{2}}(?!\d)|(?<!\d)\d{{1,2}}\.\d{{1,2}}\.\d{{4}}(?!\d)"
    rf"|(?<!\d)\d{{1,2}}(?:st|nd|rd|th)?\s(?:of\s)?(?:{_MON})\.?,?\s\d{{4}}(?!\d)"
    rf"|\b(?:{_MON})\.?\s\d{{1,2}}(?:st|nd|rd|th)?,?\s\d{{4}}(?!\d)|\b(?:{_MON})\.?\s\d{{4}}(?!\d)")


def take_out_dates(text: str) -> tuple[str, set]:
    """(the text without its full dates, the dates). "17.08.2026" and "17 August 2026" give the same date."""
    found = set()

    def out(m):
        d = parse_date(m[0])
        if d is None:
            return m[0]
        found.add(d)
        return " "

    return _DATES.sub(out, norm(text)), found


def _span(y: int, m1: int, m2: int) -> tuple[date, date]:
    return date(y, m1, 1), date(y, m2, monthrange(y, m2)[1])


def parse_date(text: str) -> tuple[date, date] | None:
    """(first day, last day) the words can mean, or None. "III kwartał 2027" is
    1 July to 30 September 2027. Also reads feed dates ("Tue, 03 Mar 2026 10:00 GMT")."""
    t = norm(text)
    try:
        m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})(?=t\d|\b)", t)
        if m:
            d = date(int(m[1]), int(m[2]), int(m[3]))
            return d, d
        m = re.search(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b", t)
        if m:
            d = date(int(m[3]), int(m[2]), int(m[1]))
            return d, d
        m = re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s(?:of\s)?({_MON})\.?,?\s(\d{{4}})\b", t)
        if m:
            d = date(int(m[3]), _MONTHS[m[2]], int(m[1]))
            return d, d
        m = re.search(rf"\b({_MON})\.?\s(\d{{1,2}})(?:st|nd|rd|th)?,?\s(\d{{4}})\b", t)
        if m:
            d = date(int(m[3]), _MONTHS[m[1]], int(m[2]))
            return d, d
        m = (re.search(r"\b(iv|iii|ii|i|[1-4]|first|second|third|fourth|pierwszym|drugim|trzecim|czwartym)\.?\s"
                       r"(?:kw\.?|kwarta[łl]\w*|quarter)\s(?:of\s)?(\d{4})\b", t)
             or re.search(r"\bq([1-4])\s?(\d{4})\b", t))
        if m:
            q = _QUARTER[m[1]]
            return _span(int(m[2]), 3 * q - 2, 3 * q)
        m = re.search(r"\b(ii|i|1|2|h1|h2|first|second|pierwsz\w+|drugi\w+)\.?\s?(?:półrocz\w+|poł\w+|half)?\s?(?:of\s)?(\d{4})\b", t)
        if m and (m[1] in ("h1", "h2") or re.search(r"półrocz|poł\w+|half", m[0])):
            first = m[1] in ("i", "1", "h1", "first") or m[1].startswith("pierwsz")
            return _span(int(m[2]), 1 if first else 7, 6 if first else 12)
        m = re.search(rf"\b({_MON})\.?\s(\d{{4}})\b", t)
        if m:
            return _span(int(m[2]), _MONTHS[m[1]], _MONTHS[m[1]])
        years = re.findall(r"(?<![\d.,])((?:19|20)\d{2})(?![\d]|[.,]\d)", t)
        if len(set(years)) == 1:
            return _span(int(years[0]), 1, 12)
    except ValueError:
        return None
    return None
