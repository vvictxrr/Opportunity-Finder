"""Policy and funding points from the country pack, each with its evidence level and dates."""
from __future__ import annotations

import streamlit as st

from ..leads import load_policy
from ..safe import esc, link
from .common import LABELS, LEVELS


def render(con, cfg):
    st.title("Policy and funding")
    sections = [s for s in load_policy(cfg)["sections"] if s.get("points")]
    if not sections:
        st.info("No policy points are on file. They are kept in policy.yaml in the country's folder.")
        return
    points = [p for s in sections for p in s["points"]]
    weak = sum(level(p) == "search_summary" for p in points)
    if weak:
        st.warning(f"{weak} of {len(points)} points were seen only in a search summary. Open the link and read the page before you use one of these.")
    pick = st.multiselect("Topic", range(len(sections)), format_func=lambda i: sections[i]["title"])
    for i, s in enumerate(sections):
        if pick and i not in pick:
            continue
        st.subheader(esc(s["title"]))
        for p in s["points"]:
            with st.container(border=True):
                st.markdown(esc(p.get("text") or p.get("statement")))
                if p.get("quote_original"):
                    st.markdown(f"> Original: “{esc(p['quote_original'])}”")
                if p.get("quote_english"):
                    st.markdown(f"> English, **{'translated by a person' if p.get('translation_status') == 'human' else 'machine translation'}**: “{esc(p['quote_english'])}”")
                lv = level(p)
                label = LABELS.get(p.get("label"), LABELS["unverified"] if lv == "search_summary" else "")
                published, read = p.get("published") or p.get("published_date"), p.get("captured") or p.get("accessed_date")
                st.caption("  \n".join([" · ".join(x for x in (label, LEVELS.get(lv) or esc(lv)) if x),
                                        f"{link(p.get('source') or p.get('source_name') or 'Source', p.get('url') or p.get('source_url'))} · "
                                        + (f"published {esc(published)}" if published else "publication date not recorded") + f" · read {esc(read or 'on an unknown date')}"
                                        + (" · the exact page is not certain" if p.get("url_uncertain") else "")]))


def level(p: dict) -> str:
    return p.get("evidence_level") or p.get("basis") or "search_summary"
