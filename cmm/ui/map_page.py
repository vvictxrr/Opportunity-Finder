"""Map of Poland. A lead gets a point only if a source gives coordinates. Otherwise its region is shaded and it is listed."""
from __future__ import annotations

import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from ..config import country_name
from ..safe import esc, link
from . import common
from .common import NOT_STATED, STATE_WORDS, score_words

SHADES = ["#f3f3f3", "#cce3fd", "#84b9f3", "#338ced", "#1757ac"]


@st.cache_data
def regions(path: str) -> dict | None:
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def render(con, cfg):
    code = cfg["ui"]["country"]
    st.title(f"Map of {country_name(cfg, code)}")
    if common.first_steps(con):
        return
    rows = [r for r in common.rows(con, cfg) if r["opp"]["country"] == code and r["score"].rank]
    placed = [r for r in rows if r["details"].get("lat") is not None]
    rest = [r for r in rows if r["details"].get("lat") is None]
    left, right = st.columns([3, 2], gap="large")
    with left:
        shapes = regions(str(Path(cfg["packs"][code]["dir"]) / "regions.geojson"))
        if shapes:
            chart(shapes, rows, placed)
        else:
            st.info("There is no map file for this country.")
        st.caption("Darker means more leads in that voivodeship, by the region stated in the lead's file. The number is the count. A dot is an exact "
                   "place, shown only if a source gives coordinates. "
                   + (f"{len(placed)} of {len(rows)} leads have one." if placed else "No lead has a sourced position yet, so there are no dots.")
                   + " Borders: Natural Earth, public domain.")
    with right:
        st.subheader(f"Without an exact position ({len(rest)})")
        by = {}
        for r in rest:
            by.setdefault(r["region"], []).append(r)
        for region in sorted(by, key=lambda x: (x == NOT_STATED, x)):
            st.markdown(f"**{esc(region if region != NOT_STATED else 'Region not stated')}**")
            for r in by[region]:
                lead_line(r)
        if placed:
            st.subheader(f"With a sourced position ({len(placed)})")
            for r in placed:
                lead_line(r)
                st.caption("Position from " + link("this page", r["details"].get("coordinates_source")))


def lead_line(r):
    text, button = st.columns([4, 1], vertical_alignment="center")
    with text:
        st.markdown(f"{r['score'].rank}. {esc(r['opp']['title'])}  \n:small[{score_words(r['score'].low, r['score'].high)} of 100 · {STATE_WORDS[r['state']]}]")
    with button:
        if st.button("Open", key=f"map_{r['id']}"):
            common.open_lead(r["id"])


def chart(shapes, rows, placed):
    count, names = {}, {}
    for r in rows:
        count[r["region"]] = count.get(r["region"], 0) + 1
        names.setdefault(r["region"], []).append(f"{r['score'].rank}. {r['opp']['title']}")
    features, labels = [], []
    for f in shapes["features"]:
        region = f["properties"]["region"]
        n = count.get(region, 0)
        features.append({**f, "properties": {"region": region, "leads": n, "names": "; ".join(names.get(region, [])) or "none"}})
        if n:
            ring = max((p[0] for p in f["geometry"]["coordinates"]), key=len)
            xs, ys = [p[0] for p in ring], [p[1] for p in ring]
            labels.append({"lon": (min(xs) + max(xs)) / 2, "lat": (min(ys) + max(ys)) / 2, "text": str(n), "leads": n})
    base = alt.Chart(alt.Data(values=features)).mark_geoshape(stroke="#ffffff", strokeWidth=2).encode(
        color=alt.Color("properties.leads:Q", scale=alt.Scale(type="threshold", domain=[1, 2, 4, 6], range=SHADES), legend=None),
        tooltip=[alt.Tooltip("properties.region:N", title="Voivodeship"), alt.Tooltip("properties.leads:Q", title="Leads"),
                 alt.Tooltip("properties.names:N", title="Which")])
    numbers = alt.Chart(pd.DataFrame(labels or [{"lon": 19, "lat": 52, "text": "", "leads": 0}])).mark_text(fontSize=16, fontWeight="bold").encode(
        longitude="lon:Q", latitude="lat:Q", text="text:N",
        color=alt.condition("datum.leads >= 4", alt.value("#ffffff"), alt.value(common.INK)))
    layers = [base, numbers]
    if placed:
        points = pd.DataFrame([{"lon": r["details"]["lon"], "lat": r["details"]["lat"], "lead": r["opp"]["title"],
                                "score": score_words(r["score"].low, r["score"].high)} for r in placed])
        layers.append(alt.Chart(points).mark_circle(size=130, color=common.ORANGE, stroke="#ffffff", strokeWidth=2, opacity=1).encode(
            longitude="lon:Q", latitude="lat:Q", tooltip=["lead:N", "score:N"]))
    st.altair_chart(alt.layer(*layers).project("mercator").properties(height=460).configure_view(strokeWidth=0), width="stretch",
                    alt="Map of the voivodeships with the number of leads in each. The list beside it holds the same facts.")
