"""SEC EDGAR (United States), through the SEC's official APIs.

* data.sec.gov/submissions/CIK##########.json lists each watchlist company's
  recent filings (companies with a `sec_cik` in the watchlist, which covers
  US issuers and Canadian or Australian companies that file 6-Ks or 40-Fs).
* For each recent filing of a configured form, the filing index is read and
  the press-release exhibit (EX-99) is stored, or the main document if none.

The SEC asks automated clients to identify themselves in the User-Agent and to
stay under 10 requests a second; the fetcher sends the configured User-Agent
(plus http.contact_email if you set one) and waits between requests."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta

from .. import db
from .base import store_fetched

SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
INDEX = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/index.json"
DOC = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{name}"


def recent_filings(sub: dict, forms: list[str], since: date, limit: int) -> list[dict]:
    r = sub.get("filings", {}).get("recent", {})
    out = []
    for i, form in enumerate(r.get("form", [])):
        if form not in forms:
            continue
        d = datetime.strptime(r["filingDate"][i], "%Y-%m-%d").date()
        if d < since:
            continue
        out.append({"form": form, "date": r["filingDate"][i], "acc": r["accessionNumber"][i],
                    "primary": r["primaryDocument"][i], "desc": r.get("primaryDocDescription", [""] * (i + 1))[i]})
        if len(out) >= limit:
            break
    return out


def pick_documents(index: dict) -> list[str]:
    items = [it["name"] for it in index.get("directory", {}).get("item", [])]
    ex99 = [n for n in items if "ex99" in n.lower().replace("-", "").replace("_", "") and n.lower().endswith((".htm", ".html", ".txt"))]
    return ex99[:2]


def collect(con, fetcher, run_id, cfg, src):
    from ..leads import load_watchlist

    companies = [l for l in load_watchlist(cfg) if str(l.get("sec_cik", "")).strip().isdigit()]
    if not companies:
        db.log_source(con, run_id, "SEC EDGAR", "", "no_items", "no watchlist company has a sec_cik")
        return []
    forms = list(src.get("forms", ["8-K", "6-K"]))
    since = date.today() - timedelta(days=int(src.get("lookback_days", 120)))
    new_ids = []
    for lead in companies:
        cik = int(lead["sec_cik"])
        url = SUBMISSIONS.format(cik=cik)
        res = fetcher.get(url)
        db.log_source(con, run_id, f"SEC {lead['name']}", url, res.status, res.detail)
        if not res.ok:
            continue
        sub = json.loads(res.content)
        tickers, exchanges = sub.get("tickers") or [""], sub.get("exchanges") or [""]
        for f in recent_filings(sub, forms, since, int(src.get("max_filings_per_company", 4))):
            acc = f["acc"].replace("-", "")
            names = []
            if f["form"] in ("8-K", "6-K"):
                ires = fetcher.get(INDEX.format(cik=cik, acc=acc))
                if ires.ok:
                    names = pick_documents(json.loads(ires.content))
                else:
                    db.log_source(con, run_id, f"SEC {lead['name']}", ires.url, ires.status, ires.detail)
            names = names or [f["primary"]]
            for name in names:
                doc_id, is_new = store_fetched(
                    con, fetcher, run_id, url=DOC.format(cik=cik, acc=acc, name=name), source=f"SEC EDGAR ({f['form']})",
                    source_type="filing", lang="en", title=f"{sub.get('name', lead['name'])} {f['form']} {f['date']}"
                    + (f": {f['desc']}" if f.get("desc") else ""), published=f["date"], cfg=cfg,
                    country=lead.get("country", ""), exchange=exchanges[0] or "", ticker=tickers[0] or "")
                if doc_id and is_new:
                    new_ids.append(doc_id)
    return new_ids
