"""The parts behind the dashboard: runs, key, settings, saved copy, ranking history, start.bat."""
import json
import os
import re
import shutil
import sys
import time

import pytest

from cmm import config, db, store
from cmm.config import ROOT, load_config
from cmm.ui import jobs, keys, launcher, prefs, snapshots, status_file
from cmm.ui.files import Lock, read_json, write_text

FAKE_KEY = "sk-ant-api03-" + "FAKEfake0123456789" * 3 + "-WXYZ"


@pytest.fixture
def home(monkeypatch, tmp_path):
    """Everything the dashboard writes goes to a temporary folder."""
    monkeypatch.setattr(jobs, "folder", lambda: tmp_path / "jobs")
    monkeypatch.setattr(prefs, "path", lambda: tmp_path / "settings.json")
    monkeypatch.setattr(keys, "env_file", lambda: tmp_path / ".env")
    monkeypatch.setenv(keys.NAME, "")
    return tmp_path


@pytest.fixture(scope="module")
def filled(tmp_path_factory):
    from cmm import curated

    path = tmp_path_factory.mktemp("ui") / "filled.sqlite"
    con = db.connect(str(path))
    curated.sync_curated(con, load_config())
    con.close()
    return path


@pytest.fixture
def con(filled, tmp_path):
    shutil.copy(filled, tmp_path / "t.sqlite")
    c = db.connect(str(tmp_path / "t.sqlite"))
    yield c
    c.close()


def put(home, job_id="20260101-000000-000001", **job):
    path = home / "jobs" / f"{job_id}.json"
    write_text(path, json.dumps({"id": job_id, "kind": "score", "label": "x", "options": {}, "command": ["score"], "status": "starting",
                                 "started_at": jobs.now(), **job}))
    return path


# ---------------------------------------------------------------- runs
def test_a_paid_run_needs_a_cap(home):
    for kind in ("read_ai", "final_run"):
        with pytest.raises(ValueError):
            jobs.start(kind, {})
    assert jobs.command("read_ai", {"cap": 1.5, "limit": 5}) == ["extract", "--method", "ai", "--yes", "--limit", "5", "--max-cost", "1.50"]
    assert "--dry-run" in jobs.command("estimate", {"cap": 5}) and "--run" not in jobs.command("final_estimate", {"cap": 5})


def test_collecting_never_reads_with_ai():
    assert "--dry-run" in jobs.command("collect", {"pack": "poland"}) and "--dry-run" in jobs.command("collect", {})


def test_only_one_run_at_a_time(home):
    lock = Lock(home / "jobs" / "running.lock")
    assert lock.acquire()
    put(home, status="running", pid=os.getpid())
    with pytest.raises(jobs.Busy):
        jobs.start("score")
    second = put(home, "20260101-000000-000002")
    assert not Lock(home / "jobs" / "running.lock").acquire()
    lock.release()
    assert second.exists()


def test_a_run_whose_program_is_gone_is_broken_off(home):
    put(home, status="running", pid=1)
    assert jobs.get("20260101-000000-000001")["status"] == "broken off" and jobs.current() is None
    put(home, "20260101-000000-000003", started_at="2026-01-01T00:00:00+00:00")
    assert jobs.get("20260101-000000-000003")["status"] == "broken off"


def test_a_run_keeps_its_result_and_hides_the_key(home, monkeypatch, capsys):
    from cmm import pipeline

    monkeypatch.setenv(keys.NAME, FAKE_KEY)
    connect = db.connect
    monkeypatch.setattr(db, "connect", lambda path=None: connect(str(home / "j.sqlite")))

    def boom(argv):
        print("half a line with", FAKE_KEY[:20], end="")
        print(FAKE_KEY[20:], "and another", "sk-ant-other-key-123")
        raise RuntimeError(f"refused: {FAKE_KEY}")
    monkeypatch.setattr(pipeline, "main", boom)
    path = put(home)
    out = sys.__stdout__
    monkeypatch.setattr(sys, "__stdout__", sys.stdout)
    try:
        assert jobs.carry_out(path) == 1
    finally:
        monkeypatch.setattr(sys, "__stdout__", out)
        while jobs._HELD:
            jobs._HELD.pop().release()
    said = capsys.readouterr().out
    assert "[key hidden]" in said and "FAKEfake" not in said and "sk-ant-other" not in said
    job = path.read_text(encoding="utf-8")
    assert json.loads(job)["status"] == "failed" and "FAKEfake" not in job


def test_the_estimate_is_forgotten_when_the_evidence_changes(home):
    put(home, "20260101-000000-000001", kind="estimate", status="done", stats={"est_cost_usd": 0.5})
    assert jobs.last_estimate("estimate")["stats"]["est_cost_usd"] == 0.5
    put(home, "20260101-000000-000002", kind="report", status="done")
    assert jobs.last_estimate("estimate")
    put(home, "20260101-000000-000003", kind="collect", status="done")
    assert jobs.last_estimate("estimate") is None


def test_a_real_run_in_its_own_program(home, monkeypatch, tmp_path):
    """In a copy of the tool, so that the real database is not touched."""
    copy = tmp_path / "Mój folder (test)"
    for part in ("cmm", "config"):
        shutil.copytree(ROOT / part, copy / part, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(ROOT / "config.yaml", copy)
    for part in ("data", "research"):
        shutil.copytree(ROOT / part, copy / part, ignore=shutil.ignore_patterns("*.sqlite*", "ui", "cache", "samples", "eval"))
    monkeypatch.setattr(jobs, "ROOT", copy)
    monkeypatch.setattr(jobs, "folder", lambda: copy / "data" / "ui" / "jobs")
    job_id = jobs.start("curated")
    end = time.monotonic() + 90
    while jobs.get(job_id)["status"] in ("starting", "running") and time.monotonic() < end:
        time.sleep(0.2)
    assert jobs.get(job_id)["status"] == "done", jobs.log_text(job_id)
    c = db.connect(str(copy / "data" / "cmm.sqlite"))
    assert c.execute("SELECT COUNT(*) FROM ranking_snapshots").fetchone()[0] == 1
    c.close()


# ---------------------------------------------------------------- key and settings
def test_the_key_is_saved_and_never_shown(home, monkeypatch):
    write_text(home / ".env", "OTHER=1\nANTHROPIC_API_KEY=old\n")
    keys.save(f"  {FAKE_KEY}\n")
    text = (home / ".env").read_text(encoding="utf-8")
    assert text == f"OTHER=1\nANTHROPIC_API_KEY={FAKE_KEY}\n"
    monkeypatch.setattr(config, "api_key", lambda: os.environ.get(keys.NAME))
    assert keys.status() == {"set": True, "ending": "WXYZ", "from_file": True}
    keys.remove()
    assert (home / ".env").read_text(encoding="utf-8") == "OTHER=1\n" and not keys.status()["set"]


@pytest.mark.parametrize("bad", ["", "hello", "sk-ant-short", FAKE_KEY + "\nEVIL=1", FAKE_KEY + "#x", "sk-other-" + "a" * 50])
def test_a_wrong_key_is_refused_without_repeating_it(home, bad):
    said = keys.problem(bad)
    assert said and (not bad or bad not in said)
    with pytest.raises(ValueError):
        keys.save(bad)
    assert not (home / ".env").exists()


def test_git_ignores_what_the_dashboard_writes():
    lines = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert {".env", "data/ui/", ".venv/", "private_reports/"} <= {x.strip().lstrip("/") for x in lines}


def test_wrong_settings_fall_back(home):
    cfg = load_config()
    standard = prefs.load(cfg)
    write_text(home / "settings.json", '{"scan_cap": NaN, "final_cap": -1, "draft": "no", "name": 5}')
    assert prefs.load(cfg) == standard and prefs.reviewer(cfg) == "dashboard user"
    prefs.save(cfg, scan_cap=2.5, draft=False, name="Żaneta")
    assert prefs.load(cfg)["scan_cap"] == 2.5 and prefs.load(cfg)["draft"] is False and prefs.reviewer(cfg) == "Żaneta"
    write_text(home / "settings.json", "{half")
    assert prefs.load(cfg) == standard and read_json(home / "nothing.json") == {}


# ---------------------------------------------------------------- saved copy of the user's work
def test_saved_work_comes_back_once(con, filled, tmp_path):
    lead = store.list_opportunities(con)[0]["id"]
    store.set_pipeline_status(con, lead, "Parked", changed_by="me", reason="zażółć")
    store.add_note(con, lead, "Ask again in March", author="me")
    claim = next(c for c in store.list_claims(con) if c["evidence_level"] != "search_summary")
    store.review_claim(con, claim["id"], "rejected", reviewed_by="me")
    raw = status_file.export(con).encode("utf-8")
    shutil.copy(filled, tmp_path / "other.sqlite")
    other = db.connect(str(tmp_path / "other.sqlite"))
    first, again = (status_file.load(other, status_file.read(raw)) for _ in range(2))
    assert (first["statuses"], first["notes"], first["claims"]) == (1, 1, 1)
    assert (again["statuses"], again["notes"], again["claims"]) == (0, 0, 0)
    assert store.get_opportunity(other, lead)["pipeline_status"] == "Parked" and store.list_notes(other, lead)[0]["text"] == "Ask again in March"
    store.set_pipeline_status(other, lead, "Contacted", changed_by="me", reason="")
    other.execute("UPDATE opportunity_status_history SET at='2999-01-01T00:00:00+00:00' WHERE new_status='Contacted'")
    status_file.load(other, status_file.read(raw))
    assert store.get_opportunity(other, lead)["pipeline_status"] == "Contacted"        # the newer change wins
    other.close()


@pytest.mark.parametrize("raw", [b"\xff\xfe", b"[]", b"{}", b'{"format":"opportunity-finder-user-data","version":9}',
                                 b'{"format":"opportunity-finder-user-data","version":1}',
                                 b'{"format":"opportunity-finder-user-data","version":1,"claims":[],"names":[],"opportunities":[{"id":"x","status":"Gone"}]}'])
def test_a_wrong_file_is_refused(raw):
    with pytest.raises(ValueError):
        status_file.read(raw)


# ---------------------------------------------------------------- what changed
def test_rank_moves_between_two_runs(con):
    cfg = load_config()
    a, _ = snapshots.save(con, cfg, "one"), snapshots.save(con, cfg, "two")
    assert snapshots.rank_moves(con, "2000")["moves"] == []
    con.execute("UPDATE ranking_snapshot_rows SET rank=9 WHERE snapshot_id=? AND rank=1", (a,))
    moves = snapshots.rank_moves(con, "2000")["moves"]
    assert len(moves) == 1 and moves[0]["old"]["rank"] == 9 and moves[0]["new"]["rank"] == 1


def test_the_first_load_is_not_news(con):
    x = snapshots.changes(con, 7)
    assert x["claims"] == [] and x["starting_set"] > 50 and x["statuses"] == []


# ---------------------------------------------------------------- start.bat
def test_start_bat_can_be_read_by_windows():
    raw = (ROOT / "start.bat").read_bytes()
    assert raw.isascii() and raw.count(b"\n") == raw.count(b"\r\n") > 10
    text = raw.decode("ascii")
    assert not re.search(r"^\s*if .*\(\s*$", text, flags=re.M)            # a block breaks if the path holds a bracket
    assert set(re.findall(r"goto (\w+)", text)) <= set(re.findall(r"^:(\w+)", text, flags=re.M))
    assert "*.bat text eol=crlf" in (ROOT / ".gitattributes").read_text(encoding="utf-8")


@pytest.mark.parametrize("log,word", [("getaddrinfo failed", "internet"), ("No matching distribution found", "Python version"),
                                      ("[WinError 5] Access is denied", "Close other windows"), ("[Errno 28] No space left", "disk is full"), ("?", "again")])
def test_install_problems_are_explained(log, word):
    assert word in launcher.why_install_failed(log)


def test_a_problem_is_said_in_plain_words(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(launcher, "STATE", tmp_path)

    def fail():
        raise launcher.Problem("The disk is full.")
    monkeypatch.setattr(launcher, "prepare", fail)
    assert launcher.main(["--check"]) == 1
    said = capsys.readouterr().out
    assert "PROBLEM: The disk is full." in said and "Traceback" not in said


def test_a_second_double_click_only_opens_the_browser(monkeypatch, tmp_path):
    opened, lock = [], Lock(tmp_path / "dashboard.lock")
    assert lock.acquire()
    write_text(tmp_path / "dashboard.json", '{"port": 8599}')
    monkeypatch.setattr(launcher, "STATE", tmp_path)
    monkeypatch.setattr(launcher, "answers", lambda port: port == 8599)
    monkeypatch.setattr(launcher.webbrowser, "open", opened.append)
    monkeypatch.setattr(launcher, "prepare", lambda: pytest.fail("must not install again"))
    assert launcher.main([]) == 0 and opened == ["http://localhost:8599"]
    lock.release()


def test_an_advance_notice_is_history_once_the_tender_came():
    from cmm.ui.tenders import followed_up
    t = {"notice_type": "pin-rtl", "buyer_entity_id": "jsw", "buyer_name": "JSW", "commodity": "magnetite", "published_date": "2025-11-26"}
    award = {**t, "notice_type": "can-standard", "published_date": "2026-07-17"}
    assert followed_up(t, [t, award])
    assert not followed_up({**t, "published_date": "2026-12-02"}, [t, award])                 # announced after that award
    assert not followed_up(t, [t, {**award, "commodity": "coal"}, {**award, "buyer_entity_id": "pgg"}])
