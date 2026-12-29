"""trade, netback, estimates: market tables on the command line."""
from __future__ import annotations


def register(subparsers):
    p = subparsers.add_parser("trade", help="imports of one customs code, by origin and by dispatch")
    p.add_argument("hs_code", nargs="?", default="2610", help="customs code, for example 2610 (chrome ore)")
    p.add_argument("--reporter", default="PL", help="importing country, two letters")
    p.add_argument("--years", type=int, default=5)
    p.add_argument("--top", type=int, default=8, help="partners shown for the newest year")
    p.set_defaults(func=run_trade)

    p = subparsers.add_parser("netback", help="South African chrome delivered to Silesia, against rivals")
    p.add_argument("--product", default="chrome ore", choices=["chrome ore", "foundry chromite sand"])
    p.add_argument("--port", default="Gdańsk", type=_port, metavar="{Gdańsk,Gdynia,Świnoujście}")
    p.add_argument("--set", action="append", default=[], metavar="NAME=NUMBER",
                   help="change an input, for example --set fob_usd_t=320 (repeat for more)")
    p.set_defaults(func=run_netback)

    p = subparsers.add_parser("estimates", help="what a named buyer could use, where sources allow")
    p.add_argument("hs_code", nargs="?", default=None, help="customs code; leave out for all of them")
    p.set_defaults(func=run_estimates)


def _port(text: str) -> str:
    """Accept the port without Polish letters: some consoles cannot type them."""
    import argparse

    from ..market.netback import PORTS

    plain = {"gdansk": PORTS[0], "gdynia": PORTS[1], "swinoujscie": PORTS[2]}
    key = text.strip().lower().replace("ń", "n").replace("ś", "s")
    if key not in plain:
        raise argparse.ArgumentTypeError(f"port must be one of: {', '.join(PORTS)}")
    return plain[key]


def _n(value, digits=0, blank="not given") -> str:
    return blank if value is None else f"{value:,.{digits}f}"


def _table(headers: list[str], rows: list[list[str]]) -> None:
    widths = [max(len(str(r[i])) for r in [headers, *rows]) for i in range(len(headers))]
    for r in [headers, ["-" * w for w in widths], *rows]:
        print("  " + "  ".join(str(c).ljust(w) if i == 0 else str(c).rjust(w) for i, (c, w) in enumerate(zip(r, widths))).rstrip())


def _list(title: str, items: list[str]) -> None:
    if items:
        print(f"\n{title}")
        for t in items:
            print(f"  - {t}")


def run_trade(args):
    from .. import db
    from ..config import load_config
    from ..market import trade_view

    if args.years < 1:
        print("--years must be 1 or more")
        return 1
    v = trade_view(db.connect(), args.hs_code, reporter=args.reporter, years=args.years, cfg=load_config())
    print(f"HS {v['hs_code']} {v['description']}, imports into {v['reporter']}")
    if not v["years"]:
        _list("Gaps", v["gaps"])
        return 1
    print(v["never_add"])
    print("\nSouth Africa's share, on both bases")
    rows = []
    for s in v["south_africa"]:
        row = [s["period"]]
        for side in ("origin", "dispatch"):
            c = s[side]
            share = "not usable" if c["note"].startswith("not usable") else _n(c["share_pct"], 1, "unknown") + ("%" if c["share_pct"] is not None else "")
            row += [_n(c["quantity_t"]), _n(c["world_t"]), share]
        rows.append(row)
    _table(["Year", "SA origin t", "World t", "Share", "SA dispatch t", "World t", "Share"], rows)
    year = v["years"][-1]
    for basis, key in (("origin", "by_origin"), ("dispatch", "by_dispatch")):
        part = [r for r in v[key] if r["period"] == year]
        print(f"\n{year}, by {basis}. {v['basis_notes'][basis]}")
        if part:
            _table(["Partner", "Tonnes", "Share", "Value", "Per tonne"],
                   [[r["partner"], _n(r["quantity_t"]), _n(r["share_pct"], 1, "unknown") + ("%" if r["share_pct"] is not None else ""),
                     f"{r['currency']} {_n(r['value'])}", f"{r['currency']} {_n(r['unit_value'])}"] for r in part[:args.top]])
            if len(part) > args.top:
                print(f"  and {len(part) - args.top} more")
        else:
            print("  no figures")
    _list("Gaps", v["gaps"])
    _list("Warnings", v["warnings"])
    _list("Sources", [f"{s['source']}, read {s['accessed_date']}: {s['url']}" for s in v["sources"]])


def run_netback(args):
    from ..config import load_config
    from ..market import netback, netback_inputs

    try:
        changes = {}
        for item in args.set:
            name, sep, value = item.partition("=")
            if not sep:
                raise ValueError(f"write --set NAME=NUMBER, not {item!r}")
            if name.strip() == "other_origins":
                raise ValueError("change other origins in config/market.yaml")
            try:
                changes[name.strip()] = float(value)
            except ValueError:
                raise ValueError(f"{name.strip()} needs a number, not {value!r}") from None
        r = netback(netback_inputs(load_config(), product=args.product, port=args.port, **changes))
    except ValueError as e:
        print(e)
        return 1
    print(f"South African {r.product}, by way of {r.port}, delivered to Silesia. Per tonne, without VAT.\n")
    _table(["Input", "Value", "Unit", "Label"], [[i["name"], f"{i['value']:g}", i["unit"], i["label"]] for i in r.inputs])
    print("\nBuild-up")
    _table(["Step", "EUR/t", "USD/t"], [[x["label"], _n(x["eur_t"], 2), _n(x["usd_t"], 2)] for x in r.lines]
           + [["Delivered price", _n(r.delivered_eur_t, 2), _n(r.delivered_usd_t, 2)]])
    print("\nAgainst rivals (margin = rival's delivered price less ours)")
    _table(["Rival", "Rival EUR/t", "Ours EUR/t", "Margin EUR/t", "Break-even FOB USD/t"],
           [[c["against"], _n(c["rival_delivered_eur_t"], 2), _n(c["our_delivered_eur_t"], 2), _n(c["margin_eur_t"], 2),
             _n(c["break_even_fob_usd_t"], 2) if c["break_even_possible"] else "none above zero"] for c in r.comparisons])
    print("\nOne change at a time: margin against the hubs, EUR/t")
    _table(["Input", "Low", "High", "Margin at low", "Margin at high"],
           [[s["label"], f"{s['low_value']:.4g}", f"{s['high_value']:.4g}", _n(s["margin_at_low_eur_t"], 2, "n/a"),
             _n(s["margin_at_high_eur_t"], 2, "n/a")] for s in r.sensitivity])
    _list("Notes on inputs", [f"{i['name']}: {i['note']}" for i in r.inputs if i["note"]])
    _list("Warnings", r.warnings)
    _list("Sources", [f"{i['name']} ({i['as_of']}): {i['source_name']}. {i['source_url']}" for i in r.inputs if i["source_url"]])


def run_estimates(args):
    from ..config import load_config
    from ..market import buyer_estimates

    cfg = load_config()
    codes = [args.hs_code] if args.hs_code else [str(e["hs_codes"][0]) for e in cfg["market"]["estimates"]]
    seen = set()
    for code in codes:
        for e in buyer_estimates(None, code, cfg):
            if (e["buyer"], e["commodity"]) in seen:
                continue
            seen.add((e["buyer"], e["commodity"]))
            print(f"\n{e['buyer'] or 'No buyer listed'}: {e['commodity'] or 'HS ' + code} [{e['label']}]")
            if e["status"] != "estimate":
                print(f"  Why: {e['why']}")
                if e["would_change_it"]:
                    print(f"  Next step: {e['would_change_it']}")
                continue
            print(f"  {_n(e['low'])} to {_n(e['high'])} {e['unit']}, base {_n(e['base'])}")
            print(f"  Formula: {e['formula']}")
            for i in e["inputs"]:
                print(f"  {i['name']}: {i['low']:,.10g} to {i['high']:,.10g} {i['unit']}. {i['source_name']}, read {i['accessed_date']}: {i['source_url']}")
                if i["note"]:
                    print(f"    {i['note']}")
            print(f"  What would change it: {e['would_change_it']}")
            print(f"  Caution: {e['caution']}")
