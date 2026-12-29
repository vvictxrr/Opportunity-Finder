"""Runs the whole dashboard, page by page, on temporary databases: empty, filled, and with hostile text."""
import re
import shutil

import mock_ai as m
import pytest
from streamlit.testing.v1 import AppTest

from cmm import db, store
from cmm.config import load_config
from cmm.ui import jobs, keys, prefs, shell
from test_ui_parts import FAKE_KEY, con, filled, home  # noqa: F401  (fixtures)

PAGES = [name for group in shell.PAGES.values() for name, _, _ in group]
FOOTER = "Independent research prepared by Wiktor Wiśniewicz, MSc Responsible Mining and Metals Finance, Imperial College London"


@pytest.fixture
def use(monkeypatch, home):  # noqa: F811
    connect = db.connect

    def set_path(path):
        monkeypatch.setattr(db, "connect", lambda p=None: connect(str(path)))
    return set_path


def page(name):
    app = AppTest.from_string(f"from cmm.ui import shell\nshell.main({name!r})", default_timeout=60).run()
    return ok(app)


def ok(app):
    assert not app.exception, app.exception
    return app


def text(app):
    kinds = (app.title, app.subheader, app.markdown, app.caption, app.info, app.warning, app.error, app.success, app.code)
    return "\n".join(str(x.value) for kind in kinds for x in kind)


def press(app, label):
    return ok(next(b for b in app.button if b.label == label).click().run())


def box(kind, label):
    return next(x for x in kind if x.label.startswith(label))


@pytest.mark.parametrize("name", PAGES)
def test_every_page_with_nothing_loaded(use, tmp_path, name):
    use(tmp_path / "empty.sqlite")
    app = page(name)
    said = text(app)
    assert FOOTER in said and "CMM Deal Finder" not in said and not app.error
    if name in ("opportunities", "detail", "map_page", "changes"):
        assert "Nothing is loaded yet" in said and any(b.label == "Load the checked facts" for b in app.button)


@pytest.mark.parametrize("name", PAGES)
def test_every_page_with_the_polish_facts(use, con, tmp_path, name):  # noqa: F811
    use(tmp_path / "t.sqlite")
    app = page(name)
    assert not app.error and FOOTER in text(app)
    assert not re.search(r"\de\+\d", text(app))                          # 3,200,000 and not 3.2e+06


def test_the_list_filters_and_trial_weights(use, con, tmp_path):  # noqa: F811
    use(tmp_path / "t.sqlite")
    app = page("opportunities")
    said = text(app)
    assert "Main list (" in said and "Ideas to check first (" in said and "Not recommended (" in said and "Check first: " in said
    cards = sum(b.label == "Open" for b in app.button)
    box(app.multiselect, "Voivodeship").select("lubelskie").run()
    assert 0 < sum(b.label == "Open" for b in ok(app).button) < cards
    press(app, "Clear filters")
    assert sum(b.label == "Open" for b in app.button) == cards
    before = con.execute("SELECT COUNT(*) FROM ranking_snapshots").fetchone()[0], load_config()["rubric"]["criteria"]
    app.slider[0].set_value(0).run()
    assert "trial with your own weights" in text(ok(app))
    assert (con.execute("SELECT COUNT(*) FROM ranking_snapshots").fetchone()[0], load_config()["rubric"]["criteria"]) == before
    for s in [s for s in app.slider if "standard" in s.label]:
        s.set_value(0)
    assert "At least one weight" in text(ok(app.run()))


def test_a_check_that_was_not_done_is_never_a_pass(use, con, tmp_path):  # noqa: F811
    use(tmp_path / "t.sqlite")
    lines = [x.value for x in page("detail").markdown if "**Insolvency**" in x.value or "**Sanctions**" in x.value]
    unchecked = [x for x in lines if "Not checked\\: " in x]
    assert unchecked and all("Not checked yet" in x and "Passed" not in x for x in unchecked)


def test_translations_are_marked(use, con, tmp_path):  # noqa: F811
    use(tmp_path / "t.sqlite")
    app = page("detail")
    lead = next(o for o in store.list_opportunities(con) if "chromite sand" in o["title"])
    app = ok(app.selectbox(key="lead").select(lead["id"]).run())
    assert "**machine translation**" in text(app) and "Original (pl)" in text(app)


def test_rejecting_needs_a_reason_and_sets_the_lead_aside(use, con, tmp_path):  # noqa: F811
    use(tmp_path / "t.sqlite")
    app = page("detail")
    lead = app.selectbox(key="lead").value
    box(app.selectbox, "Change status").select("Rejected")
    press(app, "Save status")
    assert "Please give a reason" in text(app) and store.get_opportunity(con, lead)["pipeline_status"] == "New"
    box(app.selectbox, "Change status").select("Rejected")
    box(app.text_input, "Reason").input("too small <b>x</b>")
    press(app, "Save status")
    assert store.get_opportunity(con, lead)["pipeline_status"] == "Rejected" and store.status_history(con, lead)[-1]["reason"]
    assert "You set this lead aside" in text(app)
    said = text(page("opportunities"))
    assert "Set aside by you (1)" in said and "<b>x" not in text(page("changes"))


def test_hostile_text_is_shown_and_not_run(use, monkeypatch, tmp_path):
    evil = "Zorblax Metals raised USD 5 million <img src=x onerror=alert(1)> [click](https://evil.example)."
    c = m.database(tmp_path, evil, title="<b>evil title</b>")
    m.use(monkeypatch, m.Client(m.reply(m.payload([m.entity("Zorblax Metals")], [
        m.claim("raising_capital", [1], "raised USD 5 million", value_text="USD 5 million")]))))
    m.run(c)
    doc = c.execute("SELECT id FROM documents").fetchone()["id"]
    store.queue_match(c, name_as_written="Zorblax Metals", candidate_ids=[], reason="<script>x</script>", document_id=doc)
    c.execute("UPDATE claims SET status='review'")
    c.commit()
    use(tmp_path / "t.sqlite")
    app = page("review")
    shown = text(app)
    assert "raised USD 5 million" in shown
    assert "<img" not in shown and "](https://evil.example)" not in shown and "<b>evil" not in shown and "<script" not in shown
    assert c.execute("SELECT COUNT(*) FROM claims WHERE status='review'").fetchone()[0] == 1      # looking decides nothing
    press(app, "Accept")
    row = c.execute("SELECT status, reviewed_by FROM claims").fetchone()
    assert tuple(row) == ("accepted", "dashboard user")
    box(app.selectbox, "It is").select("__new__").run()
    press(app, "Save decision")
    assert c.execute("SELECT decision FROM match_queue").fetchone()[0] == "different" and "Nothing is waiting" in text(app)
    for name in PAGES:
        assert "<img" not in text(page(name))
    c.close()


def test_the_key_never_appears_on_a_page(use, home, tmp_path):  # noqa: F811
    use(tmp_path / "empty.sqlite")
    app = page("settings_page")
    box(app.text_input, "Paste").input(FAKE_KEY)
    press(app, "Save key")
    assert "WXYZ" in text(app) and FAKE_KEY in keys.env_file().read_text(encoding="utf-8")
    for name in ("settings_page", "run_page"):
        a = page(name)
        everything = text(a) + "".join(str(x.value) for x in a.text_input) + str(a.session_state)
        assert FAKE_KEY[7:-4] not in everything
    press(page("settings_page"), "Remove the key")
    assert not keys.status()["set"]


def test_paying_needs_a_tick_beside_the_amount(use, home, monkeypatch, tmp_path):  # noqa: F811
    from test_ui_parts import put

    use(tmp_path / "empty.sqlite")
    keys.save(FAKE_KEY)
    started = []
    monkeypatch.setattr(jobs, "start", lambda kind, options=None: started.append((kind, options)))
    assert not any("spend" in b.label for b in page("run_page").button)                  # no estimate, no way to pay
    put(home, kind="estimate", status="done", options={"limit": 5}, stats={"est_cost_usd": 0.42})
    prefs.save(load_config(), scan_cap=1.5)
    app = page("run_page")
    pay = next(b for b in app.button if b.label == "Read with AI, spend up to USD 1.50")
    assert pay.disabled and "Likely cost: USD 0.42" in text(app)
    ok(box(app.checkbox, "I agree to spend up to USD 1.50").check().run())
    press(app, "Read with AI, spend up to USD 1.50")
    assert started == [("read_ai", {"limit": 5, "cap": 1.5})]


def test_missing_report_commands_do_not_break_the_page(use, monkeypatch, tmp_path):
    from cmm.ui import run_page

    use(tmp_path / "empty.sqlite")
    monkeypatch.setattr(run_page.commands, "register_all", lambda sub: None)
    assert "report commands are not available" in text(page("run_page"))


def test_document_text_cannot_make_icons_or_links():
    from cmm.safe import esc

    out = esc("a :material/key: b :smile: https://evil.example www.evil.example 10:30")
    assert not re.search(r":material|:smile|://|www\.", out) and "10\\:30" in out


def test_a_damaged_database_is_explained(use, tmp_path):
    (tmp_path / "bad.sqlite").write_bytes(b"not a database" * 100)
    use(tmp_path / "bad.sqlite")
    assert page("opportunities").error
