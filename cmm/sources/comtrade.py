"""UN Comtrade, public preview service (no key). Yearly imports.

Used next to Comext because Poland reports the country of ORIGIN here. Values
are in US dollars. The preview returns at most 500 rows a request, so each
request asks for one product and one year. Weight is left empty where the UN
has none (it sends 0)."""
from __future__ import annotations

import json
from datetime import date

from .. import db, store
from .trade_common import complete_years, from_comtrade_code

URL = "https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode={reporter}&period={year}&cmdCode={hs}&flowCode=M"
PREVIEW_LIMIT = 500


def parse(js: dict, *, url: str, reporter: str, accessed: str) -> list[dict]:
    """One row per partner. Splits by transport, customs procedure or second
    partner are left out: they repeat the same goods."""
    rows = []
    for r in js.get("data") or []:
        if r.get("partner2Code") or r.get("motCode") or r.get("customsCode") != "C00" or str(r.get("mosCode")) != "0":
            continue
        rows.append({"source": "comtrade", "partner_basis": "origin", "reporter": reporter,
                     "partner": from_comtrade_code(r["partnerCode"]), "flow": "import", "hs_code": r["cmdCode"],
                     "description": "", "period": str(r["period"]),
                     "quantity_t": round(r["netWgt"] / 1000, 3) if r.get("netWgt") else None,
                     "value_eur": None, "value_usd": r.get("primaryValue"), "provisional": 0,
                     "source_url": url, "accessed_date": accessed})
    return rows


def collect(con, fetcher, run_id, cfg, src):
    label = src.get("label", "UN Comtrade")
    for hs in src.get("products") or cfg["trade_products"]["comtrade"]:
        for year in complete_years(int(src.get("years", 2))):
            url = URL.format(reporter=src["reporter_code"], year=year, hs=hs)
            res = fetcher.get(url, cache_hours=float(src.get("cache_hours", 720)))
            if not res.ok:
                db.log_source(con, run_id, label, url, res.status, f"{hs} {year}: {res.detail}")
                continue
            try:
                js = json.loads(res.text)
                rows = parse(js, url=url, reporter=src.get("reporter", src.get("country", "")), accessed=date.today().isoformat())
            except (ValueError, KeyError, TypeError) as e:
                db.log_source(con, run_id, label, url, "parse_error", f"{hs} {year}: {e!r}")
                continue
            n = store.save_trade_flows(con, rows)
            cut = "; the preview limit was reached, rows may be missing" if len(js.get("data") or []) >= PREVIEW_LIMIT else ""
            db.log_source(con, run_id, label, url, res.status if n else "no_items", f"{hs} {year}: {n} rows{cut}")
    return []
