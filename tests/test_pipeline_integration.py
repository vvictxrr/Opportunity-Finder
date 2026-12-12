"""End-to-end on a SYNTHETIC fixture in a temp folder (never in data/inbox):
inbox -> pre-filter -> rule extractor -> validator -> merged lead with quote."""
import copy
import json

from pof import db
from pof.config import load_config
from pof.extractor import extract_pending
from pof.leads import load_watchlist, merge_extractions
from pof.prefilter import passes
from pof.sources import inbox

SYNTHETIC = """URL: https://example.invalid/synthetic-test-article
TITLE: Synthetic test article (not real news)
LANG: pl

Grupa Virtus poinformowała o emisji akcji o wartości 10 mln zł. Środki zostaną przeznaczone na odzysk metali z hałdy na Śląsku.
Spółka Zakłady Magnezytowe ROPCZYCE kupuje rudę chromu do produkcji materiałów ogniotrwałych.
"""


def test_inbox_to_lead(tmp_path):
    cfg = copy.deepcopy(load_config())
    (tmp_path / "inbox").mkdir()
    (tmp_path / "inbox" / "synthetic.txt").write_text(SYNTHETIC, encoding="utf-8")
    con = db.connect(str(tmp_path / "t.sqlite"))
    ids = inbox.collect(con, None, 1, cfg, folder=str(tmp_path / "inbox"))
    assert len(ids) == 1
    d = con.execute("SELECT * FROM documents").fetchone()
    ok, hits = passes(d["text"], cfg)
    assert ok
    con.execute("UPDATE documents SET prefilter_pass=1, prefilter_hits=?", (json.dumps(hits),))
    stats = extract_pending(con, 1, load_watchlist(cfg), method="rules", cfg=cfg, log=lambda *_: None)
    assert stats["processed"] == 1
    # second run is a cache hit
    assert extract_pending(con, 1, load_watchlist(cfg), method="rules", cfg=cfg, log=lambda *_: None)["cache_hits"] == 1
    leads = merge_extractions(con, load_watchlist(cfg))
    virtus = next(l for l in leads if l["id"] == "grupa-virtus")
    q = [e for e in virtus["signals"]["raising_capital"]["evidence"] if e["kind"] == "document"]
    assert q and "emisji akcji" in q[0]["quote_original"]
    assert q[0]["url"] == "https://example.invalid/synthetic-test-article"
    rpc = next(l for l in leads if l["id"] == "zm-ropczyce")
    assert any(e["kind"] == "document" for e in rpc["signals"]["buys_target_commodity"]["evidence"])
