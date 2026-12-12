"""Polite HTTP fetching: robots.txt, per-host rate limiting, on-disk cache,
and block detection. If a site blocks automated access we log it and stop.
We never rotate user agents, retry around a block, or use third-party
unblocking services."""
from __future__ import annotations

import hashlib
import json
import time
import urllib.robotparser
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import requests

from .config import load_config, resolve

BLOCK_STATUS = {401, 403, 429, 451}
BLOCK_MARKERS = ("captcha", "cf-chl", "are you a robot", "access denied", "request blocked")


@dataclass
class FetchResult:
    url: str
    status: str            # ok | cached | robots_disallowed | robots_disallowed_ai | blocked | network_refused | http_error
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
        if h.get("contact_email"):
            self.ua = f"{self.ua} {h['contact_email']}"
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
        return FetchResult(url, "cached", m.get("http_status"), body.read_bytes(), m.get("content_type", ""))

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

    def _robots_for(self, url: str):
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        if base in self._robots:
            return self._robots[base]
        rp = urllib.robotparser.RobotFileParser()
        low = urllib.robotparser.RobotFileParser()
        robots_url = base + "/robots.txt"
        try:
            self._wait(p.netloc)
            r = self.session.get(robots_url, timeout=self.timeout)
            if r.status_code in (401, 403):
                rp.disallow_all = low.disallow_all = True
            elif r.status_code == 202 and not r.content:
                rp.disallow_all = low.disallow_all = True     # bot challenge instead of robots.txt
            elif r.status_code >= 400:
                rp.allow_all = low.allow_all = True        # no robots.txt: crawling permitted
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
        except requests.RequestException:
            rp = low = None                      # unknown; the page fetch will fail too
        self._robots[base] = rp
        self._robots_lower[base] = low
        return rp

    def robots_verdict(self, url: str) -> tuple[bool, str, str]:
        """(allowed, status, detail) under robots.txt, including AI-agent rules."""
        rp = self._robots_for(url)
        if rp is None:
            return True, "", ""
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
        host = urlparse(url).netloc
        cached = self._from_cache(url, self.cache_hours)
        if cached:
            return cached
        if self.offline:
            stale = self._from_cache(url, None)
            return stale or FetchResult(url, "network_refused", detail="offline mode, not cached")
        if host in self._blocked_hosts:
            return FetchResult(url, "blocked", detail="host blocked earlier in this run; skipped")
        allowed, status, detail = self.robots_verdict(url)
        if not allowed:
            return FetchResult(url, status, detail=detail)
        self._wait(host)
        try:
            r = self.session.get(url, timeout=self.timeout)
        except requests.exceptions.ProxyError as e:
            return FetchResult(url, "network_refused", detail=f"proxy/network refused: {e.__class__.__name__}")
        except requests.RequestException as e:
            return FetchResult(url, "network_refused", detail=f"{e.__class__.__name__}: {e}"[:300])
        ctype = r.headers.get("content-type", "")
        head = r.content[:4000].decode("utf-8", errors="ignore").lower()
        if r.status_code in BLOCK_STATUS or (r.status_code >= 400 and any(m in head for m in BLOCK_MARKERS)):
            self._blocked_hosts.add(host)
            return FetchResult(url, "blocked", r.status_code, detail=f"HTTP {r.status_code}: site refused automated access; skipped")
        if r.status_code >= 400:
            return FetchResult(url, "http_error", r.status_code, detail=f"HTTP {r.status_code}")
        if r.status_code == 202 and not r.content:
            self._blocked_hosts.add(host)
            return FetchResult(url, "blocked", r.status_code, detail="HTTP 202 with empty body (bot challenge); skipped")
        if any(m in head for m in ("captcha", "cf-chl")):
            self._blocked_hosts.add(host)
            return FetchResult(url, "blocked", r.status_code, detail="challenge page detected; skipped")
        res = FetchResult(url, "ok", r.status_code, r.content, ctype)
        self._to_cache(res)
        return res
