"""How each source did the last time, and how the documents were read."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import store
from ..config import all_sources
from ..safe import esc
from . import common

STATES = {"failing": (":material/error: Failing", "Every request failed last time."),
          "partly": (":material/warning: Partly working", "Some requests failed last time."),
          "never": (":material/hourglass_empty: Never tried", "Press 'Collect new documents' on the Run page."),
          "empty": (":material/inbox: Nothing found", "It answered, but had nothing for us."),
          "working": (":material/check_circle: Working", ""),
          "off": (":material/toggle_off: Switched off", "Off in the settings files, mostly because the site refuses automated visits.")}


def render(con, cfg):
    st.title("Sources health")
    health = {h["source_id"]: h for h in store.list_source_health(con)}
    known, by = {s["id"]: s for s in all_sources(cfg)}, {k: [] for k in STATES}
    for i, s in known.items():
        h = health.get(i, {})
        by["off" if not s.get("enabled", True) else h.get("last_status") or "never"].append((s.get("label", i), h))
    if not health:
        st.info("No source has been tried yet. Collecting is free.")
        if st.button("Go to the Run page", type="primary"):
            common.goto("run_page")
    st.markdown(" · ".join(f"{STATES[k][0]}: **{len(v)}**" for k, v in by.items() if v))
    st.caption("A source that refuses automated visits is skipped and never worked around.")
    for k, items in by.items():
        if not items:
            continue
        with st.expander(f"{STATES[k][0]} ({len(items)})", expanded=k in ("failing", "partly")):
            if STATES[k][1]:
                st.caption(STATES[k][1])
            for label, h in items:
                line = f"**{esc(label)}**"
                if h:
                    line += (f"  \nLast tried {esc(h['last_attempt_at'][:16].replace('T', ' '))} UTC. Last success: "
                             f"{esc(h['last_success_at'][:10]) or 'never'}. New documents last time: {h['last_new_documents']}."
                             + (f" Failed {h['consecutive_failures']} times in a row." if h["consecutive_failures"] > 1 else ""))
                    if h["last_detail"]:
                        line += f"  \nLast problem: {esc(h['last_detail'])}"
                st.markdown(line)

    st.subheader("How the stored documents were read")
    read = pd.read_sql_query("SELECT CASE WHEN prefilter_pass=0 THEN 'Not relevant by keywords' WHEN COALESCE(read_status,'')='' THEN 'Selected, not read yet'"
                             " ELSE read_status END AS Reading, COUNT(*) AS Documents FROM documents GROUP BY 1 ORDER BY 2 DESC", con)
    if read.empty:
        st.caption("No documents are stored yet.")
    else:
        st.dataframe(read, hide_index=True, width="stretch")
        st.caption("'Keyword hit, not read' means that a keyword selected the document and nothing was taken from it.")
    runs = pd.read_sql_query("SELECT id AS Run, substr(started_at,1,16) AS Started, CASE WHEN COALESCE(finished_at,'')='' THEN 'did not finish' ELSE 'finished' END AS Ended,"
                             " mode AS Kind, documents_new AS 'New documents', documents_extracted AS 'Documents read', ROUND(cost_usd,4) AS 'Cost, USD',"
                             " stopped_reason AS Note FROM runs ORDER BY id DESC LIMIT 30", con)
    if len(runs):
        with st.expander("Past runs and every request"):
            st.dataframe(runs, hide_index=True, width="stretch")
            logged = [r[0] for r in con.execute("SELECT DISTINCT run_id FROM source_log ORDER BY run_id DESC LIMIT 30")]
            if logged:
                n = st.selectbox("Requests of run", logged)
                st.dataframe(pd.read_sql_query("SELECT COALESCE(NULLIF(source_id,''), source) AS Source, status AS Result, url AS Address, detail AS Detail"
                                               " FROM source_log WHERE run_id=?", con, params=(int(n),)), hide_index=True, width="stretch")
