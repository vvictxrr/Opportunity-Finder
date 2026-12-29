"""One lead in full: why it fits, the score, the evidence, what is not known, and your own work on it."""
from __future__ import annotations

import streamlit as st

from .. import final_check, store
from ..safe import esc, link
from ..scoring_links import OTHER, OWN, PROJECT, related, words_for
from . import common, prefs
from .common import AGAINST, HELD, STATE_WORDS, business_label, score_words

# Never let "not checked" look like a pass.
GATES = {"pass": ":material/check: Passed", "cap": ":material/vertical_align_top: Score capped", "stop": ":material/block: Stopped",
         "hold": ":material/pause_circle: On hold", "not_checked": ":material/help: Not checked yet"}


def render(con, cfg):
    if common.first_steps(con):
        return
    rows = {r["id"]: r for r in common.rows(con, cfg)}
    ids = list(rows)
    asked = st.query_params.get("id")
    if asked in rows and st.session_state.get("lead_from_address") != asked:
        st.session_state["lead"] = st.session_state["lead_from_address"] = asked
    pick = st.selectbox("Lead", ids, format_func=lambda i: (f"{rows[i]['score'].rank}. " if rows[i]["score"].rank else "Not recommended: ") + rows[i]["opp"]["title"],
                        key="lead")
    if asked != pick:
        st.session_state["lead_from_address"] = pick
        st.query_params["id"] = pick
    show(con, cfg, rows[pick])


def show(con, cfg, r):
    s, o, d = r["score"], r["opp"], r["details"]
    st.title(esc(o["title"]))
    company = esc(r["entity"].get("legal_name") or "No company named")
    ids = [f"KRS {r['entity']['krs']}"] if r["entity"].get("krs") else []
    if r["listing"]:
        ids.append(f"{r['listing']['exchange']}: {r['listing']['ticker']}".strip(": "))
    st.markdown(f"{company}{' (' + esc(', '.join(ids)) + ')' if ids else ''} · {esc(r['type'])} · {esc(', '.join(r['commodities']))} · {esc(r['region'])}")
    common.trial_banner(cfg, "detail")
    st.markdown(f"{STATE_WORDS[r['state']]}" + (f" · Rank **{s.rank}**" + (f", between {s.rank_low} and {s.rank_high} if the weights move by 25%" if s.rank_low != s.rank_high else
                                                                                       ", also if the weights move by 25%") if s.rank else ""))
    if r["state"] == AGAINST and o["not_recommended"]:
        st.error(f"Why we advise against it: {esc(o['not_recommended'])}")
    elif r["state"] == common.ASIDE:
        st.info(f"You set this lead aside. Its status is {esc(r['status'])}. You can change it below.")
    elif s.held_because:
        st.warning("**Check this first:**\n" + "\n".join(f"- {esc(x)}" for x in s.held_because))
    common.score_bar(s.low, s.high)
    st.markdown(f"Score **{score_words(s.low, s.high)}** of 100, best for **{esc(business_label(cfg, s.best_business))}**. The solid part is supported "
                "by evidence. The striped part depends on what is not known yet.")

    main, side = st.columns([3, 2], gap="large")
    with main:
        st.subheader("Why it fits")
        st.markdown(esc(s.why_it_fits) or "No accepted evidence says why yet.")
        if o["first_question"]:
            st.markdown(f"**First question to ask:** {esc(o['first_question'])}")
        if d.get("next_step"):
            st.markdown(f"**Next step:** {esc(d['next_step'])}")
        for title, items in (("Questions to ask", d.get("questions")), ("Risks", d.get("risks")),
                             ("What we do not know", list(dict.fromkeys([*(d.get("unknowns") or []), *s.unknowns])))):
            if items:
                st.subheader(title)
                common.bullets(items)
        if s.flags:
            st.subheader("Points for a person to look at")
            common.bullets(s.flags)
    with side:
        work(con, cfg, r)
    breakdown(cfg, s, r["opp"])
    verdict = final_check.latest(con, o["id"], cfg)
    if verdict:
        st.subheader("Final check by AI")
        st.markdown(f"Verdict: **{esc(verdict['verdict'])}**, {esc(verdict['created_at'][:10])}, {esc(verdict['model'])}."
                    + ("" if verdict["up_to_date"] else " The evidence has changed since, so the verdict has no effect."))
        common.bullets(p["text"] for p in verdict["problems"])
    evidence(con, r)
    history(con, s, o)


def breakdown(cfg, s, opp):
    st.subheader("Score for each business")
    order = sorted(s.businesses, key=lambda b: (b.business != s.best_business, b.business not in opp["businesses"]))
    for tab, b in zip(st.tabs([f"{business_label(cfg, b.business)}: {score_words(b.low, b.high)}" for b in order]), order):
        with tab:
            st.markdown(f"What to do: **{esc(b.band)}**")
            for c in b.criteria:
                st.markdown(f"**{esc(c.label)}**: {score_words(c.low, c.high)} of {common.points(c.weight)}")
                common.score_bar(c.low, c.high, c.weight)
                st.caption(esc(c.reason))
            st.markdown("**Checks that can hold back or cap the score**")
            for g in b.gates:
                cap = f" at {common.points(g.cap)}" if g.outcome == "cap" and g.cap is not None else ""
                st.markdown(f"- {GATES.get(g.outcome, esc(g.outcome))}{cap}: **{esc(g.label)}**. {esc(g.reason)}")


def evidence(con, r):
    s, o = r["score"], r["opp"]
    links = related(con, o["entity_id"])
    refs, used = set(o["evidence_refs"] or []), set(s.claim_ids)
    claims = [c for c in store.list_claims(con) if c["id"] in used or c["evidence_ref"] and c["evidence_ref"] in refs or c["entity_id"] == o["entity_id"]]
    order = list(common.LEVELS)
    claims.sort(key=lambda c: (c["id"] not in used, order.index(c["evidence_level"]), c["id"]))
    own, linked, other = [], [], []
    for c in claims:
        role, words = links.get(c["entity_id"], (OTHER, ""))
        e = store.get_entity(con, c["entity_id"]) or {}
        name = e.get("legal_name") or c["name_as_written"] or "a company that is not named"
        if role == OWN:
            own.append((c, ""))
        else:
            about = name if e.get("kind") == "other" else f"{name} ({words_for(words)})"
            (linked if role != OTHER else other).append((c, about))
    st.subheader(f"Evidence ({len(claims)})")
    if not claims:
        st.info("No accepted evidence yet. Look at the Review page: facts may be waiting there.")
    for title, items, why in (("About this company", own, ""),
                              ("About linked companies", linked, "These facts are about a parent, a subsidiary, a partner or the operator, not about the company itself."),
                              ("About the market and other companies", other, "Background. These companies are not linked to this one.")):
        if items:
            st.markdown(f"##### {title}")
            if why:
                st.caption(why)
            for c, about in items:
                with st.container(border=True):
                    common.fact(c, about)
    if s.linked_facts:
        with st.expander(f"How linked facts were used in the score ({len(s.linked_facts)})"):
            common.bullets(s.linked_facts)
    if r["entity"].get("source_url"):
        st.caption(f"Company identity: {link('register entry or source', r['entity']['source_url'])}, checked {esc(r['entity'].get('checked_at') or 'on an unknown date')}.")


def work(con, cfg, r):
    """Status with a reason, and notes."""
    o = r["opp"]
    with st.container(border=True):
        st.subheader("Your work on this lead")
        st.markdown(f"Status now: **{esc(o['pipeline_status'])}**")
        with st.form(f"status_{o['id']}", border=False):
            new = st.selectbox("Change status to", store.PIPELINE_STATUSES, index=store.PIPELINE_STATUSES.index(o["pipeline_status"]))
            causes = cfg["rubric"]["rejection_reasons"]
            why = st.multiselect("Main reasons, if you park or reject it", list(causes), format_func=lambda k: causes[k]["label"],
                                 help="After a rejection, other weak leads with the same problem are marked.")
            text = st.text_input("Reason in your own words", max_chars=500)
            if st.form_submit_button("Save status"):
                reason = "; ".join([*(_cause(causes[k]) for k in why), *([text.strip()] if text.strip() else [])])
                if new == o["pipeline_status"]:
                    st.info("The status is the same as before, so nothing was saved.")
                elif new in ("Rejected", "Parked") and not reason:
                    st.error("Please give a reason, so that you still know it in three months.")
                else:
                    store.set_pipeline_status(con, o["id"], new, changed_by=prefs.reviewer(cfg), reason=reason)
                    st.rerun()
        with st.form(f"note_{o['id']}", border=False, clear_on_submit=True):
            note = st.text_area("Add a note", max_chars=5000, height=90)
            if st.form_submit_button("Save note"):
                if note.strip():
                    store.add_note(con, o["id"], note, author=prefs.reviewer(cfg))
                    st.rerun()
                st.error("The note is empty.")
        for n in sorted(store.list_notes(con, o["id"]), key=lambda n: n["at"], reverse=True):
            st.markdown(f"{esc(n['text'])}")
            st.caption(f"{esc(n['at'][:10])}, {esc(n['author'])}")
        st.caption("Status and notes are only on this computer. Save a copy on the Settings page now and then.")


def _cause(c: dict) -> str:
    """The label, with one of the words that the scoring looks for."""
    return c["label"] if set(c["label"].lower().split()) & set(c["words"]) else f"{c['label']} ({c['words'][0]})"


def history(con, s, o):
    st.subheader("History")
    lines = [f"{h['at'][:10]}: " + (f"{h['old_status']} to {h['new_status']}" if h["old_status"] else "lead created")
             + (f", by {h['changed_by']}" if h["changed_by"] and h["old_status"] else "") + (f". Reason: {h['reason']}" if h["reason"] and h["old_status"] else "")
             for h in sorted(store.status_history(con, o["id"]), key=lambda h: h["at"], reverse=True)]
    common.bullets(lines)
    if s.history:
        st.markdown("**Older signals, shown but no longer scored**")
        common.bullets(s.history)
