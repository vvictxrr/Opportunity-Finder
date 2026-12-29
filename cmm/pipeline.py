"""Command line entry point.

    python -m cmm.pipeline scan                       # global mode: every enabled source and pack
    python -m cmm.pipeline scan --pack poland         # one country pack's sources (+ inbox)
    python -m cmm.pipeline scan --sources sec_edgar,newswires
    python -m cmm.pipeline scan --dry-run             # collect + pre-filter, estimate AI cost, call no API
    python -m cmm.pipeline extract                    # extract from cached documents only (e.g. after adding a key)
    python -m cmm.pipeline brief --country poland     # "[Country]: Critical Minerals and Metals Opportunities"
    python -m cmm.pipeline top10                      # global Top 10 leads one-pager
    python -m cmm.pipeline leads [--top 10] [--country PL]
    python -m cmm.pipeline sources                    # list configured sources and whether they are on
    python -m cmm.pipeline eval [--method rules|ai]
    python -m cmm.pipeline curated [--check]          # load the git-tracked country files

Commands live in cmm/commands/<module>.py and are found automatically.
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys

from . import commands, db, store
from .config import all_sources, load_config, pack_for
from .console import force_utf8
from .curated import CuratedError, sync_curated
from .extractor import extract_pending
from .http import PoliteFetcher
from .leads import build_leads, load_watchlist
from .prefilter import countries_mentioned, passes

MODULES = ("inbox", "rss", "listing", "single_page", "topic_pages", "asx", "lse", "canada", "jse", "sec_edgar",
           "newswires", "intl_news", "dev_finance", "trade_file", "comext", "comtrade", "krs", "vat", "ted", "bzp", "gpw",
           "eu_grants", "concessions", "crma", "sitemap_news")


def module_for(name: str):
    if name not in MODULES:
        raise ValueError(f"unknown source module '{name}'")
    return importlib.import_module(f".sources.{name}", __package__)


def select_sources(cfg, *, mode="global", pack=None, ids=None) -> list[dict]:
    """Source instances for a run. global: every enabled global source and every
    enabled pack's sources. pack: that pack's sources plus the inbox."""
    srcs = all_sources(cfg)
    if ids:
        wanted = set(ids)
        return [s for s in srcs if s["id"] in wanted]
    if mode == "pack":
        p = pack_for(cfg, pack or "")
        if p is None:
            raise SystemExit(f"No enabled country pack '{pack}'. Packs: {', '.join(x['slug'] for x in cfg['packs'].values())}")
        return [s for s in srcs if s["scope"] == f"pack:{p['slug']}" or s["id"] == "inbox"]
    return srcs


def prefilter_all(con, cfg) -> int:
    rows = []
    for d in con.execute("SELECT id, title, text, country FROM documents").fetchall():
        ok, hits = passes(f"{d['title']}\n{d['text']}", cfg)
        country = d["country"]
        if not country:
            found = countries_mentioned(f"{d['title']}\n{d['text'][:5000]}", cfg)
            country = found[0] if len(found) == 1 else country      # tag only when exactly one pack country is named
        rows.append((int(ok), json.dumps(hits, ensure_ascii=False), country, d["id"]))
    # Written in one go at the end: the database is locked for other programs from the first write.
    con.executemany("UPDATE documents SET prefilter_pass=?, prefilter_hits=?, country=? WHERE id=?", rows)
    con.commit()
    return sum(r[0] for r in rows)


def run_scan(sources=None, dry_run=False, offline=False, method=None, log=print, mode=None, pack=None,
             max_cost=None) -> dict:
    cfg = load_config()
    mode = "pack" if pack else (mode or cfg.get("default_mode", "global"))
    chosen = select_sources(cfg, mode=mode, pack=pack, ids=sources)
    con = db.connect()
    scope = ",".join(s["id"] for s in chosen)
    cur = con.execute("INSERT INTO runs(started_at, dry_run, mode, scope) VALUES (?,?,?,?)",
                      (db.now(), int(dry_run), mode if not sources else "sources", scope))
    run_id = cur.lastrowid
    con.commit()
    fetcher = PoliteFetcher(cfg, offline=offline)
    new_docs, n_pass, stats = 0, 0, {}
    try:
        for src in chosen:
            name, label = src["id"], src.get("label", src["id"])
            db.CURRENT_SOURCE.clear()
            db.CURRENT_SOURCE.update(id=name, country=src.get("country", "") if src["scope"] != "global" else "")
            enabled = src.get("enabled", True)
            ids = []
            if not enabled:
                db.log_source(con, run_id, label, "", "skipped_disabled", "enabled: false in config")
                log(f"[{name}] switched off in config")
            else:
                log(f"[{name}] collecting ...")
                try:
                    ids = module_for(src["module"]).collect(con, fetcher, run_id, cfg, src)
                except Exception as e:  # one broken source must not stop the run
                    con.rollback()
                    db.log_source(con, run_id, label, "", "error", repr(e))
                    log(f"[{name}] error: {e!r}")
                new_docs += len(ids)
                log(f"[{name}] {len(ids)} new/changed documents")
            if not offline:                  # an offline run says nothing about the source
                store.record_source_health(con, name, run_id=run_id, label=label, new_documents=len(ids), enabled=enabled)
        db.CURRENT_SOURCE.clear()
        load_curated_files(con, cfg, log)
        n_pass = prefilter_all(con, cfg)
        extract_pending(con, run_id, load_watchlist(cfg), dry_run=dry_run, method=method, cfg=cfg, log=log, stats=stats,
                        max_cost=max_cost)
    except BaseException as e:
        stats.setdefault("stopped", f"run broke off: {e!r}"[:300])
        raise
    finally:                             # the run is closed and its cost shown whatever happened
        db.CURRENT_SOURCE.clear()
        finish_run(con, run_id, stats, new_docs=new_docs, n_pass=n_pass)
    status = con.execute("SELECT status, COUNT(*) n FROM source_log WHERE run_id=? GROUP BY status", (run_id,)).fetchall()
    stats["source_status"] = {r["status"]: r["n"] for r in status}
    stats.update(run_id=run_id, mode=mode, new_documents=new_docs, prefilter_pass=n_pass)
    log(json.dumps(stats, indent=2))
    return stats


def load_curated_files(con, cfg, log) -> None:
    """The database is not in git, so rebuild its curated part on every run. A
    mistake in the files is reported and does not stop the run."""
    try:
        sync_curated(con, cfg)
    except CuratedError as e:
        log(f"Curated files NOT loaded; the last good version stays in the database:\n{e}")


def finish_run(con, run_id, stats, *, new_docs=0, n_pass=0):
    """Close the run. AI calls, tokens and cost are already on the row: each
    call adds its own as it is saved (store.record_ai_call)."""
    con.rollback()
    con.execute("UPDATE runs SET finished_at=?, documents_new=?, documents_prefiltered=?, ai_cache_hits=?, notes=?,"
                " extraction_method=?, documents_extracted=?, stopped_reason=? WHERE id=?",
                (db.now(), new_docs, n_pass, stats.get("cache_hits", 0), json.dumps(stats), stats.get("method", ""),
                 stats.get("processed", 0),
                 stats.get("stopped", "") or (f"AI skipped: {stats['ai_skipped']}" if stats.get("ai_skipped") else ""),
                 run_id))
    con.commit()


def run_extract(method=None, dry_run=False, log=print, recheck=False, **options) -> dict:
    """Extraction only, on documents already stored (no fetching). options: max_cost, limit, lang, read_all."""
    cfg = load_config()
    con = db.connect()
    run_id = con.execute("INSERT INTO runs(started_at, dry_run, mode, scope) VALUES (?,?,?,?)",
                         (db.now(), int(dry_run), "extract", "cached documents")).lastrowid
    con.commit()
    n_pass, stats = 0, {}
    try:
        load_curated_files(con, cfg, log)
        n_pass = prefilter_all(con, cfg)
        extract_pending(con, run_id, load_watchlist(cfg), dry_run=dry_run, method=method, cfg=cfg, log=log, stats=stats,
                        recheck=recheck, **options)
    except BaseException as e:
        stats.setdefault("stopped", f"run broke off: {e!r}"[:300])
        raise
    finally:
        finish_run(con, run_id, stats, n_pass=n_pass)
    log(json.dumps(stats, indent=2))
    return stats


def print_leads(top=10, country=None):
    con = db.connect()
    leads = build_leads(con, country=country)
    print(f"{'#':>2}  {'Overall':>7} {'Fin':>5} {'Trd':>5} {'Proc':>5}  {'Lead':<44} {'Ctry':<4} {'Listing':<18} Types / flags")
    for i, l in enumerate([x for x in leads if not x.get("context_only")][:top], 1):
        s = l["scores"]
        flags = ",".join(l.get("opportunity_types", []))
        if l.get("named_partner"):
            flags += " | PARTNER: " + l["named_partner"]
        listing = f"{l.get('exchange', '')}:{l.get('ticker', '')}" if l.get("ticker") else (l.get("exchange") or "")
        print(f"{i:>2}  {s['overall']['total']:>7} {s['financing']['total']:>5} {s['trading']['total']:>5} "
              f"{s['processing']['total']:>5}  {l['name'][:44]:<44} {l.get('country', ''):<4} {listing[:18]:<18} {flags}")
    return leads


def print_sources():
    cfg = load_config()
    for s in all_sources(cfg):
        print(f"{'ON ' if s.get('enabled', True) else 'off'}  {s['id']:<14} {s['module']:<12} {s['scope']:<14} {s.get('label', '')}")


def main(argv=None):
    force_utf8()
    ap = argparse.ArgumentParser(prog="cmm")
    commands.register_all(ap.add_subparsers(dest="cmd", required=True))
    args = ap.parse_args(argv)
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())
