"""Shared by the trade sources (comext, comtrade, trade_file).

Partner codes. Both sources use one code list (partners.csv): the two-letter
country code, plus WORLD, EXT_EU27_2020 and INT_EU27_2020 for totals, and
UN<number> for UN groups with no country code, such as UN568 "Other Europe, nes".
The UN's "Other Asia, nes" is stored as TW, the UN's usual convention for Taiwan.

What a partner means. In Comext it is the country the goods were sent from
('dispatch'). In Poland's Comtrade data it is the country of origin ('origin').
The two are stored apart and must never be added together."""
from __future__ import annotations

import csv
from datetime import date
from functools import lru_cache
from pathlib import Path

TOTALS = ("WORLD", "EXT_EU27_2020", "INT_EU27_2020")


@lru_cache(maxsize=1)
def _partners() -> dict[str, dict]:
    with open(Path(__file__).with_name("partners.csv"), encoding="utf-8", newline="") as f:
        return {r["code"]: r for r in csv.DictReader(f)}


@lru_cache(maxsize=4)
def _by(column: str) -> dict[str, str]:
    return {r[column]: code for code, r in _partners().items() if r[column]}


def partner_name(code: str) -> str:
    """English name for a partner code; the code itself if unknown."""
    return _partners().get(code, {}).get("name") or code


def from_comext_code(code: str) -> str:
    return _by("comext_code").get(code, code)


def from_comtrade_code(code) -> str:
    return _by("comtrade_code").get(str(code), f"UN{code}")


def from_label(label: str, source: str) -> str | None:
    """Code for a partner name as each source writes it. None if unknown."""
    return _by(f"{source}_label").get(label.strip())


def complete_years(count: int, today: date | None = None) -> list[int]:
    """The last `count` full years. December figures appear in the following
    spring, so a year counts as full from 1 April of the next one."""
    today = today or date.today()
    last = today.year - (1 if (today.month, today.day) >= (4, 1) else 2)
    return list(range(last - count + 1, last + 1))
