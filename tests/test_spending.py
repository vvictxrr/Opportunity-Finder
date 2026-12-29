"""Money: no hidden repeats, a true worst case, a clear yes, one paid run at a time. MOCKED AI, fake keys only."""
import types

import httpx2
import pytest

import mock_ai as m
from cmm import ai, db, pipeline, spending
from cmm.ui import jobs
from cmm.ui.files import Lock

TEXT = "Acme Ltd received a grant of EUR 5 million. " * 40


def test_the_library_never_repeats_a_request_by_itself():
    assert ai.make_client("sk-ant-fake").max_retries == 0


def test_only_unbilled_errors_are_asked_again(monkeypatch, tmp_path):
    waits = []
    monkeypatch.setattr(ai, "RETRY_WAITS", (2, 8))
    monkeypatch.setattr(ai.time, "sleep", waits.append)
    c = m.use(monkeypatch, m.Client(m.api_error(429), m.reply()))
    assert m.run(m.database(tmp_path, TEXT))["processed"] == 1 and len(c.requests) == 2 and waits == [2]
    c = m.use(monkeypatch, m.Client(m.api_error()))                 # a broken connection may have been billed
    out = m.run(m.database(tmp_path, TEXT, name="b.sqlite"))
    assert out["processed"] == 0 and len(c.requests) == 1 and waits == [2]


@pytest.mark.parametrize("error", [httpx2.ReadError("cut"), httpx2.RemoteProtocolError("cut"), ValueError("half a line")])
def test_a_reply_cut_off_on_the_way_is_recorded_and_its_money_held(tmp_path, error):
    con, guard = m.database(tmp_path, TEXT), ai.CostGuard(5, m.config())
    req = ai.build_request(guard_cfg := m.config(), "extract", system="s", payload={}, question="q", schema={"properties": {}}, max_tokens=32000)
    r = ai.run_call(con, m.Client(error), guard, guard_cfg, tier="extract", request=req, part_sha="p", prompt_version="1", schema_version="1")
    assert r.status == "api_error" and guard.held > 0
    assert con.execute("SELECT COUNT(*) FROM ai_calls").fetchone()[0] == 1


def test_worst_case_counts_digits_signs_and_rare_letters_in_full():
    g = ai.CostGuard(5, m.config())
    price = g.price("claude-sonnet-5-5")["cache_write_5m"] / 1e6
    for text, tokens in (("1234567890" * 100, 1000), ("ż" * 100, 200), ("\U0001f600" * 100, 400), ("abc " * 300, 800)):
        assert g.worst_case("claude-sonnet-5-5", text, 0) == pytest.approx((tokens + 1) * price)


@pytest.fixture
def shop(monkeypatch, tmp_path):
    """A computer with a key and a scratch database. Every paid command is replaced by a note that it ran."""
    cfg, ran = m.config(), []
    cfg["paths"]["db"] = str(tmp_path / "x.sqlite")
    monkeypatch.setattr(spending, "load_config", lambda: cfg)
    monkeypatch.setattr(db, "load_config", lambda: cfg)
    monkeypatch.setattr(spending, "api_key", lambda: "sk-ant-fake")
    monkeypatch.setattr(pipeline, "run_extract", lambda **kw: ran.append("extract"))
    monkeypatch.setattr(pipeline, "run_scan", lambda *a, **kw: ran.append("scan"))
    monkeypatch.setattr("cmm.evaluate.main", lambda **kw: ran.append("eval"))
    monkeypatch.setattr("cmm.final_check.run_final_check", lambda *a, **kw: ran.append("final") or {})
    return types.SimpleNamespace(ran=ran, cfg=cfg, db=tmp_path / "x.sqlite")


PAID = (["extract"], ["scan"], ["eval", "--method", "ai"], ["final-check", "--run"])


@pytest.mark.parametrize("command", PAID)
def test_paid_commands_ask_first(shop, monkeypatch, command):
    monkeypatch.setattr("sys.stdin", types.SimpleNamespace(isatty=lambda: False))
    with pytest.raises(SystemExit, match="Nothing was started"):
        pipeline.main(command)
    monkeypatch.setattr("sys.stdin", types.SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", lambda q: "" if "USD 5.00" in q else "yes")
    with pytest.raises(SystemExit, match="Nothing was spent"):
        pipeline.main(command)
    assert shop.ran == []
    pipeline.main([*command, "--max-cost", "2"])                    # the question names the cap that will be used
    pipeline.main([*command, "--yes"])
    assert len(shop.ran) == 2


@pytest.mark.parametrize("command", [["extract", "--dry-run"], ["extract", "--recheck"], ["extract", "--method", "rules"], ["scan", "--dry-run"],
                                     ["eval"], ["eval", "--method", "ai", "--dry-run"], ["final-check"]])
def test_free_commands_do_not_ask(shop, monkeypatch, command):
    monkeypatch.setattr("builtins.input", lambda q: pytest.fail("asked"))
    pipeline.main(command)
    assert len(shop.ran) == 1


def test_two_paid_runs_cannot_go_at_once(shop):
    other = Lock(shop.db.with_name("x.sqlite-paid.lock"))
    assert other.acquire()
    with pytest.raises(SystemExit, match="Another paid AI run"):
        pipeline.main(["extract", "--yes"])
    other.release()
    pipeline.main(["extract", "--yes"])
    assert shop.ran == ["extract"]


def test_the_dashboard_has_asked_already():
    assert all("--yes" in jobs.command(k, {"cap": 1}) for k in ("read_ai", "final_run"))
    assert not any("--yes" in jobs.command(k, {"cap": 1}) for k in ("collect", "estimate", "final_estimate"))


def test_connecting_does_not_wait_for_a_program_that_is_writing(shop):
    a = db.connect()
    a.execute("INSERT INTO runs(started_at) VALUES ('x')")           # not committed: the database is locked for writing
    b = db.connect()
    assert b.execute("PRAGMA busy_timeout").fetchone()[0] >= 30_000
    a.rollback()


def test_a_wrongly_pasted_key_is_removed_from_errors_too(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key-123")
    assert "real-key" not in ai.redact("Illegal header value b'not-a-real-key-123' and sk-ant-fake-1")
    assert "fake" not in ai.redact("sk-ant-fake-1")
