"""The older list of companies worldwide, with simple points. Kept apart from the Polish opportunities."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ..extract_schema import STAGE_LABELS
from ..leads import build_leads
from ..safe import esc, link
from .common import LEVELS


def render(con, cfg):
    st.title("Company watchlist")
    st.markdown("Companies worldwide that the scans look out for. The points come from the older, simpler method, so do not compare them with the scores "
                "on the Opportunities page. Much of it was seen only in search summaries.")
    leads = [l for l in build_leads(con, cfg) if not l.get("context_only")]
    countries = sorted({l.get("country_name") or "Unknown" for l in leads})
    pick = st.multiselect("Country", countries)
    leads = [l for l in leads if not pick or (l.get("country_name") or "Unknown") in pick]
    st.dataframe(pd.DataFrame([{"Company": l["name"], "Country": l.get("country_name"), "Points, old method": l["scores"]["overall"]["total"],
                                "Materials": ", ".join(l.get("commodities", [])), "Stage": STAGE_LABELS.get(l.get("stage"), l.get("stage")),
                                "Known partner": l.get("named_partner") or ""} for l in leads]), hide_index=True, width="stretch")
    if not leads:
        return
    l = leads[st.selectbox("Look at one company", range(len(leads)), format_func=lambda i: leads[i]["name"])]
    st.subheader(esc(l["name"]))
    st.markdown(esc(l.get("summary") or l.get("what_it_does")))
    for e in l.get("evidence", []):
        st.markdown(f"- {esc(e['claim'])} ({link(e.get('source') or 'source', e['url'])}, {esc(LEVELS.get(e.get('basis'), e.get('basis')))}, {esc(e.get('captured'))})")
    for key, s in l["signals"].items():
        for ev in s.get("evidence", []) if s.get("value") else []:
            if ev.get("kind") == "document":
                st.markdown(f"> {esc(ev['quote_original'])}")
                if ev.get("quote_english"):
                    st.markdown(f"> English, **machine translation**: {esc(ev['quote_english'])}")
                st.caption(f"{link(ev.get('source') or 'source', ev['url'])} · {esc(ev.get('method_label'))}")
