"""Run: collect, read, score, report. One run at a time, each as its own program (jobs.py)."""
from __future__ import annotations

import argparse
import re
from datetime import datetime, timezone

import streamlit as st

from .. import commands
from ..config import resolve
from ..pipeline import select_sources
from ..safe import esc
from . import common, jobs, keys, prefs

ENDED = {"done": ":material/check_circle: Finished", "failed": ":material/error: Did not work", "stopped": ":material/stop_circle: Stopped by you",
         "broken off": ":material/heart_broken: Broke off", "starting": ":material/hourglass_top: Starting", "running": ":material/hourglass_top: Running"}


def render(con, cfg):
    st.title("Run")
    st.caption("Runs go one at a time. You can close the browser: a run goes on and you find the result here later.")
    active = jobs.current()
    if active:
        progress(active["id"])
    else:
        last = next(iter(jobs.history(1)), None)
        if last:
            result(last)
    busy = bool(active)
    key, p = keys.status(), prefs.load(cfg)
    collect(cfg, busy)
    read(con, cfg, busy, key, p)
    score(busy)
    reports(cfg, busy, p)
    final(con, busy, key, p)
    earlier()


def go(kind, options=None):
    try:
        jobs.start(kind, options)
    except jobs.Busy as e:
        st.warning(esc(e))
        return
    except OSError as e:
        st.error(f"The run could not be started: {esc(e)}")
        return
    st.rerun()


# ---------------------------------------------------------------- the running job
def _elapsed(job) -> str:
    end = datetime.fromisoformat(job["finished_at"]) if job.get("finished_at") else datetime.now(timezone.utc)
    s = max(0, int((end - datetime.fromisoformat(job["started_at"])).total_seconds()))
    return f"{s // 60} min {s % 60} s" if s >= 60 else f"{s} s"


@st.fragment(run_every=2)
def progress(job_id):
    job = jobs.get(job_id)
    if job.get("status") not in ("starting", "running"):
        st.rerun()                               # the whole page, so that the buttons come back
    with st.container(border=True):
        st.markdown(f"{ENDED[job['status']]}: **{esc(job['label'])}**, {_elapsed(job)}")
        log = jobs.log_text(job_id, 20_000)
        if job["kind"] == "collect":
            total = expected_sources(job)
            names = re.findall(r"^\[([^\]]+)\] collecting", log, flags=re.M)
            done = len(set(re.findall(r"^\[([^\]]+)\] \d+ new", log, flags=re.M)))
            if total and names:
                st.progress(min(done / total, 1.0), f"Source {min(done + 1, total)} of {total}: {esc(names[-1])}")
        st.code("\n".join(log.splitlines()[-12:]) or "Waiting for the first line...", language=None)
        if job["status"] == "running" and st.button("Stop this run", icon=":material/stop:", help="What it has saved so far stays saved."):
            jobs.stop(job_id)
            st.rerun()


def expected_sources(job) -> int:
    from ..config import load_config

    pack = (job.get("options") or {}).get("pack")
    return sum(s.get("enabled", True) for s in select_sources(load_config(), mode="pack" if pack else "global", pack=pack))


def result(job):
    with st.container(border=True):
        st.markdown(f"Last run: **{esc(job['label'])}**. {ENDED.get(job['status'], esc(job['status']))} after {_elapsed(job)}."
                    if job.get("finished_at") else f"Last run: **{esc(job['label'])}**. {ENDED.get(job['status'], esc(job['status']))}.")
        s = job.get("stats") or {}
        facts = [f"New or changed documents: {s['new_documents']}" if job["kind"] == "collect" and "new_documents" in s else "",
                 f"Documents read: {s['processed']}" if job["kind"].startswith("read") and "processed" in s else "",
                 f"Cost: USD {s['cost_usd']:.4f}" if job["kind"] in ("read_ai", "final_run") and "cost_usd" in s else ""]
        if any(facts):
            st.markdown(" · ".join(f for f in facts if f))
        if job["status"] == "broken off":
            st.warning("The program ended before it was done, for example because the computer was switched off. What it had saved is still there. Start it again.")
        elif job["status"] == "failed":
            st.error(esc(job.get("message") or "The log says what went wrong."))
        if job.get("stopped_reason"):
            st.info(f"Note from the run: {esc(job['stopped_reason'])}")
        if job["kind"] == "collect" and job["status"] == "done":
            st.markdown("**Next:** step 2 below reads the documents.")
        with st.expander("Show the log", expanded=job["status"] == "failed"):
            st.code(jobs.log_text(job["id"]) or "The log is empty.", language=None)


# ---------------------------------------------------------------- the steps
def collect(cfg, busy):
    st.subheader("1. Collect new documents")
    st.markdown("Visits the official registers, tender bulletins and news pages. **Free.** It can take many minutes, because the tool waits at least "
                f"{cfg['http']['min_seconds_between_requests_per_host']} seconds between two requests to the same site.")
    packs = {p["slug"]: f"{p['name']} only" for p in cfg["packs"].values()}
    where = st.selectbox("Which sources", [*packs, ""], format_func=lambda k: packs.get(k, "Every source worldwide"))
    if st.button("Collect new documents", type="primary", disabled=busy):
        go("collect", {"pack": where} if where else {})


def unread(con) -> int:
    return con.execute("SELECT COUNT(*) FROM documents WHERE prefilter_pass=1 AND COALESCE(read_status,'') NOT IN ('read by AI','AI could not read it, needs a person')").fetchone()[0]


def read(con, cfg, busy, key, p):
    st.subheader("2. Read the documents")
    n = unread(con)
    if not n:
        st.info("No document is waiting to be read. Do step 1 first." if not con.execute("SELECT 1 FROM documents LIMIT 1").fetchone()
                else "No document is waiting to be read.")
    else:
        st.markdown(f"Documents that wait: **{n}**")
    if not key["set"]:
        st.markdown("There is no API key, so AI reading is off. You can add one on the Settings page. Without it, simple rules read the English documents. "
                    "They miss most facts, and they do not read Polish.")
        if st.button("Open Settings"):
            common.goto("settings_page")
        if st.button("Read English documents with simple rules (free)", disabled=busy or not n):
            go("read_rules")
        return
    limit = st.number_input("How many documents at most (0 means all)", 0, 100_000, 5, help="Start with 5 and look at the result before you read all of them.")
    if st.button("Estimate the cost (free)", type="primary", disabled=busy or not n):
        go("estimate", {"limit": int(limit), "cap": p["scan_cap"]})
    paid_step("estimate", "read_ai", p["scan_cap"], busy, "Read with AI", {"limit": int(limit)})


def paid_step(estimate_kind, run_kind, cap, busy, verb, options):
    """Shown only after a fresh estimate for the same choice. Needs a tick beside the amount and the cap."""
    e = jobs.last_estimate(estimate_kind)
    cost = ((e or {}).get("stats") or {}).get("est_cost_usd")
    if cost is None:
        return
    if (e["options"].get("limit") or 0) != options.get("limit", 0):
        st.caption("The number of documents has changed. Estimate the cost again.")
        return
    if cost == 0:
        st.info("The estimate found nothing left to pay for.")
        return
    with st.container(border=True):
        st.markdown(f"**Likely cost: USD {cost:.2f}**" + (" (less than one cent)" if cost < 0.005 else "") + f"  \n**Most it can spend: USD {cap:.2f}**, your cap from the Settings page")
        st.caption("The likely cost is an estimate from the length of the texts. Before each call the run checks that it stays under the cap, and stops if it would not."
                   + (" The estimate is above your cap, so the run will probably stop early. The next run goes on from there." if cost > cap else ""))
        yes = st.checkbox(f"I agree to spend up to USD {cap:.2f}", key=f"agree_{run_kind}_{e['id']}_{cap}", disabled=busy)
        if st.button(f"{verb}, spend up to USD {cap:.2f}", key=f"pay_{run_kind}", disabled=busy or not yes or cap <= 0):
            go(run_kind, {**options, "cap": cap})


def score(busy):
    st.subheader("3. Score")
    st.markdown("Loads the checked files again, scores every lead and stores the ranking, so that 'What changed' can show moves. **Free**, a few seconds.")
    if st.button("Score and store the ranking", disabled=busy):
        go("score")


# ---------------------------------------------------------------- reports
REPORTS = {"brief": "Country briefing (PDF and Word)", "top10": "Global top 10 (PDF and Word)", "digest": "Weekly digest", "email": "Email version"}


def available() -> dict[str, argparse.ArgumentParser]:
    """The report commands that exist right now. A command that cannot be loaded is left out."""
    sub = argparse.ArgumentParser(prog="cmm").add_subparsers(dest="cmd")
    commands.register_all(sub)
    return {k: sub.choices[k] for k in REPORTS if k in sub.choices}


def reports(cfg, busy, p):
    st.subheader("4. Make a report")
    have = available()
    if not have:
        st.info("The report commands are not available in this copy of the tool.")
    st.caption(f"The draft mark is **{'on' if p['draft'] else 'off'}**. You can change it on the Settings page.")
    for name, parser in have.items():
        if st.button(REPORTS[name], key=f"report_{name}", disabled=busy):
            args = [name] + (["--no-draft"] if not p["draft"] and "--no-draft" in parser._option_string_actions else [])
            go("report", {"args": args, "label": REPORTS[name]})
    folders = {resolve(p) for p in (cfg["briefing"].get("reports_dir"), cfg["paths"]["output_dir"]) if p}
    files = sorted((f for d in folders for f in d.glob("*") if f.suffix.lower() in (".pdf", ".docx", ".html", ".md", ".txt", ".eml")),
                   key=lambda f: f.stat().st_mtime, reverse=True)[:12]
    if files:
        with st.expander(f"Reports on this computer ({len(files)} newest)"):
            st.caption(f"The country briefing, digest and email go to the folder {esc(cfg['briefing'].get('reports_dir', ''))}, which git ignores. The global top 10 goes to "
                       f"{esc(cfg['paths']['output_dir'])}, which is part of the public repository.")
            for f in files:
                made = datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
                st.download_button(f"{esc(f.name)}, {made}", f.read_bytes(), file_name=f.name, key=f"file_{f.parent.name}_{f.name}", icon=":material/download:", on_click="ignore")


# ---------------------------------------------------------------- final check
def final(con, busy, key, p):
    st.subheader("5. Final check (optional)")
    st.markdown("The strongest AI model argues against the top leads. It can lower a score, never raise it, and it cannot add facts.")
    if not key["set"]:
        st.caption("This needs an API key. See Settings.")
        return
    if st.button("Estimate the cost of the final check (free)", disabled=busy):
        go("final_estimate", {"cap": p["final_cap"]})
    paid_step("final_estimate", "final_run", p["final_cap"], busy, "Run the final check", {})


def earlier():
    old = jobs.history(12)[1:]
    if old:
        with st.expander("Earlier runs"):
            for j in old:
                st.markdown(f"- {esc(j['started_at'][:16].replace('T', ' '))} UTC: {esc(j['label'])}. {ENDED.get(j['status'], esc(j['status']))}")
