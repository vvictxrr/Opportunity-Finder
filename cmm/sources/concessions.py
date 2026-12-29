"""Polish exploration licences: the climate ministry's monthly map files.

LIMIT: these files hold licences to look for and assess deposits, and pending
applications. Licences to MINE are only in PDF maps and are not read, so a
company missing here may still be mining. Applications name no applicant.

The page of each month has an unpredictable address, so links are followed from
the index: newest year, then newest month, then the file called shp.zip."""
from __future__ import annotations

import io
import re
import struct
import zipfile
from datetime import date

from .. import db
from ..prefilter import fold
from .base import entity_index, links_on_page, match_id, store_text
from .registers import upsert

MONTHS = ("styczen", "luty", "marzec", "kwiecien", "maj", "czerwiec", "lipiec", "sierpien", "wrzesien", "pazdziernik",
          "listopad", "grudzien")
NOTE = "Covers exploration licences and applications only. Mining licences are not in this source."
MAX_UNPACKED = 50_000_000


def read_dbf(data: bytes) -> list[dict]:
    """Rows of a dBase table (the attribute part of a shapefile), as text."""
    count, header, width = struct.unpack("<IHH", data[4:12])
    fields, pos = [], 32
    while data[pos] != 0x0D:
        fields.append((data[pos:pos + 11].split(b"\0")[0].decode("ascii", "replace"), data[pos + 16]))
        pos += 32
    rows = []
    for i in range(count):
        rec = data[header + i * width:header + (i + 1) * width]
        if len(rec) < width or rec[:1] == b"*":        # cut off, or marked as deleted
            continue
        row, at = {}, 1
        for name, size in fields:
            row[name] = rec[at:at + size].decode("utf-8", "replace").strip()
            at += size
        rows.append(row)
    return rows


def read_zip(content: bytes) -> tuple[str, list[dict]]:
    """(date of the file, rows for the concessions table)"""
    rows, day = [], ""
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        for info in z.infolist():
            name = info.filename.replace("\\", "/")
            if not name.lower().endswith(".dbf"):
                continue
            if info.file_size > MAX_UNPACKED:
                raise ValueError(f"{name}: unpacked size is too large")
            stamp = re.search(r"\d{4}-\d\d-\d\d", name)
            day = max(day, stamp.group(0) if stamp else "")
            for r in read_dbf(z.read(info)):
                if "NAZWA_KONC" in r:
                    d = r.get("DATA_DECYZ", "")
                    rows.append({"kind": "licence", "number": r.get("NR_KONC", ""), "name": r["NAZWA_KONC"],
                                 "activity": r.get("RODZAJ_KON", ""), "mineral": r.get("KOPALINA", ""), "operator": r.get("PRZEDSIEBI", ""),
                                 "decision_date": f"{d[:4]}-{d[4:6]}-{d[6:]}" if re.fullmatch(r"\d{8}", d) else ""})
                elif "NAZWA_WN" in r:
                    rows.append({"kind": "application", "number": "", "name": r["NAZWA_WN"], "activity": r.get("RODZAJ_WN", ""),
                                 "mineral": r.get("KOPALINA", ""), "operator": "", "decision_date": ""})
    return day, [r for r in rows if r["name"]]


def newest_year(links) -> str | None:
    years = [(int(m.group(1)), href) for href, text in links if (m := re.fullmatch(r"\s*rok\s+(20\d\d)\s*", text or "", re.I))]
    return max(years)[1] if years else None


def newest_month(links) -> str | None:
    months = [(MONTHS.index(fold(text).split()[0]), href) for href, text in links
              if text and fold(text).split() and fold(text).split()[0] in MONTHS and len(text.split()) <= 2]
    return max(months)[1] if months else None


def find_file(links) -> str | None:
    return next((href for href, text in links if "/attachment/" in href and "shp" in (text or "").lower()), None)


def collect(con, fetcher, run_id, cfg, src):
    label, url = src.get("label", "Exploration licences"), src["index_url"]
    for what, pick in (("year page", newest_year), ("month page", newest_month), ("map file", find_file)):
        res = fetcher.get(url)
        if not res.ok:
            db.log_source(con, run_id, label, url, res.status, res.detail)
            return []
        page, url = url, pick(links_on_page(res.text, url))
        if not url:
            db.log_source(con, run_id, label, page, "parse_error", f"no link to the newest {what} on this page")
            return []
    res = fetcher.get(url)
    if not res.ok:
        db.log_source(con, run_id, label, url, res.status, res.detail)
        return []
    try:
        day, rows = read_zip(res.content)
    except (ValueError, IndexError, struct.error, zipfile.BadZipFile) as e:
        db.log_source(con, run_id, label, url, "parse_error", repr(e))
        return []
    index, today, new_ids = entity_index(con, cfg), date.today().isoformat(), []
    for r in rows:
        eid = match_id(index, r["operator"], country=src.get("country", "")) if r["operator"] else ""
        upsert(con, "concessions", "kind,number,name", {**r, "entity_id": eid, "first_seen": day, "last_seen": day,
                                                        "source_url": url, "accessed_date": today}, keep=("first_seen",))
        if r["kind"] != "licence":
            continue
        # No "stage: exploration" claim is made: it would describe the licence, not the company.
        # One document per licence. The text holds no file date, so an unchanged licence is not read again.
        text = (f"Koncesja nr {r['number']} \"{r['name']}\" na {r['activity']}. Kopalina: {r['mineral']}."
                f" Przedsiębiorca: {r['operator']}." + (f" Data decyzji: {r['decision_date']}." if r["decision_date"] else ""))
        doc_id, is_new = store_text(con, run_id, url=f"{src['index_url']}#koncesja-{r['number'] or fold(r['name'])}", source=label,
                                    source_type="register", lang="pl", title=f"Exploration licence {r['number']}: {r['name']}",
                                    text=text, published=r["decision_date"], country=src.get("country", ""))
        if is_new:
            new_ids.append(doc_id)
    n = sum(r["kind"] == "licence" for r in rows)
    db.log_source(con, run_id, label, url, res.status, f"file of {day}: {n} exploration licences, {len(rows) - n} applications. {NOTE}")
    return new_ids
