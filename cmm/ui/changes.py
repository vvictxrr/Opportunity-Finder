"""What is new since last week: facts, status changes, tenders and rank moves."""
from __future__ import annotations

import streamlit as st

from .. import store
from ..safe import esc
from . import common, snapshots
from .common import score_words
from .tenders import card

SHOW = 25
BACKGROUND = ("context", "country")


def show(claims, names):
    for c in claims[::-1][:SHOW]:
        with st.container(border=True):
            common.fact(c, names.get(c["entity_id"]) or c["name_as_written"])
    if len(claims) > SHOW:
        st.caption(f"{len(claims) - SHOW} older ones are not shown.")


def render(con, cfg):
    st.title("What changed")
    if common.first_steps(con):
        return
    days = st.segmented_control("Look back", [7, 14, 30], default=7, format_func=lambda d: "This week" if d == 7 else f"{d} days", key="keep_days") or 7
    x = snapshots.changes(con, days)
    st.caption(f"Since {x['since'][:10]}.")
    if x["starting_set"]:
        st.info(f"The database was first filled in this period, with {x['starting_set']} facts. They are the starting point, so they are not listed as new.")

    st.subheader(f"New facts ({len(x['claims'])})")
    names = {e["id"]: e["legal_name"] for e in store.list_entities(con)}
    waiting = sum(c["status"] == "review" for c in x["claims"])
    good = [c for c in x["claims"] if c["status"] == "accepted"]
    if waiting:
        st.markdown(f"Waiting for your decision: **{waiting}**")
        if st.button("Go to the Review page"):
            common.goto("review")
    show([c for c in good if c["field"] not in BACKGROUND], names)
    plain = [c for c in good if c["field"] in BACKGROUND]
    if plain:
        with st.expander(f"Background and register facts ({len(plain)})"):
            show(plain, names)
    if not x["claims"]:
        st.caption("No new facts. To look for some, use the Run page.")

    st.subheader(f"Status changes ({len(x['statuses'])})")
    if x["statuses"]:
        common.bullets(f"{h['at'][:10]}: {h['title']}, {h['old_status']} to {h['new_status']}" + (f". Reason: {h['reason']}" if h["reason"] else "") for h in x["statuses"])
    else:
        st.caption("You have not changed any status in this period.")

    st.subheader(f"New tenders ({len(x['tenders'])})")
    for t in x["tenders"][:SHOW]:
        card(t)
    if not x["tenders"]:
        st.caption("No tender on file was published in this period.")

    moves(x["ranks"])


def _place(r) -> str:
    return "not there" if r is None else "not recommended" if not r["rank"] else f"rank {r['rank']}" + ("" if r["main_list"] else ", to check first")


def moves(x):
    st.subheader(f"Moves in the ranking ({len(x['moves'])})")
    if not x["after"]:
        st.caption("The ranking is stored after each run. There are not two of them to compare yet. 'Score and store the ranking' on the Run page adds one.")
        return
    st.caption(f"{esc(x['before']['at'][:10])} against {esc(x['after']['at'][:10])}."
               + ("" if x["same_rules"] else " The scoring rules changed in between, so some moves come from the rules and not from new facts."))
    if not x["moves"]:
        st.caption("No lead moved.")
    for m in x["moves"]:
        old, new = m["old"], m["new"]
        up = old and new and old["rank"] and new["rank"] and old["rank"] - new["rank"]
        sign = ":material/arrow_upward: up" if up and up > 0 else ":material/arrow_downward: down" if up else ":material/sync_alt: changed"
        st.markdown(f"- {sign}: **{esc(m['title'])}**, {_place(old)} to {_place(new)}"
                    + (f", score {score_words(old['low'], old['high'])} to now {score_words(new['low'], new['high'])}" if old and new else ""))
