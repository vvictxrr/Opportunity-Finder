"""CMM Deal Finder dashboard.  Run:  streamlit run app.py"""
from __future__ import annotations

import json
from dataclasses import replace

import pandas as pd
import pydeck as pdk
import streamlit as st

from cmm import db
from cmm.calculator import DealInputs, breakeven_shortfall, run_deal, sensitivity
from cmm.config import api_key, country_name, load_config, pack_for, resolve
from cmm.extract_schema import OPPORTUNITY_LABELS, SIGNALS, STAGE_LABELS, STAGES
from cmm.leads import build_leads, load_policy
from cmm.safe import esc, link

st.set_page_config(page_title=load_config().get("app_name", "CMM Deal Finder"), layout="wide")
cfg = load_config()
ACCENT = cfg["briefing"]["accent_colour"]
TYPE_COLOURS = {"financing": [31, 78, 121], "offtake": [46, 134, 193], "supply": [214, 137, 16],
                "feedstock": [39, 174, 96], "peer": [140, 140, 140]}
PART_LABEL = cfg["scoring"]["group_parts"]
ALL = "All countries (global)"


@st.cache_data(ttl=60)
def get_leads():
    return build_leads(db.connect(), cfg)


@st.cache_data
def world_geojson():
    p = resolve(cfg["paths"]["world_geojson"])
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


leads = get_leads()
countries = sorted({l["country"] for l in leads if l.get("country")}, key=lambda c: country_name(cfg, c))

st.title(cfg.get("app_name", "CMM Deal Finder"))
st.caption(f"Critical minerals and metals opportunities: {len(leads)} leads in {len(countries)} countries. "
           "Every signal links to its source. "
           + ("AI extraction enabled." if api_key() else "No API key: English documents are matched by rules, not AI. Others are not read "
              "(add ANTHROPIC_API_KEY to .env, then run `python -m cmm.pipeline extract`)."))

with st.sidebar:
    st.header("Scope")
    view = st.selectbox("Country", [ALL] + countries,
                        format_func=lambda c: c if c == ALL else f"{country_name(cfg, c)} ({c})",
                        help="Filters every tab. Pick a country to drill down on the map.")
    st.caption("Country packs: " + ", ".join(p["name"] for p in cfg["packs"].values()) + ". Global watchlist: "
               f"{sum(1 for l in leads if l.get('pack') == 'global')} companies.")
in_view = [l for l in leads if view == ALL or l.get("country") == view]

TAB = {k: i for i, k in enumerate(["leads", "lead", "map", "policy", "calc", "brief", "runs"])}
tabs = st.tabs(["Leads", "Lead page", "Map", "Policy and funding", "Deal calculator", "Briefings", "Run log"])

# ---------------------------------------------------------------- Leads
with tabs[TAB["leads"]]:
    c1, c2, c3, c4, c5 = st.columns(5)
    sel_c = c1.multiselect("Country", sorted({l["country"] for l in in_view}), format_func=lambda c: country_name(cfg, c))
    exch_all = sorted({e.strip() for l in in_view for e in (l.get("exchange") or "unknown").split(";")})
    sel_x = c2.multiselect("Exchange", exch_all)
    all_comm = sorted({c for l in in_view for c in l.get("commodities", [])})
    comm = c3.multiselect("Commodity", all_comm)
    regions = sorted({l.get("region") or "unknown" for l in in_view})
    region = c4.multiselect("Region", regions)
    stage = c5.multiselect("Stage", STAGES, format_func=STAGE_LABELS.get)
    d1, d2, d3 = st.columns([2, 2, 3])
    types = d1.multiselect("Opportunity type", list(OPPORTUNITY_LABELS), format_func=OPPORTUNITY_LABELS.get)
    fit = d2.multiselect("Group fit", list(PART_LABEL), format_func=PART_LABEL.get)
    min_score = d3.slider("Min overall score", -100, 150, 0)
    show_context = st.checkbox("Show context/peer entries", value=False)

    def keep(l):
        s = l["scores"]
        if not show_context and l.get("context_only"):
            return False
        if sel_c and l.get("country") not in sel_c:
            return False
        if sel_x and not {e.strip() for e in (l.get("exchange") or "unknown").split(";")} & set(sel_x):
            return False
        if types and not set(types) & set(l.get("opportunity_types", [])):
            return False
        if fit and not any(s[p]["total"] >= 30 for p in fit):
            return False
        if comm and not set(comm) & set(l.get("commodities", [])):
            return False
        if region and (l.get("region") or "unknown") not in region:
            return False
        if stage and l.get("stage") not in stage:
            return False
        return s["overall"]["total"] >= min_score

    rows = []
    for l in filter(keep, in_view):
        s = l["scores"]
        rows.append({"Lead": l["name"], "Country": l.get("country_name"), "Exchange": l.get("exchange") or "",
                     "Ticker": l.get("ticker") or "", "Overall": s["overall"]["total"],
                     "Financing": s["financing"]["total"], "Trading": s["trading"]["total"],
                     "Processing": s["processing"]["total"], "Types": ", ".join(l.get("opportunity_types", [])),
                     "Stage": STAGE_LABELS.get(l.get("stage"), l.get("stage")), "Region": l.get("region") or "",
                     "Commodities": ", ".join(l.get("commodities", [])), "Confidence": l.get("confidence"),
                     "Named partner": l.get("named_partner") or "", "Origin": l.get("origin")})
    df = pd.DataFrame(rows)
    st.dataframe(df, width="stretch", hide_index=True,
                 column_config={"Overall": st.column_config.ProgressColumn("Overall", min_value=0, max_value=150, format="%.1f")})
    st.caption(f"{len(rows)} of {len(in_view)} leads shown. A 'Named partner' means the lead already has a "
               "trading/offtake partner or signed offtake: decide whether to drop it.")

# ---------------------------------------------------------------- Lead page
with tabs[TAB["lead"]]:
    names = [l["name"] for l in in_view] or [l["name"] for l in leads]
    choice = st.selectbox("Lead", names)
    l = next(x for x in leads if x["name"] == choice)
    if l.get("named_partner"):
        st.warning(f"Named trading/offtake partner: {esc(l['named_partner'])}")
    if l.get("context_only"):
        st.info("Context/peer: shown for context, not ranked as a lead.")
    a, b = st.columns([3, 2])
    with a:
        st.subheader(esc(l["name"]))
        st.markdown(esc(l.get("what_it_does")))
        if l.get("summary"):
            st.markdown(esc(l["summary"]))
        where = ", ".join(x for x in (l.get("location"), l.get("region"), l.get("country_name")) if x)
        st.markdown(f"**Location:** {esc(where)}  \n"
                    f"**Project:** {esc(l.get('project') or '—')}  \n"
                    f"**Listing:** {esc(l.get('listing'))}{'' if l.get('listing_confirmed') else ' (unconfirmed)'}"
                    f"{' — ' + esc(l['listing_note']) if l.get('listing_note') else ''}  \n"
                    f"**Stage:** {esc(STAGE_LABELS.get(l.get('stage'), l.get('stage')))}  \n"
                    f"**Commodities:** {esc(', '.join(l.get('commodities', [])))}  \n"
                    f"**Feedstock:** {esc(l.get('feedstock') or '—')}  \n**Capacity:** {esc(l.get('capacity') or '—')}  \n"
                    f"**Confidence:** {esc(l.get('confidence'))}  \n"
                    f"**Map position:** {esc(l.get('coords_note') or 'as given in the watchlist')}")
        if l.get("mineralogy_note"):
            st.markdown(f"**Mineralogy (to assess):** {esc(l['mineralogy_note'])}")
        st.markdown(f"**Suggested next step:** {esc(l.get('next_step'))}")
        st.markdown("#### Signals")
        for key, desc in SIGNALS.items():
            s = l["signals"].get(key, {})
            mark = "✅" if s.get("value") else "▫️"
            extra = f" — {esc(s['amount'])}" if s.get("amount") else ""
            extra += f" — counterparty: {esc(s['counterparty'])}" if s.get("counterparty") else ""
            extra += " *(inferred)*" if s.get("inferred") else ""
            st.markdown(f"{mark} **{key}**{extra}  \n<small>{desc}</small>", unsafe_allow_html=True)
            for ev in s.get("evidence", []):
                if ev.get("kind") == "document":
                    english = f"> *English (machine translation):* {esc(ev['quote_english'])}  \n" if ev.get("quote_english") else ""
                    st.markdown(f"> {esc(ev['quote_original'])}  \n{english}"
                                f"> {link(ev.get('source'), ev['url'])} · {esc(ev.get('method_label'))}")
                else:
                    st.markdown(f"> {esc(ev['claim'])}  \n> {link(ev.get('source'), ev['url'])}"
                                f"{' — URL matched by researcher' if ev.get('url_uncertain') else ''} · {esc(ev.get('basis'))}")
        st.markdown("#### All evidence")
        for e in l.get("evidence", []):
            st.markdown(f"- {esc(e['claim'])} — {link(e.get('source'), e['url'])} "
                        f"<small>({esc(e.get('basis'))}, {esc(e.get('captured'))}{', URL unpinned' if e.get('url_uncertain') else ''})</small>",
                        unsafe_allow_html=True)
        for d in l.get("documents", []):
            st.markdown(f"- Document ({esc(d['method_label'])}): {link(d['title'] or d['url'], d['url'])}")
        if l.get("risks"):
            st.markdown("#### Risks")
            for r in l["risks"]:
                st.markdown(f"- {esc(r)}")
    with b:
        st.markdown("#### Score breakdown")
        for part in ("financing", "trading", "processing", "overall"):
            sc = l["scores"][part]
            st.markdown(f"**{PART_LABEL.get(part, 'Overall')}: {sc['total']}**")
            st.table(pd.DataFrame([(r, f"{p:g}") for r, p in sc["breakdown"]], columns=["Rule", "Points"]))

# ---------------------------------------------------------------- Map
with tabs[TAB["map"]]:
    world = view == ALL
    if world:
        st.caption("World view. Pick a country in the sidebar to drill down.")
    else:
        st.caption(f"{country_name(cfg, view)} drill-down. Choose '{ALL}' in the sidebar to return to the world view.")
    pts = []
    for l in in_view:
        if l.get("lat") is None:
            continue
        t = (l.get("opportunity_types") or ["peer"])[0]
        sc = l["scores"]["overall"]["total"]
        pts.append({"name": l["name"], "country": l.get("country_name"), "lat": l["lat"], "lon": l["lon"],
                    "type": OPPORTUNITY_LABELS.get(t, t), "colour": TYPE_COLOURS.get(t, [100, 100, 100]),
                    "score": sc, "approx": "approximate position" if (l.get("coords_note") or "").startswith("Approximate") else "",
                    "radius": (60000 + max(0, sc) * 1500) if world else (6000 + max(0, sc) * 120)})
    mdf = pd.DataFrame(pts)
    pack = pack_for(cfg, view) if not world else None
    if world:
        vs = pdk.ViewState(latitude=20, longitude=10, zoom=1.1)
    elif pack and pack.get("map"):
        vs = pdk.ViewState(latitude=pack["map"]["lat"], longitude=pack["map"]["lon"], zoom=pack["map"]["zoom"])
    elif len(mdf):
        span = max(mdf.lat.max() - mdf.lat.min(), mdf.lon.max() - mdf.lon.min(), 1.0)
        zoom = max(2.0, min(6.0, 8.5 - span ** 0.5 * 1.2))
        vs = pdk.ViewState(latitude=float(mdf.lat.mean()), longitude=float(mdf.lon.mean()), zoom=zoom)
    else:
        vs = pdk.ViewState(latitude=20, longitude=10, zoom=1.1)
    layers = []
    gj = world_geojson()
    if gj:
        have = {l["country"] for l in leads} if world else {view}
        counts = {}
        for l in leads:
            counts[l["country"]] = counts.get(l["country"], 0) + 1
        feats = []
        for f in gj["features"]:
            iso = f["properties"].get("iso_a2")
            if iso in have:
                feats.append({**f, "properties": {**f["properties"], "leads": counts.get(iso, 0)}})
        layers.append(pdk.Layer("GeoJsonLayer", data={"type": "FeatureCollection", "features": feats},
                                get_fill_color=[31, 78, 121, 40], get_line_color=[31, 78, 121, 160],
                                line_width_min_pixels=1, pickable=False))
    layers.append(pdk.Layer("ScatterplotLayer", data=mdf, get_position="[lon, lat]", get_fill_color="colour",
                            get_radius="radius", pickable=True, opacity=0.8, stroked=True,
                            get_line_color=[255, 255, 255], radius_min_pixels=3))
    st.pydeck_chart(pdk.Deck(map_style=None, initial_view_state=vs, layers=layers,
                             tooltip={"text": "{name}\n{country}\n{type}\nScore {score}\n{approx}"}))
    st.markdown(" · ".join(f"<span style='color:rgb{tuple(c)}'>●</span> {OPPORTUNITY_LABELS[k]}"
                           for k, c in TYPE_COLOURS.items()), unsafe_allow_html=True)
    st.caption("Colour = primary opportunity type. Size = overall score. Shaded = countries with leads. "
               "Points without a captured site sit at the centre of their region or country (labelled approximate).")
    if world and len(mdf):
        by_c = mdf.groupby("country").agg(leads=("name", "count"), top_score=("score", "max")).sort_values("top_score", ascending=False)
        st.dataframe(by_c, width="stretch")
    missing = [l["name"] for l in in_view if l.get("lat") is None]
    if missing:
        st.caption("Not mapped (location unknown): " + esc(", ".join(missing)))

# ---------------------------------------------------------------- Policy
with tabs[TAB["policy"]]:
    pol_countries = [c for c in countries if c in cfg["packs"]]
    if view == ALL:
        pick = st.multiselect("Country", pol_countries, default=pol_countries, format_func=lambda c: country_name(cfg, c))
    else:
        pick = [view]
    policy = load_policy(cfg)
    shown = 0
    for sec in policy["sections"]:
        if sec.get("country") not in pick:
            continue
        shown += 1
        st.subheader(f"{esc(sec['title'])} ({esc(sec.get('country_name'))})")
        for p in sec["points"]:
            st.markdown(f"- {esc(p['text'])} — {link(p['source'], p['url'])} <small>({esc(p['basis'])}, {esc(p['captured'])}"
                        f"{', URL unpinned' if p.get('url_uncertain') else ''})</small>", unsafe_allow_html=True)
    if not shown:
        st.info("No sourced policy and funding points for this selection. Policy points live in each country pack "
                "(config/countries/<pack>/policy.yaml); add a pack to cover a new country.")

# ---------------------------------------------------------------- Calculator
with tabs[TAB['calc']]:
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

# ---------------------------------------------------------------- Briefings
with tabs[TAB["brief"]]:
    st.subheader("Country briefing")
    draft = st.checkbox("Mark pages 'Draft, verify before sending'", value=cfg["briefing"]["draft_watermark"])
    bc = st.selectbox("Country", countries, index=countries.index(view) if view in countries else
                      (countries.index("PL") if "PL" in countries else 0), format_func=lambda c: country_name(cfg, c))
    if st.button("Generate country briefing (PDF + Word)"):
        from cmm.briefing.build import generate

        with st.spinner("Building..."):
            paths = generate(country=bc, draft=draft)
        for p in paths:
            st.download_button(f"Download {p.name}", p.read_bytes(), file_name=p.name)
    st.subheader("Global Top 10 leads (one page)")
    if st.button("Generate Top 10 (PDF + Word)"):
        from cmm.briefing.top10 import generate_top10

        with st.spinner("Building..."):
            paths = generate_top10(draft=draft)
        for p in paths:
            st.download_button(f"Download {p.name}", p.read_bytes(), file_name=p.name, key="t10" + p.suffix)

# ---------------------------------------------------------------- Run log
with tabs[TAB["runs"]]:
    con = db.connect()
    runs = pd.read_sql_query(
        "SELECT id, started_at, finished_at, mode, scope, dry_run, documents_new, documents_prefiltered,"
        " extraction_method, documents_extracted, ai_calls, ai_cache_hits, input_tokens, output_tokens,"
        " ROUND(cost_usd, 4) AS cost_usd, stopped_reason FROM runs ORDER BY id DESC LIMIT 30", con)
    if runs.empty:
        st.info("No runs yet. Run `python -m cmm.pipeline scan --global`.")
    else:
        last = runs.iloc[0]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Latest run", f"#{last['id']} ({last['mode'] or 'scan'})")
        m2.metric("New documents", int(last["documents_new"] or 0))
        m3.metric("Documents extracted", int(last["documents_extracted"] or 0))
        m4.metric("API cost (USD)", f"{float(last['cost_usd'] or 0):.4f}")
        if last.get("stopped_reason"):
            st.warning(f"Run note: {esc(last['stopped_reason'])}")
        st.markdown("#### Runs")
        st.dataframe(runs, hide_index=True, width="stretch")
        logged = {r[0] for r in con.execute("SELECT DISTINCT run_id FROM source_log")}
        ids = runs["id"].tolist()
        default = next((i for i, r in enumerate(ids) if r in logged), 0)
        run_id = st.selectbox("Run (source log)", ids, index=default,
                              help="Defaults to the latest run that fetched sources; extract-only runs fetch nothing.")
        reads = pd.read_sql_query("SELECT read_status AS reading, COUNT(*) AS documents FROM documents WHERE prefilter_pass=1"
                                  " AND COALESCE(read_status,'')<>'' GROUP BY read_status", con)
        if len(reads):
            st.markdown("#### How the selected documents were read")
            st.dataframe(reads, hide_index=True, width="stretch")
            st.caption("'Keyword hit, not read' means a keyword selected the document and nothing has been taken from it.")
        log = pd.read_sql_query("SELECT COALESCE(NULLIF(source_id,''), source) AS source, status, url, detail"
                                " FROM source_log WHERE run_id=?", con, params=(int(run_id),))
        st.markdown("#### Sources: worked or skipped")
        if log.empty:
            st.caption("No source log for this run.")
        else:
            ok = {"ok", "cached"}
            summ = log.assign(worked=log.status.isin(ok)).groupby("source").agg(
                requests=("status", "count"), worked=("worked", "sum"),
                statuses=("status", lambda s: ", ".join(f"{k} ×{v}" for k, v in s.value_counts().items())))
            summ["result"] = summ.apply(lambda r: "worked" if r.worked == r.requests else
                                        ("partly worked" if r.worked else "skipped / blocked"), axis=1)
            st.dataframe(summ.reset_index(), hide_index=True, width="stretch")
            st.markdown("#### Every request")
            st.dataframe(log, hide_index=True, width="stretch")
        st.caption("Blocked sources are logged and skipped, never worked around: robots.txt (including rules that bar "
                   "AI agents), bot challenges, terms of use and HTTP errors.")
