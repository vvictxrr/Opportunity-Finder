"""Names and facts that wait for a person. Nothing leaves a queue on its own."""
from __future__ import annotations

import streamlit as st

from .. import store
from ..entities import split_legal_form
from ..safe import esc, link
from . import common, prefs

PER_PAGE = 10


def render(con, cfg):
    st.title("Review")
    names, claims = store.pending_matches(con), store.list_claims(con, status="review")
    st.markdown("The tool puts things here when it is not sure. They are not scored and not printed until you decide. Decisions are saved at once, "
                "with your name and the time.")
    if not names and not claims:
        st.success("Nothing is waiting for you.")
        st.caption("New names and facts appear here after documents have been read. To read documents, go to the Run page.")
        return
    a, b = st.tabs([f"Names ({len(names)})", f"Facts ({len(claims)})"])
    with a:
        for m in page(names, "names", "No names are waiting."):
            name_card(con, cfg, m)
    with b:
        for c in page(claims, "facts", "No facts are waiting."):
            claim_card(con, cfg, c)


def page(items, key, empty):
    if not items:
        st.info(empty)
        return []
    pages = (len(items) - 1) // PER_PAGE + 1
    n = 1
    if pages > 1:
        if st.session_state.get(f"page_{key}", 1) > pages:
            st.session_state[f"page_{key}"] = pages
        n = st.number_input(f"Page (1 to {pages})", 1, pages, key=f"page_{key}")
    return items[(n - 1) * PER_PAGE:n * PER_PAGE]


def document(con, document_id):
    return con.execute("SELECT title, url, source, published, text FROM documents WHERE id=?", (document_id,)).fetchone() if document_id else None


def around(text: str, words: str, room: int = 160) -> str:
    """The words with some text before and after."""
    at = (text or "").find(words)
    if at < 0:
        return ""
    a, b = max(0, at - room), at + len(words) + room
    return ("..." if a else "") + text[a:b] + ("..." if b < len(text) else "")


def name_card(con, cfg, m):
    with st.container(border=True):
        st.markdown(f"Is **{esc(m['name_as_written'])}** a company we know?")
        d = document(con, m["document_id"])
        if d:
            passage = around(d["text"], m["name_as_written"])
            if passage:
                st.markdown(f"> {esc(passage)}")
            st.caption(f"In: {link(d['title'] or d['url'], d['url'])}, {esc(d['published'] or 'no date')}")
        if m["reason"]:
            st.caption(f"Why it is here: {esc(m['reason'])}")
        waiting = con.execute("SELECT COUNT(*) FROM claims WHERE document_id=? AND name_as_written=? AND entity_id='' AND status<>'superseded'",
                              (m["document_id"], m["name_as_written"])).fetchone()[0]
        if waiting:
            st.caption(f"Facts that wait for this answer: {waiting}")
        options = {}
        for i in m["candidate_ids"] or []:
            e = store.get_entity(con, i)
            if e:
                numbers = ", ".join(x for x in (e["krs"] and f"KRS {e['krs']}", e["nip"] and f"NIP {e['nip']}") if x) or "no register number on file"
                options[i] = f"{e['legal_name']} ({numbers})"
        choice = st.selectbox("It is", [None, *options, "__new__"], key=f"name_{m['id']}",
                              format_func=lambda i: "Choose..." if i is None else "a different company, not in this list" if i == "__new__" else options[i])
        if st.button("Save decision", key=f"name_save_{m['id']}", disabled=choice is None):
            if choice == "__new__":
                store.decide_match(con, m["id"], "different", decided_by=prefs.reviewer(cfg))
            else:
                store.decide_match(con, m["id"], "same", entity_id=choice, decided_by=prefs.reviewer(cfg))
            st.toast("Saved.")
            st.rerun()


def claim_card(con, cfg, c):
    e = store.get_entity(con, c["entity_id"]) if c["entity_id"] else None
    with st.container(border=True):
        common.fact(c, e["legal_name"] if e else f"{c['name_as_written'] or 'unknown company'} (name not decided yet)")
        if e and c["name_as_written"] and split_legal_form(c["name_as_written"])[0].lower() != split_legal_form(e["legal_name"])[0].lower():
            st.caption(f"Written in the document as: {esc(c['name_as_written'])}")
        got = [("Value", c["value_text"]), ("Read as", f"{c['value_num']:,.10g} {c['value_currency']} {c['value_unit']}".strip() if c["value_num"] is not None else c["value_normalised"]),
               ("Material", c["commodity"]), ("Other party", c["counterparty_name"]), ("Date", c["date_text"])]
        if any(v for _, v in got):
            st.markdown(" · ".join(f"{k}: {esc(v)}" for k, v in got if v))
        if c["reasons"]:
            st.markdown("**Why it is here:**")
            common.bullets(c["reasons"])
        # A search summary can never be more than unverified.
        labels = ["unverified"] if c["evidence_level"] == "search_summary" else list(store.LABELS)
        a, b, d = st.columns([2, 1, 1], vertical_alignment="bottom")
        label = a.selectbox("If you accept it, it is", labels, index=labels.index(c["label"]) if c["label"] in labels else 0, format_func=common.LABELS.get, key=f"label_{c['id']}")
        if b.button("Accept", key=f"yes_{c['id']}", icon=":material/check:", width="stretch"):
            decide(con, cfg, c, "accepted", label)
        if d.button("Reject", key=f"no_{c['id']}", icon=":material/close:", width="stretch"):
            decide(con, cfg, c, "rejected", None)
        if not e:
            st.caption("Even if accepted, this fact counts only after its company name has been decided.")


def decide(con, cfg, c, status, label):
    store.review_claim(con, c["id"], status, reviewed_by=prefs.reviewer(cfg), label=label)
    st.toast("Accepted." if status == "accepted" else "Rejected.")
    st.rerun()
