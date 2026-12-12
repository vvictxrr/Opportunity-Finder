"""The inbox/ drop folder. Save any PDF, .txt, .md or .html file there.

Optional first lines in .txt/.md files set metadata:
    URL: https://...
    TITLE: ...
    DATE: 2026-03-24
    LANG: pl
    COUNTRY: PL
Without a URL line the document is cited as its file name."""
from __future__ import annotations

import hashlib

from .. import db
from ..config import resolve
from ..textextract import html_to_text, normalise, pdf_to_text

META_KEYS = ("URL", "TITLE", "DATE", "LANG", "COUNTRY")


def parse_text_file(raw: str) -> tuple[dict, str]:
    meta, lines = {}, raw.splitlines()
    i = 0
    while i < len(lines) and ":" in lines[i] and lines[i].split(":", 1)[0].strip().upper() in META_KEYS:
        k, v = lines[i].split(":", 1)
        meta[k.strip().upper()] = v.strip()
        i += 1
    return meta, normalise("\n".join(lines[i:]))


def collect(con, fetcher, run_id, cfg, src=None, folder=None):
    inbox = resolve(folder or cfg["paths"]["inbox_dir"])
    inbox.mkdir(parents=True, exist_ok=True)
    new_ids = []
    for f in sorted(inbox.iterdir()):
        if f.name.startswith(".") or f.name.lower() == "readme.md" or not f.is_file():
            continue
        suffix = f.suffix.lower()
        try:
            if suffix == ".pdf":
                meta, text = {}, pdf_to_text(f.read_bytes())
            elif suffix in (".html", ".htm"):
                title, text = html_to_text(f.read_text(encoding="utf-8", errors="replace"))
                meta = {"TITLE": title}
            elif suffix in (".txt", ".md"):
                meta, text = parse_text_file(f.read_text(encoding="utf-8", errors="replace"))
            else:
                continue
        except Exception as e:
            db.log_source(con, run_id, "inbox", str(f), "parse_error", repr(e))
            continue
        url = meta.get("URL") or f"file://inbox/{f.name}"
        sha = hashlib.sha256(text.encode()).hexdigest()
        doc_id, is_new = db.upsert_document(con, url=url, source="inbox", source_type="inbox",
                                            title=meta.get("TITLE") or f.stem, published=meta.get("DATE", ""),
                                            lang=meta.get("LANG", ""), text=text, sha256=sha,
                                            country=meta.get("COUNTRY", "").upper())
        db.log_source(con, run_id, "inbox", url, "ok", f.name)
        if is_new:
            new_ids.append(doc_id)
    return new_ids
