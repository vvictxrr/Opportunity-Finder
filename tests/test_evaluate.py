"""The evaluation runner, on small made-up documents. AI replies are MOCKED."""
import pytest

import mock_ai as m
from cmm import ai, evaluate as ev
from cmm.entities import index_for
from cmm.extract_schema import Source, validate_payload

EN = "Acme Metals received a grant of USD 5 million. Beta Metals buys chrome ore. Acme Metals did not sign an offtake agreement."
NAMES = [m.entity("Acme Metals"), m.entity("Beta Metals", "e2")]


def label(entity="Acme Metals", fieldname="grant_received", status="asserted", quote="received a grant of USD 5 million", **kw):
    return {"entity": entity, "field": fieldname, "status": status, "quote": quote, **kw}


def doc(*claims, **kw):
    return {"file": "a.txt", "lang": "en", "relevant": bool(claims), "claims": list(claims), **kw}


def score(d, *claims, text=EN, index=None):
    out, _ = validate_payload(m.payload(NAMES, list(claims)), text, lang="en", published="2026-06-01")
    return ev.score_document(d, out["claims"], Source(text, "en"), index or index_for([])).total


GRANT = dict(field="grant_received", ids=[1], key="received a grant", value_text="USD 5 million")
OFFTAKE = label(fieldname="offtake_signed", status="negated", quote="did not sign an offtake agreement")


def test_found_with_value_and_missed():
    t = score(doc(label(value_text="USD 5 million"), OFFTAKE), m.claim(**GRANT))
    assert (t["found"], t["false"], t["missed"], t["values_right"], t["values"]) == (1, 0, 1, 1, 1)


def test_wrong_company_is_counted_as_such():
    t = score(doc(label(entity="Beta Metals")), m.claim(**GRANT))
    assert (t["found"], t["false"], t["missed"], t["wrong_company"]) == (0, 1, 1, 1)


def test_wrong_polarity_is_counted_as_such():
    t = score(doc(label(status="negated")), m.claim(**GRANT))
    assert (t["found"], t["false"], t["missed"], t["wrong_polarity"]) == (0, 1, 1, 1)


def test_negated_claim_is_found_with_its_status():
    t = score(doc(OFFTAKE), m.claim("offtake_signed", [3], "did not sign", status="negated"))
    assert (t["found"], t["status_exact"], t["missed"]) == (1, 1, 0)


def test_repeats_optional_scope_and_alternative_fields():
    assert score(doc(label()), m.claim(**GRANT), m.claim(**GRANT))["repeats"] == 1
    t = score(doc(label(optional=True)), m.claim(**GRANT))
    assert (t["found"], t["false"], t["missed"], t["not_judged"]) == (0, 0, 0, 1)
    assert score(doc(label(optional=True)))["missed"] == 0
    assert score(doc(), m.claim(**GRANT))["false"] == 1
    assert score(doc(scope={"fields": ["stage"]}), m.claim(**GRANT))["not_judged"] == 1
    assert score(doc(label(fieldname="development_bank_funding", or_fields=["grant_received"])), m.claim(**GRANT))["found"] == 1


def test_claims_held_for_a_person_count_as_missed_but_are_shown():
    t = score(doc(label(fieldname="offtake_signed", quote="sign an offtake agreement")), m.claim("offtake_signed", [3], "sign an offtake"))
    assert (t["found"], t["missed"], t["held"]) == (0, 1, 1)


def test_part_of_a_name_is_not_a_match_but_a_known_alias_is():
    """H3: "Elemental" used to count as "Elemental Battery Metals"."""
    idx = index_for([{"id": "k", "name": "KGHM Polska Miedź S.A.", "aliases": ["KGHM"]}])
    assert not ev._same_company(idx, {"entity": "Elemental"}, "Elemental Battery Metals")
    assert ev._same_company(idx, {"entity": "KGHM"}, "KGHM Polska Miedź")
    assert ev._same_company(idx, {"entity": "ELEMENTAL BATTERY METALS Sp. z o.o."}, "Elemental Battery Metals")
    assert ev._same_company(idx, {"entity": "NioCorp Developments", "aliases": ["NioCorp"]}, "NioCorp")


def test_wilson_matches_the_research_table():
    for k, n, lo, hi in ((1, 7, .03, .51), (1, 1, .21, 1), (27, 30, .74, .97), (54, 60, .80, .95), (60, 60, .94, 1)):
        a, b = ev.wilson(k, n)
        assert (round(a, 2), round(b, 2)) == (lo, hi)
    assert ev.wilson(0, 0) is None


# ---------------------------------------------------------------- files and report
PL_LABEL = """file: b.txt
lang: pl
relevant: true
claims:
- entity: "Huta X S.A."
  field: grant_received
  status: negated
  quote: "nie otrzymała dotacji"
"""


@pytest.fixture
def root(tmp_path):
    for d in ("docs", "docs_local", "labels"):
        (tmp_path / d).mkdir()
    (tmp_path / "docs" / "a.txt").write_text("URL: https://example.invalid\nTITLE: t\nDATE: 2026-06-01\nLANG: en\n\n" + EN, encoding="utf-8")
    (tmp_path / "labels" / "a.yaml").write_text(
        "file: a.txt\nlang: en\nrelevant: true\nclaims:\n- entity: Acme Metals\n  field: grant_received\n  status: asserted\n"
        "  quote: received a grant of USD 5 million\n  value_text: USD 5 million\n", encoding="utf-8")
    return tmp_path


def run(root, method="rules", **kw):
    return ev.main(method, cfg=m.config(), root=root, report_path=root / "EVAL.md", log=lambda *_: None, **kw)


def test_new_files_are_picked_up_and_languages_reported_apart(root):
    assert run(root)["all"]["documents"] == 1
    (root / "labels" / "b.yaml").write_text(PL_LABEL, encoding="utf-8")
    r = run(root)
    assert r["no_text"] == ["b.txt"] and r["all"]["missed"] == 1          # no text: not scored, not a miss
    (root / "docs_local" / "b.txt").write_text("LANG: pl\n\nHuta X S.A. nie otrzymała dotacji.", encoding="utf-8")
    r = run(root)
    assert r["languages"]["pl"]["missed"] == 1 and r["languages"]["en"]["documents"] == 1
    text = (root / "EVAL.md").read_text(encoding="utf-8")
    assert "**Polish:** 1 documents" in text and "Not measured yet" in text


def test_mistakes_in_labels_are_listed_together(root):
    (root / "labels" / "bad.yaml").write_text(
        "file: a.txt\nlang: en\nrelevant: yes please\nclaims:\n- entity: Ghost\n  field: nonsense\n  status: asserted\n  quote: not in there\n",
        encoding="utf-8")
    with pytest.raises(ev.LabelError) as e:
        run(root)
    for part in ("relevant must be", "unknown field 'nonsense'", "entity is not in the document", "quote is not in the document"):
        assert part in str(e.value)


def test_repository_labels_are_correct():
    from cmm.config import resolve

    labels = ev.load_labels(resolve(ev.EVAL_DIR))
    assert {"16_sec_niocorp_traxys_offtake.txt", "20_sec_nmg_nyse_notice.txt"} <= {d["file"] for d in labels}


def with_ai(monkeypatch, tmp_path, client):
    con = m.database(tmp_path, name="eval.sqlite")
    monkeypatch.setattr(ev.db, "connect", lambda *a: con)
    monkeypatch.setattr(ai, "make_client", lambda key: client)
    monkeypatch.setattr(ev, "api_key", lambda: "mock-key")
    return con


def test_ai_path_runs_all_steps_saves_paid_work_and_shows_lost_documents(monkeypatch, tmp_path, root):
    good = m.payload([m.entity("Acme Metals")], [m.claim(**GRANT)])
    con = with_ai(monkeypatch, tmp_path, m.Client(m.reply(good), triage=[m.not_relevant()]))
    r = run(root, "ai")
    assert r["all"]["found"] == 1 and r["cost_usd"] > 0
    assert (r["all"]["triage_kept"], r["all"]["triage_relevant"]) == (0, 1)       # the first pass would have lost it
    client = m.Client()
    monkeypatch.setattr(ai, "make_client", lambda key: client)
    assert run(root, "ai")["cost_usd"] == 0 and client.requests == []
    assert con.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 0          # an evaluation adds no claims


def test_unread_document_counts_as_missed(monkeypatch, tmp_path, root):
    with_ai(monkeypatch, tmp_path, m.Client(m.reply(stop="refusal")))
    r = run(root, "ai")
    assert r["all"]["missed"] == 1 and r["all"]["unread"] == 1 and r["all"]["recall"] == 0


def test_no_key_means_no_ai_result(monkeypatch, root):
    monkeypatch.setattr(ev, "api_key", lambda: None)
    assert run(root, "ai") is None and not (root / "results").exists()


def test_part_of_the_set_does_not_replace_the_report(root):
    assert run(root, lang="en")["all"]["documents"] == 1 and not (root / "EVAL.md").exists()
