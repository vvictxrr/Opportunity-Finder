import argparse
import sys

import pytest

from cmm import commands, pipeline
from cmm.config import _load_fragments
import mock_ai as m


def parser():
    ap = argparse.ArgumentParser()
    commands.register_all(ap.add_subparsers(dest="cmd"))
    return ap


@pytest.mark.parametrize("line", ["scan --pack poland --dry-run --method rules", "scan --global", "scan --sources a,b --offline",
                                  "extract --method ai --dry-run", "extract --recheck", "leads --top 3 --country PL", "sources",
                                  "brief --country poland --no-draft", "top10", "eval --method rules", "curated --check"])
def test_every_command_is_registered(line):
    assert callable(parser().parse_args(line.split()).func)


def test_new_command_file_is_found_and_a_broken_one_is_skipped(tmp_path, monkeypatch, capsys):
    pkg = tmp_path / "fake_commands"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("")
    (pkg / "good.py").write_text("def register(sub):\n    sub.add_parser('hello').set_defaults(func=lambda a: 0)\n")
    (pkg / "broken.py").write_text("import does_not_exist\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    ap = argparse.ArgumentParser()
    assert commands.register_all(ap.add_subparsers(), "fake_commands") == ["good"]
    assert "broken" in capsys.readouterr().err
    sys.modules.pop("fake_commands", None)


def test_two_config_fragments_cannot_set_the_same_key(tmp_path):
    (tmp_path / "a.yaml").write_text("x: {one: 1}\n")
    (tmp_path / "b.yaml").write_text("x: {two: 2}\n")
    cfg = {"paths": {"fragments_dir": str(tmp_path)}, "x": {"one": 0}}
    assert _load_fragments(cfg)["x"] == {"one": 1, "two": 2}
    (tmp_path / "c.yaml").write_text("x: {two: 3}\n")
    with pytest.raises(ValueError, match="both"):
        _load_fragments({"paths": {"fragments_dir": str(tmp_path)}})


def test_h6_run_is_closed_with_its_cost_even_if_it_breaks(monkeypatch, tmp_path):
    con = m.database(tmp_path, "Lithium recycling: Acme buys chrome ore and tailings.", "Lithium recycling: Beta sells tailings.")
    con.execute("DELETE FROM runs")
    con.commit()
    m.use(monkeypatch, m.Client(m.reply(), RuntimeError("something unexpected")))
    monkeypatch.setattr(pipeline.db, "connect", lambda *a: con)
    with pytest.raises(RuntimeError):
        pipeline.run_extract(log=lambda *_: None)
    r = con.execute("SELECT * FROM runs").fetchone()
    assert r["finished_at"] and r["cost_usd"] == pytest.approx(0.00703) and r["ai_calls"] == 3      # two first passes, one reading
    assert "something unexpected" in r["stopped_reason"]


def test_one_broken_source_does_not_stop_a_scan(monkeypatch, tmp_path):
    con = m.database(tmp_path)
    monkeypatch.setattr(pipeline.db, "connect", lambda *a: con)
    monkeypatch.setattr(pipeline, "module_for", lambda name: (_ for _ in ()).throw(RuntimeError("broken")))
    monkeypatch.setattr("cmm.extractor.api_key", lambda: None)
    out = pipeline.run_scan(["inbox"], log=lambda *_: None)
    assert out["source_status"] == {"error": 1}
    from cmm import store
    assert store.list_source_health(con)[0]["last_status"] == "failing"
