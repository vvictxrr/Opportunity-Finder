"""Eurostat Comext: EU trade by product and country (dataset DS-045409).

Yearly figures, one request per product. The partner is the country the goods
were DISPATCHED from, not where they were mined or made: South African ore that
arrives through Germany is counted as German. Years that are not complete are
left out. Free to reuse if Eurostat is named as the source."""
from __future__ import annotations

import json
from datetime import date

from .. import db, store
from .trade_common import TOTALS, complete_years, from_comext_code

URL = ("https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409"
       "?format=JSON&lang=EN&freq=A&reporter={reporter}&product={hs}&flow=1&flow=2"
       "&indicators=VALUE_IN_EUROS&indicators=QUANTITY_IN_100KG&sinceTimePeriod={since}")
FLOWS = {"1": "import", "2": "export"}


def cells(js: dict):
    """Yield ({dimension: code}, value) from a JSON-stat reply. The reply lists
    only cells that have data; a missing cell is 'no data', not zero."""
    names = [{pos: code for code, pos in js["dimension"][d]["category"]["index"].items()} for d in js["id"]]
    for key, value in js["value"].items():
        n, pos = int(key), []
        for size in reversed(js["size"]):
            n, r = divmod(n, size)
            pos.append(r)
        yield {d: names[i][p] for i, (d, p) in enumerate(zip(js["id"], reversed(pos)))}, value


def parse(js: dict, *, url: str, years, accessed: str) -> list[dict]:
    """trade_flows rows. Overlapping totals (euro area, EU28) are left out."""
    if not js.get("value"):
        return []
    labels = js["dimension"]["product"]["category"].get("label", {})
    grouped: dict[tuple, dict] = {}
    for d, value in cells(js):
        if d["time"].isdigit() and int(d["time"]) in years and (len(d["partner"]) == 2 or d["partner"] in TOTALS):
            grouped.setdefault((d["reporter"], d["product"], d["time"], d["flow"], d["partner"]), {})[d["indicators"]] = value
    rows = []
    for (reporter, hs, year, flow, partner), v in sorted(grouped.items()):
        eur, kg100 = v.get("VALUE_IN_EUROS"), v.get("QUANTITY_IN_100KG")
        if not eur and not kg100:
            continue
        rows.append({"source": "comext", "partner_basis": "dispatch", "reporter": reporter, "partner": from_comext_code(partner),
                     "flow": FLOWS[flow], "hs_code": hs, "description": labels.get(hs, ""), "period": year,
                     "quantity_t": None if kg100 is None else round(kg100 / 10, 3), "value_eur": eur, "value_usd": None,
                     "provisional": 0, "source_url": url, "accessed_date": accessed})
    return rows


def world_gaps(rows: list[dict]) -> list[str]:
    """Where the single countries do not add up to the world total."""
    total, parts = {}, {}
    for r in rows:
        key = (r["hs_code"], r["period"], r["flow"])
        if r["partner"] == "WORLD":
            total[key] = r["value_eur"] or 0
        elif r["partner"] not in TOTALS:
            parts[key] = parts.get(key, 0) + (r["value_eur"] or 0)
    return [f"{'/'.join(k)}: world {t:,.0f}, countries {parts.get(k, 0):,.0f}" for k, t in total.items()
            if abs(t - parts.get(k, 0)) > max(2, 0.001 * t)]


def collect(con, fetcher, run_id, cfg, src):
    years = complete_years(int(src.get("years", 5)))
    label = src.get("label", "Eurostat Comext")
    for hs in src.get("products") or cfg["trade_products"]["comext"]:
        url = URL.format(reporter=src.get("reporter", src.get("country", "PL")), hs=hs, since=years[0])
        res = fetcher.get(url, cache_hours=float(src.get("cache_hours", 168)))
        if not res.ok:
            db.log_source(con, run_id, label, url, res.status, f"{hs}: {res.detail}")
            continue
        try:
            rows = parse(json.loads(res.text), url=url, years=years, accessed=date.today().isoformat())
        except (ValueError, KeyError, TypeError) as e:
            db.log_source(con, run_id, label, url, "parse_error", f"{hs}: {e!r}")
            continue
        n = store.save_trade_flows(con, rows)
        gaps = world_gaps(rows)
        db.log_source(con, run_id, label, url, res.status if n else "no_items",
                      f"{hs}: {n} rows" + (f"; does not add up: {'; '.join(gaps[:3])}" if gaps else ""))
    return []
