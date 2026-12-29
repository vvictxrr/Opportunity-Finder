"""New abilities of the fetcher: POST, size limit, polite waiting, cleaning, files. Nothing goes online."""
import types
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import pytest

import mock_ai as m
from cmm import http
from cmm.http import PoliteFetcher, retry_after_seconds


class Reply:
    def __init__(self, status=200, body=b"hello", ctype="application/json", **headers):
        self.status_code, self.content = status, body
        self.headers = {"content-type": ctype, **{k.replace("_", "-"): v for k, v in headers.items()}}
        self.text, self.closed, self.read = body.decode("utf-8", "replace"), False, 0

    def iter_content(self, size):
        for i in range(0, len(self.content), 10):
            self.read += 10
            yield self.content[i:i + 10]

    def close(self):
        self.closed = True


@pytest.fixture
def web(tmp_path, monkeypatch):
    """web(reply, reply, ...) -> (fetcher, requests sent). robots.txt always allows."""
    waits = []
    monkeypatch.setattr(http.time, "sleep", waits.append)

    def make(*replies, **limits):
        cfg = m.config()
        cfg["paths"]["cache_dir"] = str(tmp_path / "cache")
        cfg["http"].update(min_seconds_between_requests_per_host=0, host_min_seconds={}, **limits)
        f, sent, queue = PoliteFetcher(cfg), [], list(replies)

        def answer(method):
            def go(url, data=None, headers=None, **kw):
                assert kw["allow_redirects"] is False and kw["stream"] is True
                if url.endswith("/robots.txt"):
                    return Reply(404)
                sent.append(types.SimpleNamespace(method=method, url=url, data=data, type=(headers or {}).get("Content-Type")))
                return queue.pop(0)
            return go
        monkeypatch.setattr(f.session, "get", answer("GET"))
        monkeypatch.setattr(f.session, "post", answer("POST"))
        return f, sent, waits
    return make


def test_post_sends_the_body_and_caches_each_search_apart(web):
    f, sent, _ = web(Reply(body=b"one"), Reply(body=b"two"), Reply(body=b"three"))
    assert f.post("https://a.example/s", json_body={"q": "ruda żelaza"}).content == b"one"
    assert f.post("https://a.example/s", json_body={"q": "chrom"}).content == b"two"
    again = f.post("https://a.example/s", json_body={"q": "ruda żelaza"})
    assert (again.status, again.content) == ("cached", b"one")
    assert f.get("https://a.example/s").content == b"three"        # a page at the same address is not a search
    assert [s.method for s in sent] == ["POST", "POST", "GET"]
    assert sent[0].data.decode("utf-8") == '{"q": "ruda żelaza"}' and sent[0].type == "application/json"


def test_post_form_repeats_names(web):
    f, sent, _ = web(Reply())
    f.post("https://a.example/s", form=[("t[]", "RB"), ("t[]", "P")])
    assert sent[0].data == b"t%5B%5D=RB&t%5B%5D=P"
    with pytest.raises(ValueError):
        f.post("https://a.example/s")


def test_redirected_search_is_not_followed(web):
    f, sent, _ = web(Reply(302, location="https://b.example/"))
    assert f.post("https://a.example/s", json_body={}).status == "http_error" and len(sent) == 1


def test_declared_size_over_the_limit_is_not_downloaded(web):
    big = Reply(body=b"x" * 50, content_length="9000000")
    f, _, _ = web(big)
    assert f.get("https://a.example/x", max_mb=1).status == "too_large"
    assert big.read == 0 and big.closed


def test_undeclared_size_stops_the_download(web, tmp_path):
    big = Reply(body=b"x" * 5000)
    f, _, _ = web(big, Reply(body=b"x" * 5000), max_response_mb=0.0001)       # 100 bytes
    assert f.get("https://a.example/x").status == "too_large"
    assert big.read <= 120
    assert f.get("https://a.example/y", to_file=True).status == "too_large"
    assert not list((tmp_path / "cache").iterdir())                          # nothing half-written is left


def test_429_waits_as_long_as_asked_once(web):
    f, sent, waits = web(Reply(429, retry_after="7"), Reply(body=b"ok"))
    assert f.get("https://a.example/x").content == b"ok"
    assert 7 in waits and len(sent) == 2


@pytest.mark.parametrize("first", [{"retry_after": "9999"}, {}])
def test_429_over_the_ceiling_or_without_a_time_leaves_the_host_alone(web, first):
    f, sent, waits = web(Reply(429, **first), retry_after_ceiling_seconds=60)
    assert f.get("https://a.example/x").status == "blocked"
    assert f.get("https://a.example/y").status == "blocked"
    assert len(sent) == 1 and 9999 not in waits


def test_second_429_is_final(web):
    f, sent, _ = web(Reply(429, retry_after="1"), Reply(429, retry_after="1"))
    assert f.get("https://a.example/x").status == "blocked" and len(sent) == 2


def test_retry_after_can_be_a_date():
    when = format_datetime(datetime.now(timezone.utc) + timedelta(seconds=90))
    assert 80 < retry_after_seconds(when) <= 90
    assert retry_after_seconds("soon") is None and retry_after_seconds(None) is None


def test_clean_runs_before_anything_is_saved(web, tmp_path):
    f, _, _ = web(Reply(body=b"name SECRET"))
    r = f.get("https://a.example/x", clean=lambda c: c.replace(b"SECRET", b"-"))
    assert r.content == b"name -"
    assert all(b"SECRET" not in p.read_bytes() for p in (tmp_path / "cache").iterdir())


def test_to_file_streams_to_the_cache(web):
    f, sent, _ = web(Reply(body=b"PK" + b"z" * 100, ctype="application/zip"))
    r = f.get("https://a.example/big.xlsx", to_file=True)
    assert r.ok and r.content == b"" and r.path.read_bytes().startswith(b"PKz")
    assert f.get("https://a.example/big.xlsx", to_file=True).path == r.path and len(sent) == 1
