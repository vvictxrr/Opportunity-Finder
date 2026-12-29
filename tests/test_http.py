"""The fetcher, with a fake network. Nothing here goes online."""
import types

import pytest
import requests

import mock_ai as m
from cmm.http import PoliteFetcher, is_block_page

LONG = b"<html><body><p>" + b"The company makes ferrochrome and sells it in Europe. " * 60 + b"</p></body></html>"


def answer(status=200, body=LONG, ctype="text/html", location=None):
    h = {"content-type": ctype, **({"location": location} if location else {})}
    return types.SimpleNamespace(status_code=status, content=body, headers=h, text=body.decode("utf-8", "replace"))


ALLOW = answer(body=b"User-agent: *\nDisallow: /private/\n", ctype="text/plain")


@pytest.fixture
def web(tmp_path, monkeypatch):
    """web(pages) -> (fetcher, list of (url, user agent) requested)"""
    def make(pages):
        cfg = m.config()
        cfg["paths"]["cache_dir"] = str(tmp_path / "cache")
        cfg["http"].update(contact_email="person@example.invalid", min_seconds_between_requests_per_host=0, host_min_seconds={})
        f, seen = PoliteFetcher(cfg), []

        def get(url, headers=None, allow_redirects=True, **kw):
            assert allow_redirects is False
            seen.append((url, headers["User-Agent"]))
            r = pages.get(url, answer(404, b""))
            if isinstance(r, Exception):
                raise r
            return r
        monkeypatch.setattr(f.session, "get", get)
        return f, seen
    return make


@pytest.mark.parametrize("robots", [answer(500, b""), answer(503, b""), answer(429, b""), answer(202, b""),
                                    requests.Timeout("slow"), answer(200, b"<html>cf-chl challenge</html>")])
def test_m8_unreadable_robots_means_do_not_fetch(web, robots):
    f, seen = web({"https://a.example/robots.txt": robots, "https://a.example/x": answer()})
    r = f.get("https://a.example/x")
    assert r.status == "robots_unavailable" and not r.ok
    assert [u for u, _ in seen] == ["https://a.example/robots.txt"]


def test_missing_robots_means_allowed(web):
    f, _ = web({"https://a.example/x": answer()})
    assert f.get("https://a.example/x").status == "ok"


def test_m8_robots_checked_again_after_a_redirect_to_another_site(web):
    f, seen = web({"https://a.example/robots.txt": ALLOW, "https://a.example/x": answer(302, b"", location="https://b.example/private/y"),
                   "https://b.example/robots.txt": ALLOW, "https://b.example/private/y": answer()})
    r = f.get("https://a.example/x")
    assert r.status == "robots_disallowed" and "b.example" in r.detail
    assert "https://b.example/private/y" not in [u for u, _ in seen]


def test_redirect_loop_ends(web):
    f, _ = web({"https://a.example/x": answer(302, b"", location="/x")})
    assert f.get("https://a.example/x").status == "http_error"


def test_m7_contact_email_goes_only_to_sec_gov(web):
    f, seen = web({"https://a.example/x": answer(302, b"", location="https://www.sec.gov/y"), "https://www.sec.gov/y": answer(),
                   "https://notsec.gov/z": answer()})
    assert f.get("https://a.example/x").ok and f.get("https://notsec.gov/z").ok
    for url, ua in seen:
        assert ("person@example.invalid" in ua) == url.startswith("https://www.sec.gov/"), url


@pytest.mark.parametrize("body", [
    b"<html><head><script src='/_Incapsula_Resource?x=1'></script></head><body></body></html>",
    b"<html><title>Access denied</title><body>Access denied. Reference 18.</body></html>",
    b"<html><body>Please solve this CAPTCHA to continue</body></html>",
    b"<html><title>Just a moment...</title><body>Enable JavaScript and cookies to continue</body></html>"])
def test_block_page_with_http_200_is_not_stored(web, tmp_path, body):
    f, _ = web({"https://a.example/x": answer(body=body)})
    r = f.get("https://a.example/x")
    assert r.status == "blocked" and not list((tmp_path / "cache").glob("*.body"))
    assert f.get("https://a.example/other").status == "blocked"      # the site is left alone for the rest of the run


def test_article_that_mentions_captcha_is_kept():
    assert not is_block_page(LONG + b"<p>The portal uses a captcha. Access denied signs were seen.</p>", "text/html")
    assert not is_block_page(b"%PDF-1.7 access denied", "application/pdf")


def test_block_page_cached_by_an_earlier_version_is_ignored(web):
    f, _ = web({"https://a.example/x": answer()})
    f._to_cache(type(f.get("https://a.example/x"))("https://a.example/x", "ok", 200, b"<p>request blocked</p>", "text/html"))
    assert f.get("https://a.example/x").status == "ok"               # fetched again
