"""The curated file loader, on FICTIONAL fixtures in tests/fixtures/curated/."""
import shutil
from pathlib import Path

import pytest
import yaml

from cmm import store
from cmm.config import load_config
from cmm.curated import CuratedError, load_all, load_curated, sync_curated
from cmm.entities import index_for
import mock_ai as m

FIXTURES = Path(__file__).parent / "fixtures" / "curated"


def test_the_real_files_are_valid():
    load_all(load_config())


def test_load_into_the_database_twice_changes_nothing(tmp_path):
    con, cfg = m.database(tmp_path), load_config()
    data = {"poland": load_curated(FIXTURES)}
    assert sync_curated(con, cfg, data) == {"entities": 2, "evidence": 2, "opportunities": 1}
    before = [(c["claim_uid"], c["status"]) for c in store.list_claims(con, status=None)]
    sync_curated(con, cfg, data)
    assert before == [(c["claim_uid"], c["status"]) for c in store.list_claims(con, status=None)]
    e = store.get_entity(con, "zorblax")
    assert e["krs"] == "0000999999" and e["identity_status"] == "confirmed" and e["checked_at"] == "2026-12-28"
    assert index_for([], con).match("Zorblax").entity_id == "zorblax"
    assert store.list_links(con, "quuxmet")[0]["from_id"] == "zorblax"
    grant = store.list_claims(con, field="grant_received")[0]
    assert grant["evidence_ref"] == "zorblax-grant" and grant["label"] == "stated" and grant["value_num"] == 5e6


def test_the_users_status_survives_a_reload_and_removed_evidence_is_retired(tmp_path):
    con, cfg = m.database(tmp_path), load_config()
    data = {"poland": load_curated(FIXTURES)}
    sync_curated(con, cfg, data)
    assert store.get_opportunity(con, "zorblax-chromite-supply")["pipeline_status"] == "Researching"
    store.set_pipeline_status(con, "zorblax-chromite-supply", "Contacted", changed_by="tester")
    data["poland"].evidence.pop()
    data["poland"].opportunities.clear()
    out = sync_curated(con, cfg, data)
    assert out["no_longer_in_files"] == ["zorblax-chromite-supply"]
    assert store.get_opportunity(con, "zorblax-chromite-supply")["pipeline_status"] == "Contacted"
    assert [c["evidence_ref"] for c in store.list_claims(con, status="superseded")] == ["zorblax-chromite"]


@pytest.mark.parametrize("file,change,message", [
    ("entities", {"krs": 999999}, "quotes"),
    ("entities", {"nip": "1234567890"}, "NIP"),
    ("entities", {"source_url": ""}, "confirmed"),
    ("entities", {"colour": "red"}, "unknown key"),
    ("evidence", {"evidence_level": "search_summary"}, "unverified"),
    ("evidence", {"quote_original": ""}, "quote_original"),
    ("evidence", {"value_text": "6 mln zł"}, "value_text"),
    ("evidence", {"quote_english": ""}, "quote_english"),
    ("evidence", {"label": "inferred"}, "basis"),
    ("evidence", {"entity": "nobody"}, "unknown entity"),
    ("evidence", {"field": "nonsense"}, "field"),
    ("evidence", {"source_url": "javascript:alert(1)"}, "web address"),
    ("opportunities", {"inputs": {"x": {"value": 5}}}, "no evidence"),
    ("opportunities", {"evidence": ["nothing"]}, "unknown evidence"),
    ("opportunities", {"businesses": ["casino"]}, "business"),
])
def test_mistakes_are_named(tmp_path, file, change, message):
    folder = tmp_path / "pack"
    shutil.copytree(FIXTURES, folder)
    data = yaml.safe_load((folder / f"{file}.yaml").read_text(encoding="utf-8"))
    data[file][0].update(change)
    (folder / f"{file}.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(CuratedError, match=message):
        load_curated(folder)


# ---------------------------------------------------------------- one register number, one company
KRS = "0000999999"                                    # the number of `zorblax` in the fixture


def _scanned(con, id="zorblax-from-a-document", name="Zorblax Testowa Spółka Akcyjna (Oddział)", krs=KRS):
    store.upsert_entity(con, id=id, legal_name=name, names=[{"name": "ZBX", "type": "short"}], origin="scan", krs=krs)
    store.upsert_entity(con, id="other-co", legal_name="Other Fikcja S.A.", origin="scan")
    store.link_entities(con, id, "other-co", "partner_of")
    base = {"origin": "rules", "evidence_level": "news_article", "label": "stated", "status": "accepted", "name_as_written": name}
    store.save_claim(con, {**base, "field": "grant_received", "entity_id": id, "event_key": f"{id}|grant_received|2026-01-01"})
    store.save_claim(con, {**base, "field": "current_supplier", "entity_id": "other-co", "counterparty_entity_id": id})
    store.queue_match(con, name_as_written="Zorblaks", candidate_ids=[id, "other-co"], reason="looks alike")
    store.upsert_opportunity(con, id="scan-lead", entity_id=id, title="From a scan", origin="scan")
    return id


def test_a_company_stored_under_another_id_is_joined_by_its_register_number(tmp_path):
    con, cfg = m.database(tmp_path), load_config()
    old = _scanned(con)
    out = sync_curated(con, cfg, {"poland": load_curated(FIXTURES)})
    assert out["merged"] == [f"{old} -> zorblax (KRS {KRS})"]
    e = store.get_entity(con, "zorblax")
    assert store.get_entity(con, old) is None and e["krs"] == KRS and e["legal_name"] == "Zorblax Testowa S.A."
    names = {n["name"]: n["type"] for n in e["names"]}
    assert names["Zorblax Testowa Spółka Akcyjna (Oddział)"] == "brand" and "ZBX" in names        # kept as other names
    assert [n for n, t in names.items() if t == "legal"] == ["Zorblax Testowa S.A."]
    moved = store.list_claims(con, entity_id="zorblax", origin="rules")
    assert [c["event_key"] for c in moved] == ["zorblax|grant_received|2026-01-01"]
    assert store.list_claims(con, field="current_supplier")[0]["counterparty_entity_id"] == "zorblax"
    assert ("zorblax", "other-co", "partner_of") in {(l["from_id"], l["to_id"], l["relation"]) for l in store.list_links(con, "zorblax")}
    assert store.pending_matches(con)[0]["candidate_ids"] == ["zorblax", "other-co"]
    assert store.get_opportunity(con, "scan-lead")["entity_id"] == "zorblax"
    log = con.execute("SELECT old_id, new_id, krs, old_name FROM entity_merges").fetchall()
    assert [tuple(r) for r in log] == [(old, "zorblax", KRS, "Zorblax Testowa Spółka Akcyjna (Oddział)")]
    assert "merged" not in sync_curated(con, cfg, {"poland": load_curated(FIXTURES)})             # nothing left to do


def test_the_curated_record_may_already_exist_without_its_number(tmp_path):
    con, cfg = m.database(tmp_path), load_config()
    store.upsert_entity(con, id="zorblax", legal_name="Zorblax Testowa S.A.")
    store.link_entities(con, "zorblax", _scanned(con), "parent_of")            # would become a link to itself
    sync_curated(con, cfg, {"poland": load_curated(FIXTURES)})
    assert not [l for l in store.list_links(con, "zorblax") if l["from_id"] == l["to_id"]]
    assert store.get_entity(con, "zorblax")["krs"] == KRS


@pytest.mark.parametrize("krs", [None, "0000888888"])
def test_the_same_name_alone_never_joins_two_records(tmp_path, krs):
    con, cfg = m.database(tmp_path), load_config()
    old = _scanned(con, name="Zorblax Testowa S.A.", krs=krs)
    assert "merged" not in sync_curated(con, cfg, {"poland": load_curated(FIXTURES)})
    assert store.get_entity(con, old)["krs"] == krs and store.list_claims(con, entity_id=old)


def test_a_join_that_breaks_off_changes_nothing(tmp_path):
    con, cfg = m.database(tmp_path), load_config()
    old = _scanned(con)
    con.execute("CREATE TRIGGER broken BEFORE DELETE ON entities BEGIN SELECT RAISE(ABORT, 'stop'); END")
    with pytest.raises(Exception, match="stop"):
        sync_curated(con, cfg, {"poland": load_curated(FIXTURES)})
    assert store.get_entity(con, old)["krs"] == KRS and store.get_entity(con, "zorblax") is None
    assert len(store.list_claims(con, entity_id=old)) == 1


def test_two_curated_records_cannot_carry_one_register_number(tmp_path):
    con, cfg, data = m.database(tmp_path), load_config(), load_curated(FIXTURES)
    data.entities[1]["krs"] = KRS
    with pytest.raises(CuratedError, match="KRS 0000999999 is used by"):
        sync_curated(con, cfg, {"poland": data})
