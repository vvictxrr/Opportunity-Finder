#!/usr/bin/env python3
"""Pull Polish trade data for the group's commodities and write research/trade_data_poland.csv.

Sources (official only):
  * Eurostat Comext, dataset DS-045409, annual, reporter Poland (EUR, quantity in 100 kg -> divided by 10 for tonnes)
  * UN Comtrade public preview API, annual, reporter 616 (USD, netWgt in kg -> divided by 1000 for tonnes)

IMPORTANT: the two sources use a different partner for trade inside the EU. Comext shows the member state the goods were
dispatched from. Poland's Comtrade data show the country of origin. Do not add the two together, and use the Comtrade
rows for "how much is South African". The start of the description column says which source a row comes from.

Checks: individual partners must add up to WORLD for every code/year/flow (Comext); any gap is printed.
Usage: python3 pull_trade_data.py [--cache DIR]      (waits 5 s between requests to the same host)
Only the standard library is used.
"""
import argparse, csv, datetime, json, pathlib, sys, time, urllib.error, urllib.request

YEARS = [2021, 2022, 2023, 2024, 2025]
PARTIAL = "2026"                      # incomplete year: printed as a check, never written to the CSV
COMEXT = ("https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409"
          "?format=JSON&freq=A&reporter=PL&product={hs}&flow=1&flow=2"
          "&indicators=VALUE_IN_EUROS&indicators=QUANTITY_IN_100KG&sinceTimePeriod=2021")
COMTRADE = ("https://comtradeapi.un.org/public/v1/preview/C/A/HS"
            "?reporterCode=616&period={year}&cmdCode={hs}&flowCode=M")
COMTRADE_AREAS = "https://comtradeapi.un.org/files/v1/app/reference/partnerAreas.json"

CODES = """2610 2602 261510 261590 261710
2701 270111 270112 27011210 27011290 270119 2704
7202 720211 720219 720221 720229 720230 720241 720249 720250 720260 720270 720280 720291 720292 720293 720299
8110 811010 811020 811090 8104 810411 810419 810420 810430 810490
8111 282010 282090 282530 282580 28419030 284130 281910 281990
8112 811221 811222 811229 811292 81129291 811299""".split()
COMTRADE_CODES = ("2610 2602 2701 270112 7202 8110 8104 282530 8112 720211 720219 720221 720230 720241 720249 720292 "
                  "811010 810411 810419 282010 282580 284130 281910").split()
WORLD, EXTRA, INTRA = "WORLD", "EXT_EU27_2020", "INT_EU27_2020"
NAMES = {WORLD: "World", EXTRA: "Extra-EU27 (total)", INTRA: "Intra-EU27 (total)"}
_last = {}


def get(url, cache):
    f = cache / ("".join(c if c.isalnum() else "_" for c in url.split("//")[1])[-180:] + ".json") if cache else None
    if f and f.exists():
        return json.loads(f.read_text())
    host = url.split("/")[2]
    for attempt in range(4):
        time.sleep(max(0, 5 * (attempt + 1) - (time.time() - _last.get(host, 0))))
        _last[host] = time.time()
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                data = json.loads(r.read().decode("utf-8-sig"))
            break
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            print("retry", attempt, url, e, file=sys.stderr)
            if attempt == 3:
                raise
    if f:
        f.write_text(json.dumps(data))
    return data


def cells(js):
    """Yield (dict of dimension codes, value) from a JSON-stat reply."""
    idx = [{v: k for k, v in js["dimension"][d]["category"]["index"].items()} for d in js["id"]]
    for key, val in js["value"].items():
        n, pos = int(key), []
        for size in reversed(js["size"]):
            n, r = divmod(n, size)
            pos.append(r)
        yield dict(zip(js["id"], (idx[i][p] for i, p in enumerate(reversed(pos))))), val


def comext(hs, cache, today):
    url = COMEXT.format(hs=hs)
    js = get(url, cache)
    if not js.get("value"):
        print("NO DATA", hs); return []
    label = js["dimension"]["partner"]["category"]["label"]
    desc = js["dimension"]["product"]["category"]["label"][hs]
    t = {}
    for d, v in cells(js):
        t.setdefault((d["time"], d["flow"], d["partner"]), {})[d["indicators"]] = v
    rows = []
    for (year, flow, p), v in sorted(t.items()):
        eur, kg100 = v.get("VALUE_IN_EUROS") or 0, v.get("QUANTITY_IN_100KG") or 0
        if len(p) > 2 and p not in NAMES or not (eur or kg100):
            continue            # overlapping aggregates such as EU28, euro area
        if year == PARTIAL:
            if p in (WORLD, "ZA"):
                print(f"PARTIAL {hs} {year} flow{flow} {p}: {kg100/10:,.0f} t EUR {eur:,.0f}")
            continue
        rows.append({"hs": hs, "description": "[Comext, EU trade by country of dispatch] " + desc, "year": int(year), "flow": {"1": "import", "2": "export"}[flow],
                     "origin": NAMES.get(p, label[p].split(" (incl")[0]), "value_eur": round(eur), "value_usd": "",
                     "weight_t": round(kg100 / 10, 3), "unit_value": round(eur / (kg100 / 10), 2) if kg100 else "",
                     "source_url": url, "accessed": today, "_p": p})
    for y in YEARS:
        for fl in ("import", "export"):
            sub = [r for r in rows if r["year"] == y and r["flow"] == fl]
            for col in ("value_eur", "weight_t"):
                tot = sum(r[col] for r in sub if r["_p"] == WORLD)
                parts = sum(r[col] for r in sub if len(r["_p"]) == 2)
                if abs(tot - parts) > max(2, 0.001 * tot):
                    print(f"CHECK {hs} {y} {fl} {col}: world {tot:,.0f} vs partners {parts:,.0f}")
    return rows


def comtrade(cache, today):
    areas = {int(a["id"]): a["text"] for a in get(COMTRADE_AREAS, cache)["results"] if str(a["id"]).isdigit()}
    rows = []
    for hs in COMTRADE_CODES:
        for y in YEARS:
            url = COMTRADE.format(hs=hs, year=y)
            for r in get(url, cache)["data"]:
                if r["partner2Code"] or r["motCode"] or r["customsCode"] != "C00" or r["mosCode"] != "0":
                    continue
                t = (r["netWgt"] or 0) / 1000
                usd = r["primaryValue"]
                # The API returns netWgt 0 where the weight is missing: leave weight and unit value blank then.
                rows.append({"hs": hs, "description": "[Comtrade, by country of origin] HS " + hs, "year": y, "flow": "import",
                             "origin": areas.get(r["partnerCode"], str(r["partnerCode"])), "value_eur": "",
                             "value_usd": round(usd), "weight_t": round(t, 3) if t else "",
                             "unit_value": round(usd / t, 2) if t else "", "source_url": url, "accessed": today})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=pathlib.Path)
    a = ap.parse_args()
    if a.cache:
        a.cache.mkdir(parents=True, exist_ok=True)
    today, rows = datetime.date.today().isoformat(), []
    for hs in CODES:
        rows += comext(hs, a.cache, today)
    rows += comtrade(a.cache, today)
    out = pathlib.Path(__file__).resolve().parents[1] / "trade_data_poland.csv"
    cols = "hs description year flow origin value_eur value_usd weight_t unit_value source_url accessed".split()
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    print(len(rows), "rows ->", out)


if __name__ == "__main__":
    main()
