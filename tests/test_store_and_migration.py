"""The shared tables: migration of an old database, and every helper."""
import shutil
import sqlite3
from pathlib import Path

import pytest

import mock_ai as m
from cmm import db, store
from cmm.config import resolve

OLD = (Path(__file__).parent / "fixtures" / "schema_v1.sql").read_text(encoding="utf-8")


def test_old_database_keeps_its_data(tmp_path):
    path = tmp_path / "old.sqlite"
    con = sqlite3.connect(path)
    con.executescript(OLD)
    con.execute("INSERT INTO documents(id, url, title, text, sha256, fetched_at, prefilter_pass) VALUES (7,'u','t','body','s','2026-01-01',1)")
    con.execute("INSERT INTO extractions(document_id, method, model, doc_sha, payload, cost_usd) VALUES (7,'ai','old','s','{}',0.5)")
    con.execute("INSERT INTO runs(id, cost_usd) VALUES (3, 0.5)")
    con.commit()
    con.close()
    for _ in range(2):                                    # opening it twice is safe
        con = db.connect(str(path))
        assert con.execute("SELECT text, read_status FROM documents WHERE id=7").fetchone()[:] == ("body", "")
        assert con.execute("SELECT cost_usd FROM runs WHERE id=3").fetchone()[0] == 0.5
        assert [s["text"] for s in store.list_snapshots(con, 7)] == ["body"]
        assert con.execute("SELECT COUNT(*) FROM extractions").fetchone()[0] == 1
        con.close()


def test_a_copy_of_the_real_database_migrates(tmp_path):
    real = resolve("data/cmm.sqlite")
    if not real.exists():
        pytest.skip("no local database (it is not in git)")
    shutil.copy(real, tmp_path / "copy.sqlite")
    n = sqlite3.connect(f"file:{real}?mode=ro", uri=True).execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    con = db.connect(str(tmp_path / "copy.sqlite"))
    assert con.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == n
    assert con.execute("SELECT COUNT(DISTINCT document_id) FROM document_snapshots").fetchone()[0] == n


def test_a_changed_page_keeps_its_old_text(tmp_path):
    con = m.database(tmp_path)
    doc_id, new = m.add_document(con, "first text")
    assert new and m.add_document(con, "first text") == (doc_id, False)
    assert m.add_document(con, "second text") == (doc_id, True)
    assert [s["text"] for s in store.list_snapshots(con, doc_id)] == ["first text", "second text"]


def test_entities_names_and_links(tmp_path):
    con = m.database(tmp_path)
    store.upsert_entity(con, id="a", legal_name="Zorblax S.A.", krs="0000999999", identity_status="confirmed", country="PL")
    store.upsert_entity(con, id="b", legal_name="Quuxmet sp. z o.o.", names=[{"name": "Quux", "type": "short"}])
    store.upsert_entity(con, id="a", legal_name="Something else")           # an unverified write
    e = store.get_entity(con, "a")
    assert e["legal_name"] == "Zorblax S.A." and e["identity_status"] == "confirmed" and e["legal_form"] == "S.A."
    assert {n["name"]: n["auto_match"] for n in store.get_entity(con, "b")["names"]}["Quux"] == 0
    store.link_entities(con, "a", "b", "parent_of", share_pct=60)
    assert store.list_links(con, "b")[0]["share_pct"] == 60
    assert [x["id"] for x in store.list_entities(con, country="PL")] == ["a"]
    for bad in ({"krs": 999999}, {"krs": "123"}, {"nip": "1234567890"}, {"kind": "alien"}, {"colour": "red"}):
        with pytest.raises(ValueError):
            store.upsert_entity(con, id="c", legal_name="C", **bad)


CLAIM = {"origin": "manual", "entity_id": "a", "field": "grant_received", "evidence_level": "full_document",
         "label": "stated", "status": "review", "quote_original": "q", "source_url": "https://example.invalid"}


def test_claims_and_review(tmp_path):
    con = m.database(tmp_path)
    i = store.save_claim(con, {**CLAIM, "reasons": ["look at this"], "sentence_ids": [1, 2]})
    assert store.save_claim(con, CLAIM) == i and store.list_claims(con) == []
    store.review_claim(con, i, "accepted", reviewed_by="tester")
    store.save_claim(con, CLAIM)                                               # a re-run does not undo the person's decision
    c = store.list_claims(con, entity_id="a")[0]
    assert c["status"] == "accepted" and c["reviewed_by"] == "tester" and c["sentence_ids"] == [1, 2]
    with pytest.raises(ValueError, match="search summary"):
        store.save_claim(con, {**CLAIM, "evidence_level": "search_summary"})
    for bad in ({"label": "certain"}, {"evidence_level": "rumour"}, {"status": "maybe"}, {"colour": "red"}):
        with pytest.raises(ValueError):
            store.save_claim(con, {**CLAIM, "quote_original": "new", **bad})


def test_match_queue(tmp_path):
    con = m.database(tmp_path)
    store.queue_match(con, document_id=1, name_as_written="Zorb", candidate_ids=["a"], reason="similar")
    store.queue_match(con, document_id=1, name_as_written="Zorb", candidate_ids=["a"], reason="similar")
    q = store.pending_matches(con)
    assert len(q) == 1
    store.decide_match(con, q[0]["id"], "different", decided_by="tester")
    assert store.pending_matches(con) == [] and store.match_decision(con, 1, "Zorb")["decision"] == "different"


def test_trade_flows(tmp_path):
    con = m.database(tmp_path)
    row = {"source": "comext", "partner_basis": "dispatch", "reporter": "PL", "partner": "DE", "flow": "import",
           "hs_code": "000000", "period": "2025", "quantity_t": 1.0, "value_eur": 2.0, "accessed_date": "2026-12-28"}
    store.save_trade_flows(con, [row])
    store.save_trade_flows(con, [{**row, "quantity_t": 3.0}])
    assert [r["quantity_t"] for r in store.list_trade_flows(con, hs_code="000000")] == [3.0]
    with pytest.raises(ValueError, match="dispatch"):
        store.save_trade_flows(con, [{**row, "partner_basis": "origin"}])


def test_tenders(tmp_path):
    con = m.database(tmp_path)
    t = {"source": "ted", "notice_id": "1", "title": "x", "cpv_codes": ["14000000"], "accessed_date": "2026-12-28"}
    assert store.save_tender(con, **t) == store.save_tender(con, **{**t, "title": "y"})
    assert (store.list_tenders(con)[0]["title"], store.list_tenders(con)[0]["cpv_codes"]) == ("y", ["14000000"])


def test_opportunities_status_history_and_notes(tmp_path):
    con = m.database(tmp_path)
    store.upsert_opportunity(con, id="o", entity_id="a", title="T", businesses=["trading"], inputs={"x": {"value": None}})
    store.set_pipeline_status(con, "o", "Contacted", changed_by="tester", reason="called")
    store.upsert_opportunity(con, id="o", entity_id="a", title="T2", pipeline_status="New")
    o = store.get_opportunity(con, "o")
    assert o["title"] == "T2" and o["pipeline_status"] == "Contacted" and o["inputs"] == {"x": {"value": None}}
    assert [(h["old_status"], h["new_status"]) for h in store.status_history(con, "o")] == [("", "New"), ("New", "Contacted")]
    store.add_note(con, "o", " hello ", author="tester")
    assert store.list_notes(con, "o")[0]["text"] == "hello"
    with pytest.raises(ValueError):
        store.set_pipeline_status(con, "o", "Won")
    with pytest.raises(ValueError):
        store.upsert_opportunity(con, id="p", entity_id="a", title="T", businesses=["casino"])


def test_source_health(tmp_path):
    con = m.database(tmp_path)
    db.log_source(con, 1, "S", "u", "ok", source_id="s")
    assert store.record_source_health(con, "s", run_id=1, new_documents=2) == "working"
    for run in (2, 3):
        db.log_source(con, run, "S", "u", "blocked", "HTTP 403", source_id="s")
        assert store.record_source_health(con, "s", run_id=run) == "failing"
    h = store.list_source_health(con)[0]
    assert h["consecutive_failures"] == 2 and h["last_success_at"] and "403" in h["last_detail"]


def test_ai_calls_add_their_cost_to_the_run_at_once(tmp_path):
    con = m.database(tmp_path)
    key = {"part_sha": "p", "tier": "extract", "model": "x", "prompt_version": "1", "schema_version": "1", "effort": "low"}
    store.record_ai_call(con, run_id=1, status="truncated", attempt=1, cost_usd=0.2, **key)
    store.record_ai_call(con, run_id=1, status="ok", attempt=2, cost_usd=0.3, **key)
    other = sqlite3.connect(tmp_path / "t.sqlite")                             # visible to another connection: committed
    assert other.execute("SELECT ai_calls, cost_usd FROM runs WHERE id=1").fetchone() == (2, 0.5)
    assert [h["status"] for h in store.ai_call_history(con, **key)] == ["truncated", "ok"]
    assert store.ai_spend(con, run_id=1) == 0.5


@pytest.mark.parametrize("log, new, expected", [
    ([], 0, "empty"),
    (["cached", "no_items"], 0, "empty"),                              # the page opened, nothing in it
    (["cached"] * 12 + ["no_items"] * 3, 70, "working"),               # three reports were only attachments
    (["cached"] * 12 + ["no_items"] * 3, 0, "working"),                # the same on the next run, nothing new
])
def test_one_page_with_nothing_does_not_make_a_source_empty(tmp_path, log, new, expected):
    con = m.database(tmp_path)
    for i, status in enumerate(log):
        db.log_source(con, 1, "x", f"https://example.org/{i}", status, "", source_id="s")
    assert store.record_source_health(con, "s", run_id=1, new_documents=new) == expected
