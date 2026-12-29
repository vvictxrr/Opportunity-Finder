"""EU strategic projects under the Critical Raw Materials Act.

The Commission's page holds only links; the projects are in PDF annexes called
"List of projects". Each annex is kept for good once fetched. The site refused a
second PDF after five seconds, so config/sources.yaml sets 30 seconds for it.
Projects in the pack's country become one document each."""
from __future__ import annotations

import re

from .. import db
from ..textextract import pdf_to_text
from .base import links_on_page, store_text


def projects(text: str) -> list[tuple[int, str]]:
    """[(number, text)] from an annex: '(12) Name is an ongoing recycling project in Poland. ...'"""
    flat = re.sub(r"\s+", " ", re.sub(r"\n\s*EN\s+\d*\s*EN\b[^\n]*", " ", text))
    out, want = [], 1
    marks = list(re.finditer(r"\((\d{1,3})\) (?=[\w\"“„])", flat))
    picked = []
    for m in marks:                                  # numbers must run 1, 2, 3...: "(2) Article 3" in a footnote does not
        if int(m.group(1)) == want:
            picked.append(m)
            want += 1
    for a, b in zip(picked, picked[1:] + [None]):
        out.append((int(a.group(1)), flat[a.end():b.start() if b else len(flat)].strip()[:1500]))
    return out


def in_country(project: str, country_name: str) -> bool:
    """The country named after 'project in', not one that only appears in a company's name."""
    m = re.search(r"\bprojects? in (.{3,200}?)\.\s", project + " ")
    return bool(m and re.search(rf"\b{re.escape(country_name)}\b", m.group(1)))


def collect(con, fetcher, run_id, cfg, src):
    label, country = src.get("label", "CRMA strategic projects"), src.get("country", "")
    name, new_ids = (cfg["packs"].get(country) or {}).get("name", country), []
    res = fetcher.get(src["page"])
    db.log_source(con, run_id, label, src["page"], res.status, res.detail)
    if not res.ok:
        return []
    annexes = [href for href, text in links_on_page(res.text, src["page"])
               if re.search(src.get("link_text", "list of projects"), text, re.I) and "/document/download/" in href]
    if not annexes:
        db.log_source(con, run_id, label, src["page"], "parse_error", "no 'List of projects' links on the page")
    for url in annexes:
        res = fetcher.get(url, cache_hours=24 * 365)
        if not res.ok:
            db.log_source(con, run_id, label, url, res.status, res.detail)
            continue
        found = projects(pdf_to_text(res.content))
        here = [(n, t) for n, t in found if in_country(t, name)]
        for n, t in here:
            doc_id, is_new = store_text(con, run_id, url=f"{url}#project-{n}", source=label, source_type="policy", lang="en",
                                        title=t.split(" is an ")[0][:200], text=t, country=country)
            if is_new:
                new_ids.append(doc_id)
        db.log_source(con, run_id, label, url, res.status if found else "parse_error", f"{len(found)} projects in the list, {len(here)} in {name}")
    return new_ids
