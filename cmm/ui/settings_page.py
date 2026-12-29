"""Settings: API key, cost caps, draft mark, your name, and a copy of your own work."""
from __future__ import annotations

from datetime import date

import streamlit as st

from ..safe import esc
from . import keys, prefs, status_file


def render(con, cfg):
    st.title("Settings")
    key_part()
    p = prefs.load(cfg)
    st.subheader("Cost caps and reports")
    with st.form("prefs"):
        a, b = st.columns(2)
        scan = a.number_input("Most that one AI reading run may spend, USD", 0.0, prefs.MAX_CAP, p["scan_cap"], 0.5)
        final = b.number_input("Most that one final check may spend, USD", 0.0, prefs.MAX_CAP, p["final_cap"], 0.5)
        draft = st.toggle("Mark reports 'Draft, verify before sending'", p["draft"])
        name = st.text_input("Your name for decisions and notes", p["name"], max_chars=80, help="Saved beside each decision, on this computer only.")
        if st.form_submit_button("Save settings"):
            prefs.save(cfg, scan_cap=float(scan), final_cap=float(final), draft=bool(draft), name=name.strip())
            st.success("Saved.")
    st.caption("The caps hold for runs started from this dashboard. As a second safety, set a monthly limit in the Anthropic Console.")
    copy_part(con)


def key_part():
    st.subheader("Anthropic API key")
    said = st.session_state.pop("key_message", None)
    if said:
        st.success(said)
    now = keys.status()
    if now["set"]:
        st.markdown(f":material/key: A key is saved" + (f". It ends in **{esc(now['ending'])}**." if now["ending"] else "."))
        if not now["from_file"]:
            st.warning("This key comes from the settings of your computer (an environment variable), not from this page. That one is used first when the dashboard starts.")
    else:
        st.markdown(":material/key_off: No key is saved. Everything except AI reading works without one.")
    st.html("<style>.st-key-new_key button {display: none}</style>")          # no eye button: a key is never shown in full
    with st.form("key", clear_on_submit=True):
        new = st.text_input("Paste a new key", type="password", autocomplete="off", key="new_key", help="You get one in the Anthropic Console, under API keys.")
        if st.form_submit_button("Save key"):
            wrong = keys.problem(new.strip())
            if wrong:
                st.error(wrong)
            else:
                keys.save(new)
                st.session_state["key_message"] = "The key is saved. It has not been tested: the first AI run does that."
                st.rerun()
    st.caption("The key is kept in the file .env in the tool's folder, on this computer. Git ignores that file. Do not send it to anyone. "
               "This page shows the last 4 characters at most.")
    if now["set"] and now["from_file"] and st.button("Remove the key", icon=":material/delete:"):
        keys.remove()
        st.session_state["key_message"] = "The key was removed from this computer. To make it useless for everyone, also delete it in the Anthropic Console."
        st.rerun()


def copy_part(con):
    st.subheader("A copy of your own work")
    st.markdown("Status, notes and review decisions exist only in the database on this computer. Save a copy now and then. Loading a copy adds to what is here "
                "and deletes nothing. If both changed a status, the newer change wins.")
    st.download_button("Save status and notes to a file", status_file.export(con).encode("utf-8"), file_name=f"opportunity-finder-notes-{date.today().isoformat()}.json",
                       mime="application/json", icon=":material/download:", on_click="ignore")
    st.caption("The file can hold private notes. Keep it out of the public repository.")
    up = st.file_uploader("Load a saved file", type=["json"])
    if up is None:
        return
    try:
        data = status_file.read(up.getvalue())
    except ValueError as e:
        st.error(esc(e))
        return
    notes = sum(len(o["notes"]) for o in data["opportunities"])
    st.markdown(f"This file holds {len(data['opportunities'])} leads, {notes} notes and {len(data['claims']) + len(data['names'])} review decisions, saved {esc(str(data.get('exported_at', ''))[:10])}.")
    if st.button("Load it", type="primary"):
        n = status_file.load(con, data)
        st.success(f"Loaded: {n['statuses']} status changes, {n['notes']} notes, {n['claims'] + n['names']} review decisions.")
        if n["not_found"]:
            st.warning(f"{len(n['not_found'])} leads in the file are not in this copy of the tool, so they were left out: {esc(', '.join(n['not_found']))}")
