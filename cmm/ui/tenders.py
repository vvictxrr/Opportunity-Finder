"""Public tenders: open ones first, then contracts that end soon, because those come up again."""
from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from .. import store
from ..safe import esc, link
from . import common

SOURCES = {"ted": "TED, the EU tender journal", "bzp": "BZP, the Polish tender bulletin"}
SHOW = 30


def followed_up(t: dict, rows: list[dict]) -> bool:
    """The same buyer has since published a tender or an award for the same material, so this advance notice is history."""
    buyer = lambda x: x["buyer_entity_id"] or x["buyer_name"]          # noqa: E731
    return any(not (x["notice_type"] or "").startswith("pin") and buyer(x) == buyer(t) and x["commodity"] == t["commodity"]
               and x["published_date"] > t["published_date"] for x in rows)


def render(con, cfg):
    st.title("Tenders")
    rows = store.list_tenders(con)
    if not rows:
        st.info("No tenders are stored yet. They come from the EU and Polish tender bulletins. Collecting is free.")
        if st.button("Go to the Run page", type="primary"):
            common.goto("run_page")
        return
    today = date.today().isoformat()
    soon = (date.today() + timedelta(days=30 * int(cfg["ui"]["tender_ending_months"]))).isoformat()

    def state(t):
        if t["deadline"] and t["deadline"][:10] >= today:
            return "open"
        if (t["notice_type"] or "").startswith("pin") and max(t["contract_end"], t["contract_start"], t["deadline"])[:10] >= today:
            return "past" if followed_up(t, rows) else "planned"
        return "ending" if t["contract_end"] and today <= t["contract_end"][:10] <= soon else "past"
    groups = {k: [t for t in rows if state(t) == k] for k in ("open", "planned", "ending", "past")}
    materials = sorted({c.strip() for t in rows for c in (t["commodity"] or "").split(",") if c.strip()})
    pick = st.multiselect("Material", materials)
    for k, title, why in (("open", "Open now", "The deadline has not passed."),
                          ("planned", "Announced in advance", "The buyer says that a tender is coming."),
                          ("ending", f"Contract ends within {cfg['ui']['tender_ending_months']} months", "The buyer may run a new tender."),
                          ("past", "Past tenders", "Useful to see who buys, how much and from whom.")):
        found = [t for t in groups[k] if not pick or set(pick) & {c.strip() for c in t["commodity"].split(",")}]
        st.subheader(f"{title} ({len(found)})")
        st.caption(why if found else "None on file.")
        found.sort(key=lambda t: t["deadline"] if k == "open" else t["contract_end"] if k == "ending" else "")
        for t in found[:SHOW]:
            card(t)
        if len(found) > SHOW:
            st.caption(f"{len(found) - SHOW} more are not shown. Choose a material to see fewer.")


def money(v, currency) -> str:
    return f"{esc(currency)} {v:,.0f}".strip()


def card(t):
    with st.container(border=True):
        st.markdown(f"**{esc(t['title_english'] or t['title'])}**" + (f"  \n{esc(t['title'])}" if t["title_english"] and t["title"] != t["title_english"] else ""))
        facts = [("Buyer", esc(t["buyer_name"])), ("Material", esc(t["commodity"])),
                 ("Quantity", esc(t["quantity_text"]) or (f"{t['quantity_t']:,.0f} t" if t["quantity_t"] else "")),
                 ("Estimated value", money(t["estimated_value"], t["currency"]) if t["estimated_value"] else ""),
                 ("Awarded for", money(t["award_value"], t["currency"]) if t["award_value"] else ""), ("Won by", esc(t["winner_name"])),
                 ("Bids", str(t["bids_received"]) if t["bids_received"] is not None else ""), ("Deadline", esc(t["deadline"])),
                 ("Contract", esc(" to ".join(x for x in (t["contract_start"], t["contract_end"]) if x)))]
        st.markdown(" · ".join(f"{k}: **{v}**" for k, v in facts if v) or "The notice gives no details that we could read.")
        common.small([f"{common.LEVELS['register_filing']} · {link(SOURCES.get(t['source'], t['source']), t['source_url'])}, notice {esc(t['notice_id'])} · "
                   f"published {esc(t['published_date'] or 'on an unknown date')} · read {esc(t['accessed_date'])}"])
