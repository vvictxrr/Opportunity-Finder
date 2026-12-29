"""Runs the whole dashboard on a temporary database with hostile text in it."""

import mock_ai as m
from cmm import db
from cmm.config import ROOT


def test_dashboard_shows_hostile_text_as_text(monkeypatch, tmp_path):
    from streamlit.testing.v1 import AppTest

    evil = "Zorblax Metals raised USD 5 million <img src=x onerror=alert(1)> [click](https://evil.example)."
    con = m.database(tmp_path, evil, title="<b>evil title</b>")
    m.use(monkeypatch, m.Client(m.reply(m.payload([m.entity("Zorblax Metals")], [
        m.claim("raising_capital", [1], "raised USD 5 million", value_text="USD 5 million")]))))
    m.run(con)
    con.close()
    connect = db.connect
    monkeypatch.setattr(db, "connect", lambda path=None: connect(str(tmp_path / "t.sqlite")))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not app.exception
    pick = next(s for s in app.selectbox if s.label == "Lead")
    app = pick.select("Zorblax Metals").run()
    assert not app.exception
    shown = "\n".join(x.value for x in app.markdown)
    assert "raised USD 5 million" in shown and "read by AI" in shown
    assert "<img" not in shown and "](https://evil.example)" not in shown.replace("\\]\\(", "") and "<b>evil" not in shown
