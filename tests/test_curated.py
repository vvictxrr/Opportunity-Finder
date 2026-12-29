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
