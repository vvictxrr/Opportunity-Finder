"""Poland Opportunity Finder dashboard.  Run:  streamlit run app.py"""
from __future__ import annotations

from dataclasses import replace

import pandas as pd
import pydeck as pdk
import streamlit as st

from cmm import db
from cmm.calculator import DealInputs, breakeven_shortfall, run_deal, sensitivity
from cmm.config import api_key, load_config
from cmm.extract_schema import OPPORTUNITY_LABELS, SIGNALS
from cmm.leads import build_leads, load_policy

st.set_page_config(page_title="Poland Opportunity Finder", layout="wide")
cfg = load_config()
ACCENT = cfg["briefing"]["accent_colour"]
TYPE_COLOURS = {"financing": [31, 78, 121], "offtake": [46, 134, 193], "supply": [214, 137, 16],
                "feedstock": [39, 174, 96], "peer": [140, 140, 140]}
PART_LABEL = cfg["scoring"]["group_parts"]


@st.cache_data(ttl=60)
def get_leads():
    return build_leads(db.connect(), cfg)


leads = get_leads()
st.title("Poland Opportunity Finder")
st.caption("Critical minerals and metals opportunities in Poland. Every signal links to its source. "
           + ("AI extraction enabled." if api_key() else "No API key: rule-based extraction only."))

tabs = st.tabs(["Leads", "Lead page", "Map", "Policy and funding", "Deal calculator", "Briefing and runs"])

# ---------------------------------------------------------------- Leads
with tabs[0]:
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    types = c1.multiselect("Opportunity type", list(OPPORTUNITY_LABELS), format_func=OPPORTUNITY_LABELS.get)
    fit = c2.multiselect("Group fit", list(PART_LABEL), format_func=PART_LABEL.get)
    all_comm = sorted({c for l in leads for c in l.get("commodities", [])})
    comm = c3.multiselect("Commodity", all_comm)
    regions = sorted({l.get("voivodeship") or "unknown" for l in leads})
    region = c4.multiselect("Voivodeship", regions)
    stage = c5.multiselect("Stage", ["idea", "planned", "construction", "operating", "unknown"])
    min_score = c6.slider("Min overall score", -100, 150, 0)
    show_context = st.checkbox("Show context/peer entries", value=False)

    def keep(l):
        s = l["scores"]
        if not show_context and l.get("context_only"):
            return False
        if types and not set(types) & set(l.get("opportunity_types", [])):
            return False
        if fit and not any(s[p]["total"] >= 30 for p in fit):
            return False
        if comm and not set(comm) & set(l.get("commodities", [])):
            return False
        if region and (l.get("voivodeship") or "unknown") not in region:
            return False
        if stage and l.get("stage") not in stage:
            return False
        return s["overall"]["total"] >= min_score

    rows = []
    for l in filter(keep, leads):
        s = l["scores"]
        rows.append({"Lead": l["name"], "Overall": s["overall"]["total"], "Financing": s["financing"]["total"],
                     "Trading": s["trading"]["total"], "Processing": s["processing"]["total"],
                     "Types": ", ".join(l.get("opportunity_types", [])), "Stage": l.get("stage"),
                     "Voivodeship": l.get("voivodeship"), "Listing": l.get("listing"),
                     "Confidence": l.get("confidence"),
                     "Named partner": l.get("named_partner") or "", "Origin": l.get("origin")})
    df = pd.DataFrame(rows)
    st.dataframe(df, width="stretch", hide_index=True,
                 column_config={"Overall": st.column_config.ProgressColumn("Overall", min_value=0, max_value=150, format="%.1f")})
    st.caption("A 'Named partner' means the lead already has a trading/offtake partner: decide whether to drop it.")

# ---------------------------------------------------------------- Lead page
with tabs[1]:
    names = [l["name"] for l in leads]
    choice = st.selectbox("Lead", names)
    l = next(x for x in leads if x["name"] == choice)
    if l.get("named_partner"):
        st.warning(f"Named trading/offtake partner: {l['named_partner']}")
    if l.get("context_only"):
        st.info("Context/peer: shown for context, not ranked as a lead.")
    a, b = st.columns([3, 2])
    with a:
        st.subheader(l["name"])
        st.write(l.get("what_it_does", ""))
        if l.get("summary"):
            st.write(l["summary"])
        st.markdown(f"**Location:** {l.get('location', '')} ({l.get('voivodeship', '')})  \n"
                    f"**Listing:** {l.get('listing', '')}{'' if l.get('listing_confirmed') else ' (unconfirmed)'}"
                    f"{' — ' + l['listing_note'] if l.get('listing_note') else ''}  \n"
                    f"**Stage:** {l.get('stage', '')}  \n**Commodities:** {', '.join(l.get('commodities', []))}  \n"
                    f"**Feedstock:** {l.get('feedstock', '') or '—'}  \n**Capacity:** {l.get('capacity', '') or '—'}  \n"
                    f"**Confidence:** {l.get('confidence', '')}")
        if l.get("mineralogy_note"):
            st.markdown(f"**Mineralogy (to assess):** {l['mineralogy_note']}")
        st.markdown(f"**Suggested next step:** {l.get('next_step', '')}")
        st.markdown("#### Signals")
        for key, desc in SIGNALS.items():
            s = l["signals"].get(key, {})
            mark = "✅" if s.get("value") else "▫️"
            extra = f" — {s['amount']}" if s.get("amount") else ""
            extra += " *(inferred)*" if s.get("inferred") else ""
            st.markdown(f"{mark} **{key}**{extra}  \n<small>{desc}</small>", unsafe_allow_html=True)
            for ev in s.get("evidence", []):
                if ev.get("kind") == "document":
                    st.markdown(f"> {ev['quote_original']}  \n> *English:* {ev.get('quote_english') or '(no translation: rule-based)'}  \n"
                                f"> [{ev.get('source')}]({ev['url']})")
                else:
                    st.markdown(f"> {ev['claim']}  \n> [{ev.get('source')}]({ev['url']})"
                                f"{' — URL matched by researcher' if ev.get('url_uncertain') else ''} · {ev.get('basis')}")
        st.markdown("#### All evidence")
        for e in l.get("evidence", []):
            st.markdown(f"- {e['claim']} — [{e.get('source')}]({e['url']}) "
                        f"<small>({e.get('basis')}, {e.get('captured')}{', URL unpinned' if e.get('url_uncertain') else ''})</small>",
                        unsafe_allow_html=True)
        for d in l.get("documents", []):
            st.markdown(f"- Document ({d['method']}): [{d['title']}]({d['url']})")
        if l.get("risks"):
            st.markdown("#### Risks")
            for r in l["risks"]:
                st.markdown(f"- {r}")
    with b:
        st.markdown("#### Score breakdown")
        for part in ("financing", "trading", "processing", "overall"):
            sc = l["scores"][part]
            st.markdown(f"**{PART_LABEL.get(part, 'Overall')}: {sc['total']}**")
            st.table(pd.DataFrame([(r, f"{p:g}") for r, p in sc["breakdown"]], columns=["Rule", "Points"]))

# ---------------------------------------------------------------- Map
with tabs[2]:
    pts = []
    for l in leads:
        if l.get("lat") is None:
            continue
        t = (l.get("opportunity_types") or ["peer"])[0]
        pts.append({"name": l["name"], "lat": l["lat"], "lon": l["lon"], "type": OPPORTUNITY_LABELS.get(t, t),
                    "colour": TYPE_COLOURS.get(t, [100, 100, 100]),
                    "score": l["scores"]["overall"]["total"],
                    "radius": 6000 + max(0, l["scores"]["overall"]["total"]) * 120})
    mdf = pd.DataFrame(pts)
    st.pydeck_chart(pdk.Deck(
        map_style=None,
        initial_view_state=pdk.ViewState(latitude=51.9, longitude=19.1, zoom=5.4),
        layers=[pdk.Layer("ScatterplotLayer", data=mdf, get_position="[lon, lat]", get_fill_color="colour",
                          get_radius="radius", pickable=True, opacity=0.8, stroked=True, get_line_color=[255, 255, 255])],
        tooltip={"text": "{name}\n{type}\nScore {score}"}))
    st.markdown(" · ".join(f"<span style='color:rgb{tuple(c)}'>●</span> {OPPORTUNITY_LABELS[k]}"
                           for k, c in TYPE_COLOURS.items()), unsafe_allow_html=True)
    st.caption("Colour = primary opportunity type. Size = overall score. Some points are approximate (see lead page).")
    missing = [l["name"] for l in leads if l.get("lat") is None]
    if missing:
        st.caption("Not mapped (location unknown): " + ", ".join(missing))

# ---------------------------------------------------------------- Policy
with tabs[3]:
    policy = load_policy(cfg)
    for sec in policy["sections"]:
        st.subheader(sec["title"])
        for p in sec["points"]:
            st.markdown(f"- {p['text']} — [{p['source']}]({p['url']}) <small>({p['basis']}, {p['captured']}"
                        f"{', URL unpinned' if p.get('url_uncertain') else ''})</small>", unsafe_allow_html=True)

# ---------------------------------------------------------------- Calculator
with tabs[4]:
    st.subheader("Prepayment / offtake-linked financing calculator")
    st.caption("All defaults are illustrative. They are not based on any company's data.")
    d = cfg["briefing"]["illustrative_deal"]
    c1, c2, c3 = st.columns(3)
    currency = c1.radio("Advance currency", ["USD", "PLN"], horizontal=True)
    fx = c1.number_input("FX (PLN per USD) — illustrative", value=3.65, step=0.05)
    adv_default = float(d["advance_usd"]) * (fx if currency == "PLN" else 1)
    advance = c1.number_input(f"Advance ({currency}) — illustrative", value=adv_default, step=1_000_000.0)
    rate = c1.number_input("Interest rate (%) — illustrative", value=d["interest_rate"] * 100, step=0.5) / 100
    fee = c1.number_input("Arrangement fee (%) — illustrative", value=d["arrangement_fee"] * 100, step=0.25) / 100
    mode = c2.radio("Repayment", ["tonnes", "cash"], format_func=lambda m: "Delivered tonnes at market price" if m == "tonnes" else "Cash", horizontal=True)
    cash_share = c2.slider("Cash mode: share of revenue available for debt service — illustrative", 0.05, 0.6, 0.25) if mode == "cash" else 0.25
    prod_txt = c2.text_input("Production profile, t/year (one number, or comma-separated by year) — illustrative", str(d["production_tpy"]))
    shortfall = c2.slider("Production shortfall", 0.0, 0.6, 0.0, 0.05, format="%.2f")
    share = c2.slider("Share of output the financier buys — illustrative", 0.05, 1.0, float(d["offtake_share"]), 0.05)
    years = c3.number_input("Offtake term (years) — illustrative", 1, 15, int(d["offtake_years"]))
    rep_years = c3.number_input("Repayment period (years) — illustrative", 1, 15, int(d["repayment_years"]))
    price = c3.number_input("Base price (USD/t) — illustrative", value=float(d["base_price_usd_t"]), step=10.0)
    scen = c3.selectbox("Price scenario", ["flat", "up", "down"])
    chg = c3.number_input("Price change per year in up/down scenario (%)", value=5.0, step=1.0) / 100
    margin = c3.number_input("Trading margin (USD/t) — illustrative", value=float(d["trading_margin_usd_t"]), step=1.0)
    disc = c3.number_input("Discount rate (%) — illustrative", value=12.0, step=0.5) / 100
    try:
        prod = tuple(float(x) for x in prod_txt.split(",") if x.strip())
    except ValueError:
        st.error("Production profile must be numbers separated by commas.")
        prod = (float(d["production_tpy"]),)
    inp = DealInputs(advance=advance, currency=currency, fx_pln_per_usd=fx, interest_rate=rate, arrangement_fee=fee,
                     repayment_mode=mode, cash_debt_service_share=cash_share, production_tpy=prod, shortfall=shortfall,
                     offtake_share=share, offtake_years=int(years), repayment_years=int(rep_years),
                     base_price_usd_t=price, price_scenario=scen, price_change_pa=chg,
                     trading_margin_usd_t=margin, discount_rate=disc)
    r = run_deal(inp)
    be = breakeven_shortfall(inp)
    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("Combined IRR", "n/a" if r.irr is None else f"{r.irr:.1%}")
    m2.metric("MOIC", f"{r.moic:.2f}x")
    m3.metric("Payback", "not reached" if r.payback_years is None else f"{r.payback_years:.2f} yrs")
    m4.metric("Peak capital at risk", f"${r.peak_capital_at_risk / 1e6:.2f}m")
    m5.metric(f"NPV @ {disc:.0%}", f"${r.npv / 1e6:.2f}m")
    m6.metric("Loses money above shortfall of", "never" if be is None else f"{be:.1%}")
    tab = pd.DataFrame([{"Year": x.year, "Price USD/t": round(x.price, 2), "Production t": round(x.production_t),
                         "Financier tonnes": round(x.offtake_t), "Interest due": round(x.interest_due),
                         "Financing income (interest+principal+fee)": round(x.financing_cf),
                         "Trading income": round(x.trading_cf), "Total cash flow": round(x.total_cf),
                         "Balance outstanding": round(x.balance_end)} for x in r.rows])
    st.dataframe(tab, hide_index=True, width="stretch")
    if r.written_off > 0:
        st.error(f"Unpaid balance at end of term (lost): ${r.written_off / 1e6:.2f}m")
    st.markdown("**Sensitivity: IRR by production shortfall (rows) and trading margin USD/t (columns)**")
    sens = sensitivity(inp)
    sdf = pd.DataFrame([[("n/a" if v is None else f"{v:.1%}") for v in row] for row in sens["irr"]],
                       index=[f"{s:.0%}" for s in sens["shortfalls"]], columns=[f"{m:.1f}" for m in sens["margins"]])
    st.table(sdf)
    with st.expander("How this is calculated", expanded=False):
        st.markdown("""
- **Year 0.** The financier pays out the advance and keeps the arrangement fee, so the net cash out is advance × (1 − fee). A PLN advance is converted to USD at the FX rate you enter.
- **Interest** accrues each year on whatever is still owed. **Principal** is due in equal slices over the repayment period. If the producer can't pay in full, the unpaid part rolls forward (unpaid interest is added to the debt).
- **What the producer can pay** is capped each year. With *delivered tonnes*, it is the market value of the tonnes the financier receives: production × (1 − shortfall) × share × price. With *cash*, it is a share of the producer's whole revenue.
- **Trading income** is the trading margin (USD/t) on every tonne the financier buys during the offtake term, including tonnes delivered to repay the debt, which it then sells on.
- **Prices** stay flat, or rise or fall by the set percentage each year.
- **Anything still owed at the end of the offtake term is lost.**
- **IRR** is the discount rate that makes the yearly total cash flows sum to zero. **MOIC** is total cash received ÷ net cash paid out. **Payback** is when cumulative cash turns positive (interpolated within the year). **Peak capital at risk** is the deepest point of cumulative cash. **Break-even shortfall** is the production shortfall at which total cash received (financing plus trading) no longer covers the net advance.
""")

# ---------------------------------------------------------------- Briefing + runs
with tabs[5]:
    st.subheader("Briefing")
    draft = st.checkbox("Mark pages 'Draft, verify before sending'", value=cfg["briefing"]["draft_watermark"])
    if st.button("Generate briefing (PDF + Word)"):
        from cmm.briefing.build import generate

        with st.spinner("Building..."):
            paths = generate(draft=draft)
        for p in paths:
            st.download_button(f"Download {p.name}", p.read_bytes(), file_name=p.name)
    st.subheader("Recent runs")
    con = db.connect()
    runs = pd.read_sql_query("SELECT id, started_at, dry_run, documents_new, documents_prefiltered, ai_calls,"
                             " ai_cache_hits, input_tokens, output_tokens, cost_usd FROM runs ORDER BY id DESC LIMIT 20", con)
    st.dataframe(runs, hide_index=True, width="stretch")
    st.subheader("Source log (latest run)")
    log = pd.read_sql_query("SELECT source, url, status, detail FROM source_log WHERE run_id=(SELECT MAX(id) FROM runs)", con)
    st.dataframe(log, hide_index=True, width="stretch")
