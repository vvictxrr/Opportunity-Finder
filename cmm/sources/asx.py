"""ASX company announcements (Australia).

ASX's General Conditions allow free access for private, personal use; using
announcements commercially needs ASX's express written authority. So this
module does nothing unless `commercial_use_authorised: true` is set in
config.yaml (do that only once the authority, or a licensed feed, exists).

When enabled it reads each watchlist company's public announcement list
(headline, date, page count) and stores one short document per announcement.
It never accepts the terms page that guards the announcement PDFs on the
user's behalf, so the PDFs themselves are not fetched."""
from __future__ import annotations

from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import db
from .base import store_text


def parse_listing(html: str, base_url: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for tr in soup.find_all("tr"):
        a = tr.find("a", href=True)
        tds = tr.find_all("td")
        if not a or "displayAnnouncement" not in a["href"] or len(tds) < 2:
            continue
        date = " ".join(tds[0].get_text(" ", strip=True).split())
        headline = " ".join(a.get_text(" ", strip=True).split())
        # the link text ends with "<n> pages <size>"
        for marker in (" pages ", " page "):
            if marker in f" {headline} ":
                headline = headline.split(marker.strip())[0].rsplit(" ", 1)[0].strip()
                break
        out.append({"date": date, "headline": headline, "url": urljoin(base_url, a["href"])})
    return out


def collect(con, fetcher, run_id, cfg, src):
    if not src.get("commercial_use_authorised"):
        db.log_source(con, run_id, src.get("label", "ASX"), "https://www.asx.com.au/legal/general_conditions.htm",
                      "skipped_terms", "ASX terms require written authority for commercial use; set "
                      "commercial_use_authorised: true only once that authority exists")
        return []
    from ..leads import load_watchlist

    companies = [l for l in load_watchlist(cfg) if l.get("exchange", "").upper().startswith("ASX") and l.get("ticker")]
    new_ids = []
    for lead in companies[: int(src.get("max_companies_per_run", 20))]:
        ticker = lead["ticker"].split(".")[0]
        url = src["listing_url"].format(ticker=ticker)
        res = fetcher.get(url)
        db.log_source(con, run_id, f"ASX {ticker}", url, res.status, res.detail)
        if not res.ok:
            continue
        for item in parse_listing(res.text, url):
            text = (f"{lead['name']} (ASX: {ticker}) company announcement released {item['date']}: "
                    f"{item['headline']}.")
            doc_id, is_new = store_text(con, run_id, url=item["url"], source=f"ASX {ticker}",
                                        source_type="filing_headline", lang="en", title=item["headline"],
                                        text=text, published=item["date"], exchange="ASX", ticker=ticker)
            if doc_id and is_new:
                new_ids.append(doc_id)
    return new_ids
