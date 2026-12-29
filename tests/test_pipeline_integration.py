"""End-to-end on SYNTHETIC fixtures in a temp folder (never in data/inbox):
inbox -> pre-filter -> rule extractor -> validator -> merged lead with quote."""
import copy
import json

from cmm import db
from cmm.config import load_config
from cmm.extractor import extract_pending
from cmm.leads import load_watchlist, merge_extractions
from cmm.prefilter import passes
from cmm.sources import inbox

ENGLISH = """URL: https://example.invalid/synthetic-test-article
TITLE: Synthetic test article (not real news)
LANG: en

Grupa Virtus announced a share issue worth PLN 10 million. The money will pay for metal recovery from a waste heap.
Zakłady Magnezytowe ROPCZYCE purchases chromite for its refractory products.
"""
POLISH = """URL: https://example.invalid/synthetic-polish
TITLE: Artykuł testowy (not real news)
LANG: pl

Grupa Virtus poinformowała o emisji akcji o wartości 10 mln zł. Środki zostaną przeznaczone na odzysk metali z hałdy na Śląsku.
Spółka Zakłady Magnezytowe ROPCZYCE nie kupuje rudy chromu do produkcji materiałów ogniotrwałych.
"""
QUIET = lambda *_: None                                                            # noqa: E731


def _scan(tmp_path, text):
    cfg = copy.deepcopy(load_config())
    (tmp_path / "inbox").mkdir()
    (tmp_path / "inbox" / "synthetic.txt").write_text(text, encoding="utf-8")
    con = db.connect(str(tmp_path / "t.sqlite"))
    assert len(inbox.collect(con, None, 1, cfg, folder=str(tmp_path / "inbox"))) == 1
    ok, hits = passes(con.execute("SELECT text FROM documents").fetchone()["text"], cfg)
    assert ok
    con.execute("UPDATE documents SET prefilter_pass=1, prefilter_hits=?", (json.dumps(hits),))
    return con, cfg


def test_inbox_to_lead(tmp_path):
    con, cfg = _scan(tmp_path, ENGLISH)
    stats = extract_pending(con, 1, load_watchlist(cfg), method="rules", cfg=cfg, log=QUIET)
    assert stats["processed"] == 1
    # second run is a cache hit
    assert extract_pending(con, 1, load_watchlist(cfg), method="rules", cfg=cfg, log=QUIET)["cache_hits"] == 1
    leads = merge_extractions(con, load_watchlist(cfg))
    virtus = next(l for l in leads if l["id"] == "grupa-virtus")
    q = [e for e in virtus["signals"]["raising_capital"]["evidence"] if e["kind"] == "document"]
    assert q and "share issue" in q[0]["quote_original"]
    assert q[0]["url"] == "https://example.invalid/synthetic-test-article"
    assert q[0]["method_label"] == "matched by rules, not AI"
    rpc = next(l for l in leads if l["id"] == "zm-ropczyce")
    assert any(e["kind"] == "document" for e in rpc["signals"]["buys_target_commodity"]["evidence"])


def test_h2_polish_document_is_selected_but_creates_no_signal(tmp_path):
    con, cfg = _scan(tmp_path, POLISH)
    stats = extract_pending(con, 1, load_watchlist(cfg), method="rules", cfg=cfg, log=QUIET)
    assert stats["keyword_only"] == 1 and stats["processed"] == 0
    assert con.execute("SELECT read_status FROM documents").fetchone()[0] == "keyword hit, not read"
    assert con.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 0
    assert not any(l["documents"] for l in merge_extractions(con, load_watchlist(cfg)))
