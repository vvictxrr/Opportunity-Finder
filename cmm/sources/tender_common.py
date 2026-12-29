"""Shared by the tender sources (ted, bzp): which notices matter, and reading
tonnes out of a title. The search words are in the country pack
(tender_commodities), because they are in the country's language."""
from __future__ import annotations

import re
from functools import lru_cache

from ..quantities import number_readings

# "Mg" (capital M) is a tonne in Polish official texts; "mg" is a milligram.
_TONNES = re.compile(r"(?<![\w.,])(\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)*)\s*(tys\.?\s*)?"
                     r"(t|T|[Tt]on(?:y|ę|a|ami)?|TON|Mg)(?![\w/])")


@lru_cache(maxsize=512)
def _re(p: str) -> re.Pattern:
    return re.compile(p, re.I)


def commodities_for(titles: str, description: str, commodities: list[dict]) -> list[str]:
    """English names of the commodities a notice is about, in the pack's order.
    `match` is looked for in the title and lot titles, `match_text` also in the
    description. `exclude` removes look-alikes before anything is compared."""
    out = []
    for c in commodities:
        drop = _re(c["exclude"]) if c.get("exclude") else None
        t = drop.sub(" ", titles) if drop else titles
        d = drop.sub(" ", description) if drop else description
        if (c.get("match") and _re(c["match"]).search(t)) or (c.get("match_text") and _re(c["match_text"]).search(f"{t}\n{d}")):
            if c["commodity"] not in out:
                out.append(c["commodity"])
    return out


def tonnes_in(text: str, lang: str = "pl") -> list[tuple[str, float | None]]:
    """[(words as written, tonnes)]. Tonnes is None when the number is ambiguous."""
    out = []
    for m in _TONNES.finditer(text or ""):
        readings = number_readings(m.group(1).replace("\u00a0", " ").replace("\u202f", " "), lang)
        value = readings[0] * (1000 if m.group(2) else 1) if len(readings) == 1 else None
        out.append((re.sub(r"\s+", " ", m.group(0)).strip(), value))
    return out


def quantity(title: str, lots: list[str], description: str = "", lang: str = "pl") -> tuple[str, float | None]:
    """(words as written, tonnes). A number is given only when it is clear:
    one figure in the title, or one in every lot title (added up), or a single
    figure in the description that is called a quantity ('w ilości ...')."""
    found = tonnes_in(title, lang)
    if found:
        return "; ".join(dict.fromkeys(w for w, _ in found)), found[0][1] if len({v for _, v in found}) == 1 else None
    per_lot = [tonnes_in(x, lang) for x in lots]
    if any(per_lot):
        words = "; ".join(dict.fromkeys(w for f in per_lot for w, _ in f))
        clear = all(len({v for _, v in f}) == 1 and f[0][1] is not None for f in per_lot)
        return words, sum(f[0][1] for f in per_lot) if clear else None
    found = tonnes_in(description, lang)
    if not found:
        return "", None
    words = "; ".join(dict.fromkeys(w for w, _ in found[:5]))
    first = description.find(found[0][0].split()[0])
    named = re.search(r"ilo[śs][ćc]|quantit|łącznie", description[max(0, first - 60):first], re.I)
    return words, found[0][1] if len({v for _, v in found}) == 1 and named else None


def add_period(start: str, value: int, unit: str) -> str:
    """The last day of a contract that runs `value` DAY/WEEK/MONTH/YEAR from `start` (YYYY-MM-DD)."""
    from calendar import monthrange
    from datetime import date, timedelta

    y, m, d = (int(x) for x in start.split("-"))
    if unit in ("DAY", "WEEK"):
        return (date(y, m, d) + timedelta(days=value * (7 if unit == "WEEK" else 1))).isoformat()
    months = {"MONTH": value, "YEAR": 12 * value}.get(unit)
    if months is None:
        return ""
    y, m = y + (m - 1 + months) // 12, (m - 1 + months) % 12 + 1
    return date(y, m, min(d, monthrange(y, m)[1])).isoformat()
