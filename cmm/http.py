"""Polite HTTP fetching: robots.txt, per-host rate limiting, on-disk cache,
and block detection. If a site blocks automated access we log it and stop.
We never rotate user agents, retry around a block, or use third-party
unblocking services.

If robots.txt cannot be read (server error, timeout, a challenge page), we do
not fetch the site. Redirects are followed one step at a time, and every new
host is checked in the same way. The contact email goes to sec.gov only, which
asks for one."""
from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.robotparser
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

from .config import load_config, resolve

BLOCK_STATUS = {401, 403, 429, 451}
REDIRECT_STATUS = {301, 302, 303, 307, 308}
MAX_REDIRECTS = 5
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


@dataclass
class FetchResult:
    url: str
    status: str            # ok | cached | robots_disallowed | robots_disallowed_ai | robots_unavailable | blocked | network_refused | http_error
    http_status: int | None = None
    content: bytes = b""
    content_type: str = ""
    detail: str = ""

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
        self.offline = offline
        self.session = requests.Session()
        self.session.headers["User-Agent"] = self.ua
        self._last_hit: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self._robots_lower: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self._host_delay: dict[str, float] = {}      # robots.txt crawl-delay per host
        self._host_min = {k: float(v) for k, v in (h.get("host_min_seconds") or {}).items()}
        self._blocked_hosts: set[str] = set()

    # -- cache -----------------------------------------------------------
    def _cache_paths(self, url: str) -> tuple[Path, Path]:
        key = hashlib.sha256(url.encode()).hexdigest()
        return self.cache_dir / f"{key}.body", self.cache_dir / f"{key}.json"

    def _from_cache(self, url: str, max_age_h: float | None) -> FetchResult | None:
        body, meta = self._cache_paths(url)
        if not (body.exists() and meta.exists()):
            return None
        m = json.loads(meta.read_text())
        if max_age_h is not None and (time.time() - m["at"]) / 3600 > max_age_h:
            return None
        content = body.read_bytes()
        if is_block_page(content, m.get("content_type", "")):
            return None                      # stored by an earlier version; not a real document
        return FetchResult(url, "cached", m.get("http_status"), content, m.get("content_type", ""))

    def _to_cache(self, res: FetchResult) -> None:
        body, meta = self._cache_paths(res.url)
        body.write_bytes(res.content)
        meta.write_text(json.dumps({"at": time.time(), "http_status": res.http_status,
                                    "content_type": res.content_type, "url": res.url}))

    # -- politeness ------------------------------------------------------
    def _wait(self, host: str) -> None:
        last = self._last_hit.get(host)
        delay = max(self._host_min.get(host, self.delay), self._host_delay.get(host, 0.0))
        if last is not None:
            gap = time.time() - last
            if gap < delay:
                time.sleep(delay - gap)
        self._last_hit[host] = time.time()

    def _request(self, url: str):
        """One request, no automatic redirects. Only sec.gov gets the contact email."""
        host = (urlparse(url).hostname or "").lower()
        ua = f"{self.ua} {self.contact}" if self.contact and (host == "sec.gov" or host.endswith(".sec.gov")) else self.ua
        self._wait(urlparse(url).netloc)
        return self.session.get(url, timeout=self.timeout, allow_redirects=False, headers={"User-Agent": ua})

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
                if urlparse(target).scheme not in ("http", "https"):
                    return None
            else:
                return None
        except requests.RequestException:
            return None
        rp, low = urllib.robotparser.RobotFileParser(), urllib.robotparser.RobotFileParser()
        if r.status_code in (401, 403):
            rp.disallow_all = low.disallow_all = True
        elif r.status_code in (404, 410) or (400 <= r.status_code < 500 and r.status_code not in (408, 425, 429)):
            rp.allow_all = low.allow_all = True        # no robots.txt: crawling permitted
        elif r.status_code != 200 or is_block_page(r.content, r.headers.get("content-type", "")):
            return None                                # server error, "try later" or a challenge page
        else:
            lines = r.text.splitlines()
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
    def get(self, url: str) -> FetchResult:
        cached = self._from_cache(url, self.cache_hours)
        if cached:
            return cached
        if self.offline:
            stale = self._from_cache(url, None)
            return stale or FetchResult(url, "network_refused", detail="offline mode, not cached")
        target = url
        for _ in range(MAX_REDIRECTS + 1):
            host = urlparse(target).netloc
            if host in self._blocked_hosts:
                return FetchResult(url, "blocked", detail=f"{host} blocked us earlier in this run; skipped")
            allowed, status, detail = self.robots_verdict(target)
            if not allowed:
                return FetchResult(url, status, detail=detail if target == url else f"redirected to {target}: {detail}")
            try:
                r = self._request(target)
            except requests.exceptions.ProxyError as e:
                return FetchResult(url, "network_refused", detail=f"proxy/network refused: {e.__class__.__name__}")
            except requests.RequestException as e:
                return FetchResult(url, "network_refused", detail=f"{e.__class__.__name__}: {e}"[:300])
            if r.status_code not in REDIRECT_STATUS or not r.headers.get("location"):
                return self._judge(url, host, r)
            target = urljoin(target, r.headers["location"])
            if urlparse(target).scheme not in ("http", "https"):
                return FetchResult(url, "http_error", r.status_code, detail="redirect to a non-web address")
        return FetchResult(url, "http_error", r.status_code, detail=f"more than {MAX_REDIRECTS} redirects")

    def _judge(self, url: str, host: str, r) -> FetchResult:
        """Decide whether a reply is a real document. Only real ones are stored."""
        ctype = r.headers.get("content-type", "")
        blocked = ""
        if r.status_code in BLOCK_STATUS:
            blocked = f"HTTP {r.status_code}: site refused automated access; skipped"
        elif r.status_code == 202 and not r.content:
            blocked = "HTTP 202 with empty body (bot challenge); skipped"
        elif is_block_page(r.content, ctype):
            blocked = f"HTTP {r.status_code}, but the page is a block or challenge page; not stored"
        if blocked:
            self._blocked_hosts.add(host)
            return FetchResult(url, "blocked", r.status_code, detail=blocked)
        if r.status_code >= 400:
            return FetchResult(url, "http_error", r.status_code, detail=f"HTTP {r.status_code}")
        res = FetchResult(url, "ok", r.status_code, r.content, ctype)
        self._to_cache(res)
        return res
