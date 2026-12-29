"""Trade data by origin and by dispatch, the chrome netback, the prepayment calculator and buyer estimates."""
from __future__ import annotations

from dataclasses import replace

import altair as alt
import pandas as pd
import streamlit as st

from .. import store
from ..calculator import DealInputs, breakeven_shortfall, deal_presets, run_deal, sensitivity
from ..market import buyer_estimates, ensure_trade_data, netback, netback_inputs, trade_view
from ..market.netback import INPUTS, PORTS, PRODUCTS
from ..safe import esc, link, safe_url
from .common import BLUE, GREY, INK, ORANGE, SOFT, bullets

SIDES = (("origin", "By origin: where it was made or mined", "by_origin"), ("dispatch", "By dispatch: where it was sent from", "by_dispatch"))


def render(con, cfg):
    st.title("Trade data")
    imports, net, prepay, buyers = st.tabs(["Imports", "Chrome netback", "Prepayment calculator", "Buyer estimates"])
    with imports:
        render_imports(con, cfg)
    with net:
        render_netback(cfg)
    with prepay:
        render_prepayment(cfg)
    with buyers:
        render_estimates(con, cfg)


def num(v, digits=0) -> str:
    return "not given" if v is None else f"{v:,.{digits}f}"


# ---------------------------------------------------------------- imports
def codes(con, reporter: str) -> dict[str, str]:
    """{code: description} of everything held, chrome ore first."""
    out = {}
    for r in store.list_trade_flows(con, reporter=reporter, flow="import"):
        out[r["hs_code"]] = out.get(r["hs_code"]) or r["description"]
    return dict(sorted(out.items(), key=lambda x: (x[0] != "2610", x[0])))


def render_imports(con, cfg):
    reporter = cfg["ui"]["country"]
    ensure_trade_data(con, reporter=reporter, path=cfg["market"]["trade"].get("research_file"))
    held = codes(con, reporter)
    if not held:
        st.info("No trade figures are stored yet. Go to the Run page and press 'Collect new documents'.")
        return
    a, b = st.columns([3, 1])
    hs = a.selectbox("Product (customs code)", list(held), format_func=lambda c: f"{c}: {held[c]}"[:110], key="keep_hs")
    v = trade_view(con, hs, reporter=reporter, cfg=cfg)
    year = b.selectbox("Year", v["years"][::-1], key="trade_year")
    st.info(f"{esc(v['never_add'])} A German or Dutch hub can send South African ore, so the two answers can both be right.")

    st.subheader("South Africa's share of Polish imports, by weight")
    share_chart(v)
    st.subheader(f"Who supplied it in {year}")
    for col, (basis, title, key) in zip(st.columns(2, gap="large"), SIDES):
        with col:
            st.markdown(f"**{title}**")
            st.caption(esc(v["basis_notes"][basis]))
            partner_chart([p for p in v[key] if p["period"] == year], v["totals"][basis].get(year, {}).get("WORLD"))
    with st.expander("Show the figures as a table"):
        st.dataframe(pd.DataFrame([{"Counted by": basis, "Year": p["period"], "Partner": p["partner"], "Tonnes": p["quantity_t"], "Share %": p["share_pct"],
                                    "Value": p["value"], "Currency": p["currency"], "Value per tonne": p["unit_value"],
                                    "Note": p["note"] or ("provisional" if p["provisional"] else "")} for basis, _, key in SIDES for p in v[key]]),
                     hide_index=True, width="stretch", column_config={k: st.column_config.NumberColumn(format=f) for k, f in (
                         ("Tonnes", "%,.0f"), ("Share %", "%.1f"), ("Value", "%,.0f"), ("Value per tonne", "%,.0f"))})
    if v["gaps"]:
        with st.expander(f"Gaps in the figures ({len(v['gaps'])})"):
            bullets(v["gaps"])
    if v["warnings"]:
        with st.expander(f"Read this before you use the figures ({len(v['warnings'])})", expanded=True):
            bullets(v["warnings"])
    if v["sources"]:
        with st.expander(f"Sources ({len(v['sources'])})"):
            for s in v["sources"]:
                st.markdown(f"- {link(s['source'].capitalize() + ', by ' + s['partner_basis'], s['url'])}, read {esc(s['accessed_date'])}")


def share_chart(v):
    data = [{"Year": s["period"], "Counted": f"By {basis}", "Share": s[basis]["share_pct"], "Tonnes": s[basis]["quantity_t"],
             "Label": f"{s[basis]['share_pct']:.0f}%"} for s in v["south_africa"] for basis in ("origin", "dispatch") if s[basis]["share_pct"] is not None]
    if not data:
        st.caption("No share can be worked out for this code. The gaps below say why.")
        return
    base = alt.Chart(pd.DataFrame(data)).encode(
        x=alt.X("Year:N", title=None, axis=alt.Axis(labelAngle=0)), xOffset=alt.XOffset("Counted:N", sort=["By origin", "By dispatch"]),
        y=alt.Y("Share:Q", title="Share, %", scale=alt.Scale(domain=[0, 100]), axis=alt.Axis(tickCount=5)),
        tooltip=["Year:N", "Counted:N", alt.Tooltip("Share:Q", format=".1f", title="Share, %"), alt.Tooltip("Tonnes:Q", format=",.0f")])
    bars = base.mark_bar(size=22, cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        color=alt.Color("Counted:N", sort=["By origin", "By dispatch"], scale=alt.Scale(domain=["By origin", "By dispatch"], range=[BLUE, ORANGE]),
                        legend=alt.Legend(title=None, orient="top")))
    st.altair_chart((bars + base.mark_text(dy=-8, color=INK).encode(text="Label:N")).properties(height=260), width="stretch",
                    alt="South Africa's share of Polish imports by year, by origin and by dispatch. The same figures are in the table below.")


def partner_chart(rows, world, top=8):
    if world and not world["usable"]:
        st.warning(f"Do not use this year: {esc(world['note'])}")
    known = [r for r in rows if r["quantity_t"]]
    if not known:
        st.caption("No tonnages for this year.")
        return
    shown = known[:top]
    if not any(r["partner_code"] == "ZA" for r in shown):
        shown = known[:top - 1] + [next((r for r in known if r["partner_code"] == "ZA"), {"partner": "South Africa", "partner_code": "ZA", "quantity_t": 0.0,
                                                                                           "share_pct": 0.0 if world and world["usable"] else None})]
    df = pd.DataFrame([{"Partner": ("★ " if r["partner_code"] == "ZA" else "") + r["partner"], "Tonnes": r["quantity_t"], "Share": r["share_pct"],
                        "Colour": BLUE if r["partner_code"] == "ZA" else GREY, "Label": num(r["quantity_t"], 0 if r["quantity_t"] >= 1 or not r["quantity_t"] else 2)}
                       for r in shown])
    bar_chart(df, "Partner", "Tonnes", tooltip=["Partner:N", alt.Tooltip("Tonnes:Q", format=",.1f"), alt.Tooltip("Share:Q", format=".1f", title="Share, %")],
              alt_text=f"Tonnes by partner. {'; '.join(f'{a} {b}' for a, b in zip(df['Partner'], df['Label']))}")
    rest = len(known) - len([r for r in shown if r["quantity_t"]])
    st.caption("★ South Africa, in blue. Tonnes at the end of each bar." + (f" Smaller partners that are only in the table: {rest}." if rest else ""))


def bar_chart(df, name, value, *, tooltip, alt_text, title=None):
    """Horizontal bars with one number at the end of each. Needs columns Colour and Label."""
    low, high = min(0.0, float(df[value].min())), max(0.0, float(df[value].max()))
    room = (high - low or 1) * 0.24
    base = alt.Chart(df).encode(
        y=alt.Y(f"{name}:N", sort=None, title=None, axis=alt.Axis(labelLimit=170, labelColor=INK, ticks=False, domain=False)),
        x=alt.X(f"{value}:Q", title=title, axis=alt.Axis(labels=False, ticks=False, grid=False, domain=False),
                scale=alt.Scale(domain=[low - (room if low < 0 else 0), high + room], nice=False)), tooltip=tooltip)
    bars = base.mark_bar(size=18, cornerRadiusEnd=4).encode(color=alt.Color("Colour:N", scale=None, legend=None))
    text = base.mark_text(align="left", dx=5, color=INK).encode(text="Label:N", x=alt.X(f"{value}:Q")) if low >= 0 else \
        base.mark_text(align=alt.expr(f"datum['{value}'] < 0 ? 'right' : 'left'"), dx=alt.expr(f"datum['{value}'] < 0 ? -5 : 5"), color=INK).encode(text="Label:N")
    st.altair_chart((bars + text).properties(height=30 * len(df) + 20), width="stretch", alt=alt_text)


# ---------------------------------------------------------------- netback
def _number(where, label, default, key, *, percent=False, unit="", given=None, **options):
    """A number box with its label (where the default comes from) under it. Percentages are typed as percentages."""
    given = given or {}
    start = round(default * 100, 6) if percent else float(default)
    v = where.number_input(f"{label} ({'%' if percent else unit})" if percent or unit else label, value=start, key=key, **options)
    changed = v != start
    note = f"**{'your input' if changed else esc(given.get('label') or 'illustrative')}**"
    if not changed and safe_url(given.get("source_url")):
        note += f" · {link(given.get('source_name') or 'source', given['source_url'])}" + (f", {esc(given['as_of'])}" if given.get("as_of") else "")
    where.caption(note, help=esc(given["note"]) if given.get("note") else None)
    return default if not changed else v / 100 if percent else v


def render_netback(cfg):
    st.markdown("What South African chrome would cost delivered to Silesia, against the price from the German and Dutch hubs. Per tonne, without VAT. "
                "Change any number: its label then says 'your input'.")
    a, b = st.columns(2)
    product, port = a.selectbox("Product", PRODUCTS, key="keep_nb_product"), b.selectbox("Polish port", PORTS, key="keep_nb_port")
    base = netback_inputs(cfg, product=product, port=port)
    changes = {}
    with st.container(border=True):
        cols = st.columns(3)
        for i, (name, (label, unit)) in enumerate(INPUTS.items()):
            pct = unit.startswith("fraction")
            step = {"fx_usd_per_eur": 0.01, "finance_days": 5.0}.get(name, 0.1 if pct else 1.0)
            changes[name] = _number(cols[i % 3], label, getattr(base, name), f"nb_{product}_{port}_{name}", percent=pct,
                                    unit=unit, given=base.provenance.get(name), min_value=0.0, step=step, format="%.2f")
        others = []
        for i, (origin, price) in enumerate(base.other_origins, len(INPUTS)):
            others.append((origin, _number(cols[i % 3], f"Rival price, {origin}", price, f"nb_{product}_{port}_o_{origin}", unit="EUR/t",
                                           given=base.provenance.get(f"other_origins.{origin}"), min_value=0.0, step=1.0, format="%.2f")))
    try:
        r = netback(replace(base, **changes, other_origins=tuple(others)))
    except ValueError as e:
        st.error(esc(e))
        return
    hub = r.comparisons[0]
    a, b, c = st.columns(3)
    a.metric("Our price, delivered", f"EUR {r.delivered_eur_t:,.0f} / t")
    b.metric("Margin against the hubs", f"EUR {hub['margin_eur_t']:,.0f} / t")
    c.metric("Highest FOB that still matches the hubs", f"USD {hub['break_even_fob_usd_t']:,.0f} / t" if hub["break_even_possible"] else "none above zero")
    for w in r.warnings:
        st.warning(esc(w))
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("**What the delivered price is made of, EUR per tonne**")
        df = pd.DataFrame([{"Step": x["label"], "EUR": x["eur_t"], "USD": x["usd_t"], "Label": f"{x['eur_t']:,.1f}", "Colour": GREY} for x in r.lines]
                          + [{"Step": "Delivered price", "EUR": r.delivered_eur_t, "USD": r.delivered_usd_t, "Label": f"{r.delivered_eur_t:,.1f}", "Colour": BLUE}])
        bar_chart(df, "Step", "EUR", tooltip=["Step:N", alt.Tooltip("EUR:Q", format=",.2f"), alt.Tooltip("USD:Q", format=",.2f")],
                  alt_text="Cost steps that add up to the delivered price")
    with right:
        st.markdown("**Delivered to Silesia, against rivals, EUR per tonne**")
        df = pd.DataFrame([{"Who": "South African, by us", "EUR": r.delivered_eur_t, "Margin": 0.0, "Colour": BLUE}]
                          + [{"Who": c["against"], "EUR": c["rival_delivered_eur_t"], "Margin": c["margin_eur_t"], "Colour": GREY} for c in r.comparisons])
        bar_chart(df.assign(Label=[f"{v:,.0f}" for v in df["EUR"]]), "Who", "EUR", alt_text="Our delivered price against rivals",
                  tooltip=["Who:N", alt.Tooltip("EUR:Q", format=",.2f"), alt.Tooltip("Margin:Q", format=",.2f", title="Our margin, EUR/t")])
        st.caption("A longer rival bar means that we could undercut that rival.")
    st.markdown("**What moves the margin most.** One input changes at a time. EUR per tonne, against the hubs.")
    swing_chart(r.sensitivity)
    with st.expander("Show the netback as tables"):
        st.dataframe(pd.DataFrame([{"Input": i["name"], "Value": i["value"], "Unit": i["unit"], "Label": i["label"], "Source": safe_url(i["source_url"]) or None,
                                    "Date": i["as_of"], "Note": i["note"]} for i in r.inputs]), hide_index=True, width="stretch",
                     column_config={"Source": st.column_config.LinkColumn()})
        st.dataframe(pd.DataFrame([{"Rival": c["against"], "Rival EUR/t": c["rival_delivered_eur_t"], "Ours EUR/t": c["our_delivered_eur_t"],
                                    "Margin EUR/t": c["margin_eur_t"], "Break-even FOB USD/t": c["break_even_fob_usd_t"] if c["break_even_possible"] else None}
                                   for c in r.comparisons]).round(2), hide_index=True, width="stretch")
        st.dataframe(pd.DataFrame([{"Input": s["label"], "Low": s["low_value"], "High": s["high_value"], "Margin at low": s["margin_at_low_eur_t"],
                                    "Margin at high": s["margin_at_high_eur_t"]} for s in r.sensitivity]).round(4), hide_index=True, width="stretch")


def swing_chart(rows, top=8):
    rows = [s for s in rows if s["margin_at_low_eur_t"] is not None and s["margin_at_high_eur_t"] is not None][:top]
    if not rows:
        return
    df = pd.DataFrame([{"Input": s["label"], "From": min(s["margin_at_low_eur_t"], s["margin_at_high_eur_t"]), "To": max(s["margin_at_low_eur_t"], s["margin_at_high_eur_t"]),
                        "Low": f"{s['low_value']:.4g} gives {s['margin_at_low_eur_t']:.1f}", "High": f"{s['high_value']:.4g} gives {s['margin_at_high_eur_t']:.1f}"} for s in rows])
    now = rows[0]["margin_now_eur_t"]
    bars = alt.Chart(df).mark_bar(size=16, cornerRadius=4, color=BLUE).encode(
        y=alt.Y("Input:N", sort=None, title=None, axis=alt.Axis(labelLimit=190, labelColor=INK, ticks=False, domain=False)),
        x=alt.X("From:Q", title="Margin, EUR per tonne", scale=alt.Scale(zero=False)), x2="To:Q",
        tooltip=["Input:N", alt.Tooltip("Low:N", title="Lower value"), alt.Tooltip("High:N", title="Higher value")])
    line = alt.Chart(pd.DataFrame([{"x": now}])).mark_rule(color=SOFT, strokeDash=[6, 4], strokeWidth=1.5).encode(x="x:Q")
    st.altair_chart((bars + line).properties(height=30 * len(df) + 40), width="stretch", alt="Range of the margin when one input moves. The table below has the figures.")
    st.caption(f"The dashed line is the margin now: EUR {now:,.0f} per tonne.")


# ---------------------------------------------------------------- prepayment
def render_prepayment(cfg):
    st.markdown("Money paid in advance and repaid from later deliveries. This is arithmetic, not a forecast and not an offer.")
    illustrative = cfg["briefing"]["illustrative_deal"]
    plain = DealInputs(advance=illustrative["advance_usd"], interest_rate=illustrative["interest_rate"], arrangement_fee=illustrative["arrangement_fee"],
                       production_tpy=(illustrative["production_tpy"],), offtake_share=illustrative["offtake_share"], base_price_usd_t=illustrative["base_price_usd_t"],
                       trading_margin_usd_t=illustrative["trading_margin_usd_t"], offtake_years=illustrative["offtake_years"], repayment_years=illustrative["repayment_years"])
    presets = deal_presets(cfg)
    key = st.selectbox("Start from", ["plain", *presets], format_func=lambda k: "Made-up example" if k == "plain" else presets[k].title, key="keep_pp_preset")
    d, given = (plain, {}) if key == "plain" else (presets[key].inputs, presets[key].sources)
    st.caption("All numbers are illustrative. They describe no company." if key == "plain" else esc(presets[key].note))

    def n(where, label, name, **o):
        return _number(where, label, getattr(d, name), f"pp_{key}_{name}", given=given.get(name), **o)

    with st.container(border=True):
        a, b, c = st.columns(3)
        currency = a.selectbox("Currency of the advance", ["USD", "PLN"], index=["USD", "PLN"].index(d.currency), key=f"pp_{key}_currency")
        fx = n(a, "Exchange rate, PLN for one USD", "fx_pln_per_usd", min_value=0.01, step=0.05) if currency == "PLN" else d.fx_pln_per_usd
        advance = n(a, "Advance", "advance", unit=currency, min_value=1.0, step=500_000.0, format="%.0f")
        rate = n(a, "Interest a year", "interest_rate", percent=True, min_value=0.0, max_value=100.0, step=0.5)
        fee = n(a, "Arrangement fee", "arrangement_fee", percent=True, min_value=0.0, max_value=50.0, step=0.25)
        mode = b.radio("Repaid in", ["tonnes", "cash"], index=["tonnes", "cash"].index(d.repayment_mode), horizontal=True, key=f"pp_{key}_mode",
                       format_func=lambda m: "Delivered tonnes at market price" if m == "tonnes" else "Cash")
        cash = n(b, "Share of sales that can go to repayment", "cash_debt_service_share", percent=True, min_value=0.0, max_value=100.0, step=5.0) if mode == "cash" else d.cash_debt_service_share
        tonnes = _number(b, "Output, each year", d.production_tpy[0], f"pp_{key}_tonnes", unit="t", given=given.get("production_tpy"), min_value=0.0, step=1000.0, format="%.0f")
        short = b.slider("Output falls short by, %", 0, 60, 0, 5, key=f"pp_{key}_short") / 100
        share = n(b, "Share of output we buy", "offtake_share", percent=True, min_value=0.0, max_value=100.0, step=5.0)
        years = int(_number(c, "Years of sales rights", d.offtake_years, f"pp_{key}_years", given=given.get("offtake_years"), min_value=1.0, max_value=15.0, step=1.0, format="%.0f"))
        repay = int(_number(c, "Years to repay", d.repayment_years, f"pp_{key}_repay", given=given.get("repayment_years"), min_value=1.0, max_value=15.0, step=1.0, format="%.0f"))
        price = n(c, "Price", "base_price_usd_t", unit="USD/t", min_value=0.0, step=10.0)
        scenario = c.selectbox("The price", ["flat", "up", "down"], format_func={"flat": "stays flat", "up": "rises each year", "down": "falls each year"}.get, key=f"pp_{key}_scen")
        change = n(c, "Price change a year", "price_change_pa", percent=True, min_value=0.0, max_value=99.0, step=1.0) if scenario != "flat" else d.price_change_pa
        margin = n(c, "Our trading margin", "trading_margin_usd_t", unit="USD/t", step=1.0)
        discount = n(c, "Discount rate", "discount_rate", percent=True, min_value=0.0, max_value=100.0, step=0.5)
    if repay > years:
        st.caption("Repayment cannot be longer than the sales rights, so the shorter period is used.")
    inp = DealInputs(advance=advance, currency=currency, fx_pln_per_usd=fx, interest_rate=rate, arrangement_fee=fee, repayment_mode=mode,
                     cash_debt_service_share=cash, production_tpy=(tonnes,), shortfall=short, offtake_share=share, offtake_years=years, repayment_years=repay,
                     base_price_usd_t=price, price_scenario=scenario, price_change_pa=change, trading_margin_usd_t=margin, discount_rate=discount)
    r, even = run_deal(inp), breakeven_shortfall(inp)
    m = st.columns(3)
    m[0].metric("Return a year (IRR)", "none" if r.irr is None else f"{r.irr:.1%}")
    m[1].metric("Money back per USD paid out", f"{r.moic:.2f}")
    m[2].metric("Paid back after", "not reached" if r.payback_years is None else f"{r.payback_years:.1f} years")
    m = st.columns(3)
    m[0].metric("Most money at risk", f"USD {r.peak_capital_at_risk / 1e6:,.2f}m")
    m[1].metric(f"Value today at {discount:.1%}", f"USD {r.npv / 1e6:,.2f}m")
    m[2].metric("We lose money if output falls short by", "never" if even is None else f"{even:.0%} or more")
    if r.written_off > 0:
        st.error(f"USD {r.written_off / 1e6:,.2f}m is still unpaid at the end and is lost.")
    st.markdown("**Year by year, USD**")
    st.dataframe(pd.DataFrame([{"Year": x.year, "Price, USD/t": x.price, "Output, t": x.production_t, "We buy, t": x.offtake_t, "Interest due": x.interest_due,
                                "From the loan": x.financing_cf, "From trading": x.trading_cf, "Total": x.total_cf, "Still owed": x.balance_end} for x in r.rows]),
                 hide_index=True, width="stretch", column_config={k: st.column_config.NumberColumn(format="%,.0f") for k in (
                     "Price, USD/t", "Output, t", "We buy, t", "Interest due", "From the loan", "From trading", "Total", "Still owed")})
    st.markdown("**Return a year, if output falls short (down) and the trading margin changes (across, USD per tonne)**")
    sens = sensitivity(inp)
    st.table(pd.DataFrame([["none" if v is None else f"{v:.1%}" for v in row] for row in sens["irr"]], index=[f"{s:.0%} short" for s in sens["shortfalls"]],
                          columns=[f"{i + 1}) {m:.1f}" if len(set(sens["margins"])) < len(sens["margins"]) else f"{m:.1f}" for i, m in enumerate(sens["margins"])]))
    with st.expander("How it is worked out"):
        st.markdown("""
- **Start.** We pay the advance and keep the fee.
- **Interest** runs on what is still owed. The loan is repaid in equal yearly parts. What cannot be paid moves to the next year.
- **What the producer can pay** is limited each year. In tonnes: the market value of the tonnes we receive. In cash: a share of all its sales.
- **Trading income** is our margin on every tonne we buy, also on tonnes delivered as repayment.
- **Anything still owed when the sales rights end is lost.**
- **IRR** is the yearly return that the cash flows amount to.""")


# ---------------------------------------------------------------- buyer estimates
def render_estimates(con, cfg):
    st.markdown("What a named buyer could use in a year: its capacity times a published use per tonne. An estimate is made only if both numbers have a "
                "source that was opened. Otherwise it says 'not estimated', and why.")
    seen = set()
    for entry in cfg["market"].get("estimates") or []:
        for e in buyer_estimates(con, str(entry["hs_codes"][0]), cfg):
            if (e["buyer"], e["commodity"]) in seen:
                continue
            seen.add((e["buyer"], e["commodity"]))
            with st.container(border=True):
                st.markdown(f"**{esc(e['buyer'] or 'No buyer listed')}**: {esc(e['commodity'])}")
                if e["status"] != "estimate":
                    st.markdown(f":material/help: **Not estimated.** {esc(e['why'])}")
                    if e["would_change_it"]:
                        st.markdown(f"Next step: {esc(e['would_change_it'])}")
                    continue
                st.markdown(f":material/calculate: **{num(e['low'])} to {num(e['high'])} {esc(e['unit'])}** (middle {num(e['base'])}). **Our inference**, not a stated fact.")
                st.caption(f"Formula: {esc(e['formula'])}")
                for i in e["inputs"]:
                    st.markdown(f"- {esc(i['name'])}: {round(i['low'], 3):,.10g} to {round(i['high'], 3):,.10g} {esc(i['unit'])}. {link(i['source_name'], i['source_url'])}, read {esc(i['accessed_date'])}"
                                + (f". “{esc(i['quote'])}”" if i["quote"] else "") + (f" {esc(i['note'])}" if i["note"] else ""))
                if e["would_change_it"]:
                    st.markdown(f"**What would change it:** {esc(e['would_change_it'])}")
                if e["caution"]:
                    st.markdown(f"**Careful:** {esc(e['caution'])}")
