"""The ranked list: main list, ideas to check first, and what we advise against."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ..safe import esc
from . import common
from .common import AGAINST, ASIDE, HELD, LEVELS, MAIN, business_label, score_words


def render(con, cfg):
    st.title("Opportunities")
    if common.first_steps(con):
        return
    sliders(cfg)
    common.trial_banner(cfg, "list")
    rows = common.rows(con, cfg)
    n = {s: sum(r["state"] == s for r in rows) for s in (MAIN, HELD, ASIDE, AGAINST)}
    st.markdown(f"**{n[MAIN]}** on the main list, **{n[HELD]}** ideas to check first, **{n[AGAINST]}** not recommended"
                + (f", **{n[ASIDE]}** set aside by you" if n[ASIDE] else "") + ". "
                "The score is a range from 0 to 100. The low end counts everything unknown as nothing, the high end counts it as full marks. "
                "Leads rank by the low end.")
    chosen = filters(rows, cfg)
    shown = [r for r in rows if keep(r, chosen)]
    as_table = st.segmented_control("Show as", ["Cards", "Table"], default="Cards", key="keep_view") == "Table"
    section(cfg, shown, MAIN, "Main list", "A source states a reason to talk, and nothing holds the lead back.", as_table)
    section(cfg, shown, HELD, "Ideas to check first", "Ranked together with the main list, but something must be checked before they go into a "
            "briefing. Each one says what.", as_table)
    section(cfg, shown, ASIDE, "Set aside by you", "You parked or rejected these. Open one to change that.", as_table)
    section(cfg, shown, AGAINST, "Not recommended", "We looked at these and advise against them. They have no rank.", as_table)
    if not shown:
        st.info("No lead matches these filters. Press 'Clear filters' to see all of them.")


def sliders(cfg):
    with st.expander("Try other weights", icon=":material/tune:"):
        st.caption("This changes only what you see here. Files, reports and stored rankings keep the standard weights. "
                   "The numbers are scaled to add up to 100. All weights are proposals.")
        cols = st.columns(3)
        for i, (k, c) in enumerate(cfg["rubric"]["criteria"].items()):
            key = f"keep_w_{k}"
            st.session_state.setdefault(key, int(c["weight"]))
            cols[i % 3].slider(f"{c['label']} (standard {c['weight']})", 0, int(cfg["ui"]["weight_max"]), key=key)


def _clear():
    for k in [k for k in st.session_state if str(k).startswith("keep_f_")]:
        del st.session_state[k]


def filters(rows, cfg) -> dict:
    f = {}
    chosen = sum(bool(v) for k, v in st.session_state.items() if str(k).startswith("keep_f_"))
    with st.expander(f"Filters ({chosen} in use)" if chosen else "Filters", icon=":material/filter_list:", expanded=bool(chosen)):
        def values(get):
            return sorted({v for r in rows for v in get(r)})

        a, b, c, d = st.columns(4)
        f["business"] = a.multiselect("Business", list(cfg["rubric"]["businesses"]), format_func=lambda k: business_label(cfg, k), key="keep_f_business")
        f["type"] = b.multiselect("Opportunity type", values(lambda r: [r["type"]]), key="keep_f_type")
        f["company"] = c.multiselect("Company type", values(lambda r: [r["company_type"]]), key="keep_f_company")
        f["commodity"] = d.multiselect("Commodity", values(lambda r: r["commodities"]), key="keep_f_commodity")
        a, b, c, d = st.columns(4)
        f["region"] = a.multiselect("Voivodeship", values(lambda r: [r["region"]]), key="keep_f_region")
        f["level"] = b.multiselect("Best evidence", [k for k in LEVELS if any(r["level"] == k for r in rows)], format_func=LEVELS.get, key="keep_f_level",
                                   help="The strongest kind of source behind the score.")
        f["status"] = c.multiselect("Your status", values(lambda r: [r["status"]]), key="keep_f_status")
        f["score"] = d.slider("Low score at least", 0, 100, key="keep_f_score")
        st.button("Clear filters", on_click=_clear)
    return f


def keep(r, f) -> bool:
    return bool((not f["business"] or set(f["business"]) & set(r["opp"]["businesses"]))
                and (not f["type"] or r["type"] in f["type"]) and (not f["company"] or r["company_type"] in f["company"])
                and (not f["commodity"] or set(f["commodity"]) & set(r["commodities"])) and (not f["region"] or r["region"] in f["region"])
                and (not f["level"] or r["level"] in f["level"]) and (not f["status"] or r["status"] in f["status"])
                and r["score"].low >= f["score"])


def section(cfg, rows, state, title, explain, as_table):
    rows = [r for r in rows if r["state"] == state]
    if not rows:
        return
    st.subheader(f"{title} ({len(rows)})")
    st.caption(explain)
    if as_table:
        table(cfg, rows)
        return
    for r in rows:
        card(cfg, r)


def why_held(r) -> list[str]:
    if r["state"] == ASIDE:
        return [f"You set the status to {r['status']}."]
    return [r["opp"]["not_recommended"]] if r["state"] == AGAINST and r["opp"]["not_recommended"] else r["score"].held_because


def card(cfg, r):
    s, o = r["score"], r["opp"]
    with st.container(border=True):
        left, right = st.columns([4, 1], vertical_alignment="center")
        with left:
            st.markdown(f"**{f'{s.rank}. ' if s.rank else ''}{esc(o['title'])}**  \n{esc(r['entity'].get('legal_name') or 'No company named')}")
            common.score_bar(s.low, s.high)
            st.markdown(f"**{score_words(s.low, s.high)}** of 100, best for {esc(business_label(cfg, s.best_business))}"
                        + (f". Rank {s.rank_low} to {s.rank_high} if the weights move" if s.rank and s.rank_low != s.rank_high else ""))
            common.small([" · ".join(esc(x) for x in (r["type"], r["company_type"], ", ".join(r["commodities"]), r["region"],
                                                   LEVELS.get(r["level"], "No evidence used"), f"Status: {r['status']}") if x)])
            for why in why_held(r):
                st.markdown(f"{':material/block: Why not' if r['state'] == AGAINST else ':material/inventory_2: Set aside' if r['state'] == ASIDE else ':material/pause_circle: Check first'}: {esc(why)}")
            if any(x.startswith("Similar to ") for x in s.flags):
                st.markdown(":material/flag: Similar to a lead you rejected. See its detail page.")
        if right.button("Open", key=f"open_{o['id']}", width="stretch", icon=":material/arrow_forward:"):
            common.open_lead(o["id"])


def table(cfg, rows):
    df = pd.DataFrame([{
        "Rank": r["score"].rank or None, "Opportunity": r["opp"]["title"], "Company": r["entity"].get("legal_name") or "",
        "Low": r["score"].low, "High": r["score"].high, "Best for": business_label(cfg, r["score"].best_business),
        **{f"{b['label']}, low": next(x.low for x in r["score"].businesses if x.business == k) for k, b in cfg["rubric"]["businesses"].items()},
        "Type": r["type"], "Region": r["region"], "Best evidence": LEVELS.get(r["level"], ""), "Status": r["status"],
        "Held or advised against because": " ".join(why_held(r))} for r in rows])
    st.dataframe(df, hide_index=True, width="stretch", column_config={
        k: st.column_config.NumberColumn(format="%.1f") for k in df.columns if k in ("Low", "High") or k.endswith(", low")})
