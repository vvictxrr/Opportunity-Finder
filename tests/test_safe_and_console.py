import io
import re
import sys

import pytest

from cmm.console import force_utf8
from cmm.safe import esc, link, safe_url

HOSTILE = '<img src=x onerror=alert(1)> [click](javascript:alert(1)) **bold** `x` ![i](http://e.example/p.png) $x$ :fire: www.evil.example'


def test_m11_scraped_text_is_shown_not_run():
    out = esc(HOSTILE)
    assert "<img" not in out and "&lt;img" in out
    assert not re.search(r"(?<!\\)[\[\]()*`$!]", out)
    assert "www." not in out


@pytest.mark.parametrize("text", ["KGHM Polska Miedź S.A.", "PLN 5 million", "zł 1,2 mld"])
def test_ordinary_text_is_unchanged(text):
    assert esc(text) == text


@pytest.mark.parametrize("url", ["javascript:alert(1)", "data:text/html,x", "file:///etc/passwd", "http://a b", "", None,
                                 'https://a.example/"onclick=1', "//a.example"])
def test_unsafe_links_become_plain_text(url):
    assert safe_url(url) == "" and link("Source", url) == "Source"


def test_link_cannot_be_closed_early():
    assert link("a]b", "https://a.example/x)y") == "[a\\]b](https://a.example/x%29y)"


def test_windows_console_prints_polish(monkeypatch):
    raw = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(raw, encoding="cp1252"))
    with pytest.raises(UnicodeEncodeError):
        print("Orzeł Biały, Łaziska", flush=True)
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(raw := io.BytesIO(), encoding="cp1252"))
    force_utf8()
    print("Orzeł Biały, Łaziska", flush=True)
    assert "Orzeł Biały, Łaziska" in raw.getvalue().decode("utf-8")
