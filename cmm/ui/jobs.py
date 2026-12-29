"""Runs started from the dashboard, one at a time, each as a program of its own.

The run does not depend on the browser or on the dashboard: both can close and
it goes on. What it did is kept in data/ui/jobs/<id>.json and <id>.log.

    start(kind, options) -> job id          raises Busy if one is running
    current() -> the running job, or None
    python -m cmm.ui.jobs <file>            carries one job out; used by start()"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ..config import ROOT, resolve
from .files import Lock, read_json, write_text
from .keys import hide

STARTING_SECONDS = 30        # how long a new program may take before it holds the lock
KEEP = 40

# kind: (what the user sees, does it change the evidence)
KINDS = {
    "collect": ("Collect new documents", True),
    "curated": ("Load the checked facts", True),
    "estimate": ("Estimate the cost of AI reading", False),
    "read_ai": ("Read documents with AI", True),
    "read_rules": ("Read English documents with simple rules", True),
    "score": ("Score and store the ranking", True),
    "final_estimate": ("Estimate the cost of the final check", False),
    "final_run": ("Final check of the top leads", True),
    "report": ("Make a report", False),
}
SNAPSHOT_AFTER = ("collect", "curated", "read_ai", "read_rules", "final_run")      # "score" stores its own


class Busy(RuntimeError):
    pass


def folder() -> Path:
    return resolve("data/ui/jobs")


def _lock() -> Lock:
    return Lock(folder() / "running.lock")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def command(kind: str, o: dict) -> list[str]:
    """The command line of a job, from a fixed list of kinds. Never holds the key."""
    limit = ["--limit", str(int(o["limit"]))] if o.get("limit") else []
    cap = ["--max-cost", f"{float(o['cap']):.2f}"] if o.get("cap") is not None else []
    if kind == "collect":
        return ["scan", "--dry-run", *(["--pack", o["pack"]] if o.get("pack") else ["--global"])]
    if kind == "report":
        return list(o["args"])
    return {"curated": ["curated"], "score": ["score"],
            "estimate": ["extract", "--dry-run", *limit, *cap],
            "read_ai": ["extract", "--method", "ai", "--yes", *limit, *cap],
            "read_rules": ["extract", "--method", "rules", *limit],
            "final_estimate": ["final-check", *cap],
            "final_run": ["final-check", "--run", "--yes", *cap]}[kind]


def start(kind: str, options: dict | None = None) -> str:
    if kind in ("read_ai", "final_run") and (options or {}).get("cap") is None:
        raise ValueError("a paid run needs a cap")
    gate = Lock(folder() / "start.lock")             # two clicks at once: one waits for the other
    if not gate.acquire(5):
        raise Busy("Another run is just starting.")
    try:
        if current():
            raise Busy("A run is already going. Wait for it, or stop it first.")
        job_id = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
        path = folder() / f"{job_id}.json"
        job = {"id": job_id, "kind": kind, "label": (options or {}).get("label") or KINDS[kind][0], "options": options or {}, "command": command(kind, options or {}),
               "status": "starting", "started_at": now()}
        write_text(path, json.dumps(job, ensure_ascii=False))
        # Its own hidden console on Windows, its own session elsewhere: closing the dashboard does not end it.
        own = {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        with open(folder() / f"{job_id}.log", "ab") as log:
            try:
                subprocess.Popen([sys.executable, "-u", "-m", "cmm.ui.jobs", str(path)], cwd=ROOT, stdin=subprocess.DEVNULL,
                                 stdout=log, stderr=subprocess.STDOUT, env={**os.environ, "PYTHONUTF8": "1"}, **own)
            except OSError as e:
                write_text(path, json.dumps({**job, "status": "failed", "finished_at": now(), "message": f"It could not be started: {e}"}))
                raise
        _tidy()
        return job_id
    finally:
        gate.release()


def _tidy() -> None:
    for old in sorted(folder().glob("*.json"))[:-KEEP]:
        for f in (old, old.with_suffix(".log")):
            try:
                f.unlink(missing_ok=True)
            except OSError:
                pass


def get(job_id: str) -> dict:
    """The job, with its true status: a run whose program has gone is 'broken off'."""
    job = read_json(folder() / f"{Path(job_id).name}.json")
    if job.get("status") == "starting":
        age = datetime.now(timezone.utc) - datetime.fromisoformat(job["started_at"])
        if age > timedelta(seconds=STARTING_SECONDS) and not _lock().is_held():
            job = {**job, "status": "broken off"}
    elif job.get("status") == "running" and not _lock().is_held():
        job = read_json(folder() / f"{Path(job_id).name}.json")          # it may have ended while we looked
        if job.get("status") == "running":
            job = {**job, "status": "broken off"}
    return job


def history(n: int = 15) -> list[dict]:
    """Newest first."""
    return [j for j in (get(p.stem) for p in sorted(folder().glob("*.json"), reverse=True)[:n]) if j]


def current() -> dict | None:
    return next((j for j in history(3) if j["status"] in ("starting", "running")), None)


def log_text(job_id: str, max_chars: int = 200_000) -> str:
    try:
        with open(folder() / f"{Path(job_id).name}.log", "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - max_chars))
            return hide(f.read().decode("utf-8", errors="replace"))
    except OSError:
        return ""


def stop(job_id: str) -> None:
    """End the running program. Everything it has saved stays saved."""
    job = get(job_id)
    if job.get("status") != "running" or not job.get("pid"):
        return
    try:
        os.kill(job["pid"], signal.SIGTERM)
    except OSError:
        return
    for _ in range(50):
        if not _lock().is_held():
            break
        time.sleep(0.1)
    after = read_json(folder() / f"{job['id']}.json")
    if after.get("status") == "running":
        write_text(folder() / f"{job['id']}.json", json.dumps({**after, "status": "stopped", "finished_at": now()}, ensure_ascii=False))


def last_estimate(kind: str) -> dict | None:
    """The newest finished estimate, if nothing has changed the evidence since."""
    for j in history(KEEP):
        if j["kind"] == kind and j["status"] == "done":
            return j
        if KINDS.get(j["kind"], ("", True))[1]:
            return None
    return None


# ---------------------------------------------------------------- the program that carries a job out
class _HidesKey:
    """Everything a run prints goes through here, so that a key can never reach the log."""

    encoding = "utf-8"

    def __init__(self, stream):
        self.stream, self.rest = stream, ""

    def write(self, text: str) -> int:
        *lines, self.rest = (self.rest + text).split("\n")
        for line in lines:
            self.stream.write(hide(line) + "\n")
        self.stream.flush()
        return len(text)

    def flush(self) -> None:
        self.stream.flush()

    def close_line(self) -> None:
        if self.rest:
            self.write("\n")


def carry_out(path: Path) -> int:
    from .. import config

    job = read_json(path)
    if not job:
        return 2
    if not _lock_and_mark(path, job):
        return 3
    config.api_key()                         # known from here on, so that it can be hidden
    out = sys.stdout, sys.stderr
    sys.stdout = sys.stderr = printer = _HidesKey(sys.__stdout__)
    code, message, found = 1, "", {}
    try:
        code, message, found = _work(job)
    except KeyboardInterrupt:
        message = "It was interrupted."
    except Exception as e:                   # whatever happens, the page must be able to say so
        traceback.print_exc()
        message = hide(f"It stopped because of an unexpected problem: {e}")[:500]
    finally:
        printer.close_line()
        sys.stdout, sys.stderr = out
        done = {**job, **found, "status": "done" if code == 0 else "failed", "finished_at": now(), "message": message}
        write_text(path, json.dumps(done, ensure_ascii=False))
    return code


_HELD: list[Lock] = []


def _lock_and_mark(path: Path, job: dict) -> bool:
    lock = Lock(path.parent / "running.lock")
    if not lock.acquire(5):                  # the page may be looking at the lock this very moment
        write_text(path, json.dumps({**job, "status": "failed", "finished_at": now(), "message": "Another run was already going."}))
        return False
    _HELD.append(lock)                       # held until this program ends
    job.update(status="running", pid=os.getpid())
    write_text(path, json.dumps(job, ensure_ascii=False))
    return True


def _work(job: dict) -> tuple[int, str, dict]:
    """(exit code, message, facts to keep: the run's own statistics)."""
    from .. import db
    from ..config import load_config
    from ..pipeline import main

    con = db.connect()
    before = con.execute("SELECT COALESCE(MAX(id),0) FROM runs").fetchone()[0]
    try:
        code = main(job["command"]) or 0
        message = "" if code == 0 else "The run reported a problem. The log says what."
    except SystemExit as e:
        code, message = (e.code if isinstance(e.code, int) else 1), "" if isinstance(e.code, int) else str(e.code)
    found = {}
    row = con.execute("SELECT id, notes, stopped_reason FROM runs WHERE id>? ORDER BY id DESC LIMIT 1", (before,)).fetchone()
    if row:
        stats = json.loads(row["notes"] or "{}")
        found = {"run_id": row["id"], "stopped_reason": row["stopped_reason"] or "",
                 "stats": {k: stats[k] for k in ("est_cost_usd", "cost_usd", "new_documents", "prefilter_pass", "processed", "cache_hits",
                                                 "would_send", "method") if k in stats}}
    if code == 0 and job["kind"] in SNAPSHOT_AFTER:
        from . import snapshots

        if snapshots.save(con, load_config(), KINDS[job["kind"]][0]):
            print("The ranking was stored.")
    con.close()
    return code, message, found


if __name__ == "__main__":
    sys.exit(carry_out(Path(sys.argv[1])))
