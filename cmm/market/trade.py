"""Imports by country of origin (UN Comtrade) and by country of dispatch
(Eurostat Comext), side by side.

The two sources answer different questions, so they are never added together:
  * origin   = where the goods were made or mined;
  * dispatch = for goods from another EU state, the state they were sent from.
             For goods from outside the EU, Comext also shows the origin.
Comtrade values are in USD, Comext values in EUR. No currency is converted."""
from __future__ import annotations

from .. import store
from ..config import load_config, resolve
from ..sources.trade_common import from_label, partner_name
from ..sources.trade_file import read_rows

BASES = {"origin": ("comtrade", "value_usd", "USD"), "dispatch": ("comext", "value_eur", "EUR")}
WORLD, SOUTH_AFRICA = "WORLD", "ZA"
AGGREGATES = (WORLD, "EXT_EU27_2020", "INT_EU27_2020")


def partner_code(raw: str, source: str) -> str:
    """Rows normally hold a code. A row saved under a full name is matched to its code."""
    return from_label(raw, source) or raw


def ensure_trade_data(con, hs_code: str | None = None, *, reporter: str = "PL", path: str | None = None) -> int:
    """Fill trade_flows from the saved research file where it holds nothing yet.

    An empty table gets the whole file. Otherwise only a source that has no
    annual rows for this code is filled, so newer figures are never replaced.
    Returns the number of rows added."""
    file = resolve(path or "research/trade_data_poland.csv")
    if reporter.upper() != "PL" or not file.exists():
        return 0
    if con.execute("SELECT 1 FROM trade_flows LIMIT 1").fetchone() is None:
        return store.save_trade_flows(con, read_rows(file, "PL")[0])
    if hs_code is None:
        return 0
    have = {r["source"] for r in store.list_trade_flows(con, hs_code=hs_code, reporter=reporter.upper())
            if len(r["period"]) == 4}
    missing = {"comext", "comtrade"} - have
    if not missing:
        return 0
    return store.save_trade_flows(con, [r for r in read_rows(file, "PL")[0]
                                        if r["hs_code"] == hs_code and r["source"] in missing])


def _pct(part, whole) -> float | None:
    return None if part is None or not whole else 100.0 * part / whole


def _unit(value, tonnes) -> float | None:
    return None if value is None or not tonnes else value / tonnes


def _bad_entry(rules, source, hs, period, partner) -> str:
    """Why a figure must not be used, or ''. A bad partner also spoils the total."""
    for r in rules:
        if (r["source"], str(r["period"])) == (source, period) and hs in [str(c) for c in r["hs_codes"]] \
                and partner in (r["partner"], WORLD):
            return r["reason"]
    return ""


def _one_basis(rows: list[dict], basis: str, hs: str, rules: list[dict], warnings: list[str]) -> tuple[list, dict]:
    source, value_key, currency = BASES[basis]
    cells: dict[tuple, dict] = {}
    for r in rows:
        if r["source"] != source or r["partner_basis"] != basis:
            continue
        code, period = partner_code(r["partner"], source), r["period"]
        name = partner_name(code)
        old = cells.get((period, code))
        if old:                         # the same country saved once by name and once by code
            if (old["quantity_t"], old["value"]) != (r["quantity_t"], r[value_key]):
                warnings.append(f"{source} {period}: two different rows for {name}. The later one is shown, not the sum.")
            if old["row_id"] > r["id"]:
                continue
        reason = _bad_entry(rules, source, hs, period, code)
        cells[(period, code)] = {
            "row_id": r["id"], "period": period, "partner": name, "partner_code": code, "quantity_t": r["quantity_t"], "value": r[value_key],
            "currency": currency, "unit_value": _unit(r[value_key], r["quantity_t"]), "unit": f"{currency}/t",
            "usable": not reason, "note": reason, "provisional": bool(r["provisional"]),
            "source": source, "source_url": r["source_url"], "accessed_date": r["accessed_date"],
        }
    totals: dict[str, dict] = {}
    for (period, code), c in cells.items():
        if code in AGGREGATES:
            totals.setdefault(period, {})[code] = c
    partners = []
    for (period, code), c in cells.items():
        if code in AGGREGATES:
            continue
        world = totals.get(period, {}).get(WORLD)
        ok = world and world["usable"] and c["usable"]
        partners.append(dict(c, share_pct=_pct(c["quantity_t"], world["quantity_t"]) if ok else None,
                             value_share_pct=_pct(c["value"], world["value"]) if ok else None))
    partners.sort(key=lambda c: (-int(c["period"]), -(c["quantity_t"] or 0), -(c["value"] or 0), c["partner"]))
    return partners, totals


def _south_africa(year: str, partners: list[dict], totals: dict) -> dict:
    world = totals.get(year, {}).get(WORLD)
    row = next((p for p in partners if p["period"] == year and p["partner_code"] == SOUTH_AFRICA), None)
    out = {"quantity_t": None, "world_t": None, "share_pct": None, "unit_value": None, "note": ""}
    if not world:
        return dict(out, note="no total for this year")
    out["world_t"] = world["quantity_t"]
    if row:
        out.update(quantity_t=row["quantity_t"], unit_value=row["unit_value"], share_pct=row["share_pct"])
    else:
        out.update(quantity_t=0.0, note="none recorded")
        if world["usable"] and world["quantity_t"]:
            out["share_pct"] = 0.0
    if not world["usable"]:
        out["note"] = "not usable: " + world["note"]
    elif world["quantity_t"] is None:
        out["note"] = "the source gives no total weight"
    return out


def trade_view(con, hs_code: str, reporter: str = "PL", years: int = 5, *, cfg: dict | None = None) -> dict:
    """Imports of one customs code, by origin and by dispatch, never added together.

    by_origin and by_dispatch hold one row per partner and year, newest first.
    totals has the WORLD and EU rows. south_africa has both shares per year."""
    if years < 1:
        raise ValueError("years must be 1 or more")
    hs, reporter = str(hs_code).strip(), reporter.strip().upper()
    settings = (cfg or load_config()).get("market", {}).get("trade", {})
    loaded = ensure_trade_data(con, hs, reporter=reporter, path=settings.get("research_file"))
    found = [r for r in store.list_trade_flows(con, hs_code=hs, reporter=reporter) if len(r["period"]) == 4]
    # Counted back from the newest year held, so a missing year shows as a gap.
    newest = max((int(r["period"]) for r in found), default=None)
    span = [str(y) for y in range(newest - years + 1, newest + 1)] if newest else []
    rows = [r for r in found if r["period"] in span]
    imports = [r for r in rows if r["flow"] == "import"]
    rules, warnings, gaps = settings.get("unusable") or [], [], []

    by_origin, tot_origin = _one_basis(imports, "origin", hs, rules, warnings)
    by_dispatch, tot_dispatch = _one_basis(imports, "dispatch", hs, rules, warnings)
    _, tot_exports = _one_basis([r for r in rows if r["flow"] == "export"], "dispatch", hs, [], [])

    if not rows:
        gaps.append(f"No annual trade figures held for code {hs} and reporter {reporter}.")
    tolerance = float(settings.get("total_mismatch_pct", 10))
    for basis, totals, partners in (("origin", tot_origin, by_origin), ("dispatch", tot_dispatch, by_dispatch)):
        source = BASES[basis][0].capitalize()
        if rows and not totals and not partners:
            gaps.append(f"{source}: this code was not pulled, so there is no table by {basis}.")
            continue
        for y in span:
            world = totals.get(y, {}).get(WORLD)
            if world is None:
                gaps.append(f"{source} {y}: no total.")
            elif world["quantity_t"] is None:
                gaps.append(f"{source} {y}: the source gives no total weight. It is left blank, so there is no share by weight.")
            blank = [p["partner"] for p in partners if p["period"] == y and p["quantity_t"] is None]
            if blank:
                gaps.append(f"{source} {y}: no weight for {', '.join(blank)}.")
            for p in partners:
                if p["period"] == y and not p["usable"]:
                    warnings.append(f"{source} {y}, {p['partner']}: do not use. {p['note']}")
    for y in span:
        a, b = tot_origin.get(y, {}).get(WORLD), tot_dispatch.get(y, {}).get(WORLD)
        if a and b and a["quantity_t"] and b["quantity_t"]:
            gap = 100 * abs(a["quantity_t"] - b["quantity_t"]) / max(a["quantity_t"], b["quantity_t"])
            if gap > tolerance:
                warnings.append(f"{y}: the two totals differ by {gap:.0f}% ({a['quantity_t']:,.0f} t in Comtrade, "
                                f"{b['quantity_t']:,.0f} t in Comext).")
    if rows:
        warnings += (settings.get("standing_warnings") or []) + ((settings.get("code_warnings") or {}).get(hs) or [])
    if any(r["provisional"] for r in imports):
        warnings.append("Some figures are provisional.")

    seen, sources = set(), []
    for r in sorted(imports, key=lambda r: (r["source"], r["period"])):
        if r["source_url"] and r["source_url"] not in seen:
            seen.add(r["source_url"])
            sources.append({"source": r["source"], "partner_basis": r["partner_basis"], "url": r["source_url"],
                            "accessed_date": r["accessed_date"]})
    return {
        "hs_code": hs, "reporter": reporter, "years": span,
        "description": next((r["description"] for r in imports if r["source"] == "comext" and r["description"]),
                            next((r["description"] for r in imports if r["description"]), "")),
        "by_origin": by_origin, "by_dispatch": by_dispatch,
        "totals": {"origin": tot_origin, "dispatch": tot_dispatch, "exports_by_dispatch": tot_exports},
        "south_africa": [{"period": y, "origin": _south_africa(y, by_origin, tot_origin),
                          "dispatch": _south_africa(y, by_dispatch, tot_dispatch)} for y in reversed(span)],
        "basis_notes": {"origin": "UN Comtrade: country where the goods were made or mined. USD.",
                        "dispatch": "Eurostat Comext: for goods from the EU, the state they were sent from. EUR."},
        "never_add": "The two tables count the same goods in two ways. Do not add them together.",
        "gaps": gaps, "warnings": warnings, "sources": sources, "rows_loaded_from_file": loaded,
    }
