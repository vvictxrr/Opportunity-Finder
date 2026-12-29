"""Polite HTTP fetching: robots.txt, per-host rate limiting, on-disk cache,
and block detection. If a site blocks automated access we log it and stop.
We never rotate user agents, retry around a block, or use third-party
unblocking services.

If robots.txt cannot be read (server error, timeout, a challenge page), we do
not fetch the site. Redirects are followed one step at a time, and every new
host is checked in the same way. The contact email goes to sec.gov only, which
asks for one.

Addresses inside this computer or the home or office network are never fetched:
a page or a redirect on the web has no business sending us there.

Every reply has a size limit. A reply of "too many requests" (429) that says how
long to wait is honoured once, up to a ceiling; otherwise the site is left alone
for the rest of the run."""
from __future__ import annotations

import hashlib
import ipaddress
import json
import re
import socket
import time
import urllib.robotparser
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlparse

import requests

from .config import load_config, resolve

BLOCK_STATUS = {401, 403, 429, 451}
REDIRECT_STATUS = {301, 302, 303, 307, 308}
MAX_REDIRECTS = 5
DEFAULT_MAX_MB = 25
DEFAULT_RETRY_AFTER_CEILING = 120      # seconds
# Found only on block pages, whatever the page length.
STRONG_MARKERS = ("_incapsula_resource", "incapsula incident", "cf-chl", "/cdn-cgi/challenge-platform", "px-captcha",
                  "captcha-delivery.com", "awswafintegration")
# Real articles can contain these words, so they count only on a nearly empty page.
WEAK_MARKERS = ("captcha", "are you a robot", "access denied", "request blocked", "request unsuccessful", "just a moment",
                "attention required", "enable javascript and cookies", "unusual traffic", "pardon our interruption",
                "request rejected")
SMALL_PAGE_CHARS = 1500


def is_block_page(content: bytes, content_type: str = "") -> bool:
    """True for a 'you are blocked' page, even if it was sent with HTTP 200."""
    ctype = (content_type or "").lower()
    if content[:5] == b"%PDF-" or any(t in ctype for t in ("json", "xml", "csv", "zip", "pdf")) and "html" not in ctype:
        return False
    page = content[:200_000].decode("utf-8", errors="ignore").lower()
    if any(m in page for m in STRONG_MARKERS) and len(_visible(page)) < 5 * SMALL_PAGE_CHARS:
        return True
    return any(m in page for m in WEAK_MARKERS) and len(_visible(page)) < SMALL_PAGE_CHARS


def _visible(page: str) -> str:
    page = re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page)).strip()


def retry_after_seconds(value: str | None) -> float | None:
    """The wait a 429 reply asks for: seconds, or a date. None if it does not say."""
    v = (value or "").strip()
    if re.fullmatch(r"\d+", v):
        return float(v)
    try:
        when = parsedate_to_datetime(v)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())


# 100.64.0.0/10 and 198.18.0.0/15 are left out: some company VPNs answer with them for ordinary websites.
_INSIDE = [ipaddress.ip_network(n) for n in ("0.0.0.0/8", "10.0.0.0/8", "127.0.0.0/8", "169.254.0.0/16", "172.16.0.0/12", "192.168.0.0/16",
                                             "::/127", "fc00::/7", "fe80::/10")]
ROBOTS_MAX_BYTES = 2_000_000


def _addresses(host: str) -> list[str]:
    """The IP addresses of a host, or none if its name cannot be looked up here (then the request itself will say so)."""
    try:
        return [a[4][0] for a in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)]
    except (OSError, UnicodeError):
        return []


def is_internal(host: str) -> bool:
    """True if the host is this computer or a machine on its own network."""
    host = host.lower().rstrip(".")
    if not host or host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        return True
    for a in _addresses(host):
        ip = ipaddress.ip_address(a.split("%")[0])
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if any(ip in net for net in _INSIDE):
            return True
    return False


class TooLarge(Exception):
    """The reply is bigger than the caller allowed."""


@dataclass
class FetchResult:
    url: str
    status: str            # ok | cached | robots_disallowed | robots_disallowed_ai | robots_unavailable | blocked | network_refused
                           # | http_error | too_large
    http_status: int | None = None
    content: bytes = b""
    content_type: str = ""
    detail: str = ""
    path: Path | None = None           # set instead of `content` when fetched with to_file=True

    @property
    def ok(self) -> bool:
        return self.status in ("ok", "cached")

    @property
    def text(self) -> str:
        for enc in ("utf-8", "cp1250", "iso-8859-2"):
            try:
                return self.content.decode(enc)
            except UnicodeDecodeError:
                continue
        return self.content.decode("utf-8", errors="replace")


class PoliteFetcher:
    def __init__(self, cfg: dict | None = None, offline: bool = False):
        self.cfg = cfg or load_config()
        h = self.cfg["http"]
        self.ua = h["user_agent"]
        self.contact = h.get("contact_email") or ""
        self.respect_crawl_delay = bool(h.get("respect_crawl_delay", True))
        self.respect_ai = bool(h.get("respect_ai_agent_rules", True))
        self.ai_tokens = list(h.get("ai_agent_tokens") or [])
        self.delay = float(h["min_seconds_between_requests_per_host"])
        self.timeout = float(h["timeout_seconds"])
        self.cache_hours = float(h["cache_hours"])
        self.cache_dir = resolve(self.cfg["paths"]["cache_dir"])
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.max_bytes = int(float(h.get("max_response_mb", DEFAULT_MAX_MB)) * 1e6)
        self.retry_ceiling = float(h.get("retry_after_ceiling_seconds", DEFAULT_RETRY_AFTER_CEILING))
        self.offline = offline
        self.session = requests.Session()
        self.session.headers["User-Agent"] = self.ua
        self._last_hit: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self._robots_lower: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self._host_delay: dict[str, float] = {}      # robots.txt crawl-delay per host
        self._host_min = {k: float(v) for k, v in (h.get("host_min_seconds") or {}).items()}
        self._blocked_hosts: set[str] = set()
        self._internal: dict[str, bool] = {}

    # -- cache -----------------------------------------------------------
    def _cache_paths(self, key: str) -> tuple[Path, Path]:
        name = hashlib.sha256(key.encode()).hexdigest()
        return self.cache_dir / f"{name}.body", self.cache_dir / f"{name}.json"

    def _from_cache(self, url: str, max_age_h: float | None, key: str = "", to_file: bool = False) -> FetchResult | None:
        body, meta = self._cache_paths(key or url)
        if not (body.exists() and meta.exists()):
            return None
        m = json.loads(meta.read_text(encoding="utf-8"))
        if max_age_h is not None and (time.time() - m["at"]) / 3600 > max_age_h:
            return None
        if to_file:
            return FetchResult(url, "cached", m.get("http_status"), b"", m.get("content_type", ""), path=body)
        content = body.read_bytes()
        if is_block_page(content, m.get("content_type", "")):
            return None                      # stored by an earlier version; not a real document
        return FetchResult(url, "cached", m.get("http_status"), content, m.get("content_type", ""))

    def _to_cache(self, res: FetchResult, key: str = "") -> None:
        body, meta = self._cache_paths(key or res.url)
        if res.path is None:
            body.write_bytes(res.content)
        meta.write_text(json.dumps({"at": time.time(), "http_status": res.http_status,
                                    "content_type": res.content_type, "url": res.url}), encoding="utf-8")

    # -- politeness ------------------------------------------------------
    def _wait(self, host: str) -> None:
        last = self._last_hit.get(host)
        delay = max(self._host_min.get(host, self.delay), self._host_delay.get(host, 0.0))
        if last is not None:
            gap = time.time() - last
            if gap < delay:
                time.sleep(delay - gap)
        self._last_hit[host] = time.time()

    def _request(self, url: str, body: bytes | None = None, body_type: str = ""):
        """One request, no automatic redirects. Only sec.gov gets the contact email.
        With `body` it is a POST. The reply's content is not read yet (stream)."""
        host = (urlparse(url).hostname or "").lower()
        ua = f"{self.ua} {self.contact}" if self.contact and (host == "sec.gov" or host.endswith(".sec.gov")) else self.ua
        self._wait(urlparse(url).netloc)
        if body is not None:
            return self.session.post(url, data=body, timeout=self.timeout, allow_redirects=False, stream=True,
                                     headers={"User-Agent": ua, "Content-Type": body_type})
        return self.session.get(url, timeout=self.timeout, allow_redirects=False, stream=True, headers={"User-Agent": ua})

    def _is_internal(self, url: str) -> bool:
        try:
            host = urlparse(url).hostname or ""
        except ValueError:                       # not a proper address
            return True
        if host not in self._internal:
            self._internal[host] = is_internal(host)
        return self._internal[host]

    def _robots_for(self, url: str):
        """The parsed rules, or None if robots.txt could not be read."""
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        if base in self._robots:
            return self._robots[base]
        self._robots[base] = self._robots_lower[base] = None       # stays None on any failure below
        target = base + "/robots.txt"
        try:
            for _ in range(MAX_REDIRECTS + 1):
                r = self._request(target)
                if r.status_code not in REDIRECT_STATUS or not r.headers.get("location"):
                    break
                target = urljoin(target, r.headers["location"])
                _close(r)
                if urlparse(target).scheme not in ("http", "https") or self._is_internal(target):
                    return None
            else:
                return None
            content = self._read(r, ROBOTS_MAX_BYTES, None) if r.status_code == 200 else b""
        except (requests.RequestException, TooLarge, ValueError):
            return None
        rp, low = urllib.robotparser.RobotFileParser(), urllib.robotparser.RobotFileParser()
        if r.status_code in (401, 403):
            rp.disallow_all = low.disallow_all = True
        elif r.status_code in (404, 410) or (400 <= r.status_code < 500 and r.status_code not in (408, 425, 429)):
            rp.allow_all = low.allow_all = True        # no robots.txt: crawling permitted
        elif r.status_code != 200 or is_block_page(content, r.headers.get("content-type", "")):
            return None                                # server error, "try later" or a challenge page
        else:
            lines = content.decode("utf-8", errors="replace").splitlines()
            rp.parse(lines)
            # Second copy with paths lower-cased: a rule written as
            # /EN/News-Room/ is read as also covering /en/news-room/.
            low.parse([ln.lower() for ln in lines])
            if self.respect_crawl_delay:
                cd = rp.crawl_delay(self.ua) or rp.crawl_delay("*")
                if cd:
                    self._host_delay[p.netloc] = float(cd)
        self._robots[base], self._robots_lower[base] = rp, low
        return rp

    def robots_verdict(self, url: str) -> tuple[bool, str, str]:
        """(allowed, status, detail) under robots.txt, including AI-agent rules."""
        rp = self._robots_for(url)
        if rp is None:
            return False, "robots_unavailable", "robots.txt could not be read, so the site was not fetched"
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        low = self._robots_lower.get(base)
        if not rp.can_fetch(self.ua, url) or (low is not None and not low.can_fetch(self.ua.lower(), url.lower())):
            return False, "robots_disallowed", "robots.txt disallows this path"
        if self.respect_ai:
            for tok in self.ai_tokens:
                if (getattr(rp, "disallow_all", False) or rp.entries or rp.default_entry) and not rp.can_fetch(tok, url):
                    return False, "robots_disallowed_ai", (f"robots.txt bars AI agents ({tok}) from this path; documents "
                                                           "would be sent to an AI model, so the source is skipped")
        return True, "", ""

    # -- main ------------------------------------------------------------
    def get(self, url: str, **options) -> FetchResult:
        """Fetch a page or file. Options: see _fetch."""
        return self._fetch(url, None, "", **options)

    def post(self, url: str, *, json_body=None, form=None, **options) -> FetchResult:
        """Send a search request. `json_body`: anything JSON can hold. `form`: a list
        of (name, value) pairs. Only for read-only searches. The body is part of the cache key."""
        if (json_body is None) == (form is None):
            raise ValueError("post() needs either json_body or form")
        if form is not None:
            return self._fetch(url, urlencode(form).encode(), "application/x-www-form-urlencoded", **options)
        return self._fetch(url, json.dumps(json_body, ensure_ascii=False).encode(), "application/json", **options)

    def _fetch(self, url: str, body: bytes | None, body_type: str, *, max_mb: float | None = None,
               cache_hours: float | None = None, clean=None, to_file: bool = False) -> FetchResult:
        """max_mb: refuse a bigger reply. cache_hours: how old a saved copy may be.
        clean(content) -> content: remove personal data before anything is saved.
        to_file: stream a large file to disk; read it from `result.path`."""
        if clean and to_file:
            raise ValueError("clean cannot be combined with to_file")
        key = url if body is None else f"POST {url}\n{body.decode('utf-8')}"
        cached = self._from_cache(url, self.cache_hours if cache_hours is None else cache_hours, key, to_file)
        if cached:
            return cached
        if self.offline:
            stale = self._from_cache(url, None, key, to_file)
            return stale or FetchResult(url, "network_refused", detail="offline mode, not cached")
        limit = self.max_bytes if max_mb is None else int(max_mb * 1e6)
        target, waited = url, False
        for _ in range(MAX_REDIRECTS + 2):
            if self._is_internal(target):
                return FetchResult(url, "network_refused", detail="this address is not on the public internet, so it was not fetched")
            host = urlparse(target).netloc
            if host in self._blocked_hosts:
                return FetchResult(url, "blocked", detail=f"{host} blocked us earlier in this run; skipped")
            allowed, status, detail = self.robots_verdict(target)
            if not allowed:
                return FetchResult(url, status, detail=detail if target == url else f"redirected to {target}: {detail}")
            try:
                r = self._request(target, body, body_type)
                if r.status_code == 429 and not waited:
                    wait = retry_after_seconds(r.headers.get("retry-after"))
                    if wait is not None and wait <= self.retry_ceiling:
                        waited = True
                        _close(r)
                        time.sleep(wait)
                        continue
                if r.status_code not in REDIRECT_STATUS or not r.headers.get("location"):
                    return self._judge(url, host, r, key, limit, clean, to_file)
            except TooLarge as e:
                return FetchResult(url, "too_large", detail=str(e))
            except requests.exceptions.ProxyError as e:
                return FetchResult(url, "network_refused", detail=f"proxy/network refused: {e.__class__.__name__}")
            except requests.RequestException as e:
                return FetchResult(url, "network_refused", detail=f"{e.__class__.__name__}: {e}"[:300])
            _close(r)
            if body is not None:
                return FetchResult(url, "http_error", r.status_code, detail="a search request was redirected; not followed")
            target = urljoin(target, r.headers["location"])
            if urlparse(target).scheme not in ("http", "https"):
                return FetchResult(url, "http_error", r.status_code, detail="redirect to a non-web address")
        return FetchResult(url, "http_error", r.status_code, detail=f"more than {MAX_REDIRECTS} redirects")

    def _judge(self, url: str, host: str, r, key: str, limit: int, clean, to_file: bool) -> FetchResult:
        """Decide whether a reply is a real document. Only real ones are stored."""
        ctype = r.headers.get("content-type", "")
        blocked = ""
        if r.status_code == 429:
            asked = r.headers.get("retry-after")
            blocked = "HTTP 429: too many requests; " + (f"asked to wait {asked}" if asked else "no waiting time given") + "; skipped"
        elif r.status_code in BLOCK_STATUS:
            blocked = f"HTTP {r.status_code}: site refused automated access; skipped"
        if blocked:
            _close(r)
            self._blocked_hosts.add(host)
            return FetchResult(url, "blocked", r.status_code, detail=blocked)
        if r.status_code >= 400:
            _close(r)
            return FetchResult(url, "http_error", r.status_code, detail=f"HTTP {r.status_code}")
        path = self._cache_paths(key)[0] if to_file else None
        content = self._read(r, limit, path)           # to a file: only its beginning
        if r.status_code == 202 and not content:
            blocked = "HTTP 202 with empty body (bot challenge); skipped"
        elif is_block_page(content, ctype):
            blocked = f"HTTP {r.status_code}, but the page is a block or challenge page; not stored"
        if blocked:
            if path:
                path.unlink(missing_ok=True)
            self._blocked_hosts.add(host)
            return FetchResult(url, "blocked", r.status_code, detail=blocked)
        if clean:
            content = clean(content)
        res = FetchResult(url, "ok", r.status_code, b"" if to_file else content, ctype, path=path)
        self._to_cache(res, key)
        return res

    @staticmethod
    def _read(r, limit: int, path: Path | None) -> bytes:
        """The reply's content, never more than `limit` bytes. With `path` it is
        written there piece by piece and only the first part is returned."""
        declared = str(r.headers.get("content-length") or "")
        if declared.isdigit() and int(declared) > limit:
            _close(r)
            raise TooLarge(f"{int(declared) / 1e6:.0f} MB, more than the {limit / 1e6:.0f} MB allowed; not downloaded")
        chunks = r.iter_content(256 * 1024) if hasattr(r, "iter_content") else [r.content]
        total, head, kept = 0, b"", []
        part = path.with_suffix(".part") if path else None
        out = open(part, "wb") if part else None
        try:
            for c in chunks:
                total += len(c)
                if total > limit:
                    _close(r)
                    raise TooLarge(f"more than the {limit / 1e6:.0f} MB allowed; download stopped")
                if out:
                    out.write(c)
                    head = head or c
                else:
                    kept.append(c)
        except BaseException:
            if out:
                out.close()
                part.unlink(missing_ok=True)
            raise
        if out:
            out.close()
            part.replace(path)
            return head
        return b"".join(kept)


def _close(r) -> None:
    if hasattr(r, "close"):
        r.close()
