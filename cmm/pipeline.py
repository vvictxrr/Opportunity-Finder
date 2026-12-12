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
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys

from . import db
from .config import all_sources, api_key, load_config, pack_for
from .extractor import extract_pending
from .http import PoliteFetcher
from .leads import build_leads, load_watchlist
from .prefilter import countries_mentioned, passes

MODULES = ("inbox", "rss", "listing", "single_page", "topic_pages", "asx", "lse", "canada", "jse", "sec_edgar",
           "newswires", "intl_news", "dev_finance")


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
    n_pass = 0
    for d in con.execute("SELECT id, title, text, country FROM documents").fetchall():
        ok, hits = passes(f"{d['title']}\n{d['text']}", cfg)
        con.execute("UPDATE documents SET prefilter_pass=?, prefilter_hits=? WHERE id=?",
                    (int(ok), json.dumps(hits, ensure_ascii=False), d["id"]))
        if not d["country"]:
            found = countries_mentioned(f"{d['title']}\n{d['text'][:5000]}", cfg)
            if len(found) == 1:  # tag only when exactly one pack country is named
                con.execute("UPDATE documents SET country=? WHERE id=?", (found[0], d["id"]))
        n_pass += ok
    con.commit()
    return n_pass


def run_scan(sources=None, dry_run=False, offline=False, method=None, log=print, mode=None, pack=None) -> dict:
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
    new_docs = 0
    for src in chosen:
        name = src["id"]
        db.CURRENT_SOURCE.clear()
        db.CURRENT_SOURCE.update(id=name, country=src.get("country", "") if src["scope"] != "global" else "")
        if not src.get("enabled", True):
            db.log_source(con, run_id, src.get("label", name), "", "skipped_disabled", "enabled: false in config")
            log(f"[{name}] switched off in config")
            continue
        log(f"[{name}] collecting ...")
        try:
            ids = module_for(src["module"]).collect(con, fetcher, run_id, cfg, src)
        except Exception as e:  # one broken source must not stop the run
            db.log_source(con, run_id, src.get("label", name), "", "error", repr(e))
            log(f"[{name}] error: {e!r}")
            ids = []
        new_docs += len(ids)
        log(f"[{name}] {len(ids)} new/changed documents")
    db.CURRENT_SOURCE.clear()
    n_pass = prefilter_all(con, cfg)
    stats = extract_pending(con, run_id, load_watchlist(cfg), dry_run=dry_run, method=method, cfg=cfg, log=log)
    finish_run(con, run_id, stats, new_docs=new_docs, n_pass=n_pass)
    status = con.execute("SELECT status, COUNT(*) n FROM source_log WHERE run_id=? GROUP BY status", (run_id,)).fetchall()
    stats["source_status"] = {r["status"]: r["n"] for r in status}
    stats.update(run_id=run_id, mode=mode, new_documents=new_docs, prefilter_pass=n_pass)
    log(json.dumps(stats, indent=2))
    return stats


def finish_run(con, run_id, stats, *, new_docs=0, n_pass=0):
    con.execute("UPDATE runs SET finished_at=?, documents_new=?, documents_prefiltered=?, ai_calls=?, ai_cache_hits=?,"
                " input_tokens=?, output_tokens=?, cost_usd=?, notes=?, extraction_method=?, documents_extracted=?,"
                " stopped_reason=? WHERE id=?",
                (db.now(), new_docs, n_pass, stats.get("ai_calls", 0), stats.get("cache_hits", 0),
                 stats.get("input_tokens", 0), stats.get("output_tokens", 0), stats.get("cost_usd", 0.0),
                 json.dumps(stats), stats.get("method", ""), stats.get("processed", 0),
                 stats.get("stopped", "") or (f"AI skipped: {stats['ai_skipped']}" if stats.get("ai_skipped") else ""),
                 run_id))
    con.commit()


def run_extract(method=None, dry_run=False, log=print) -> dict:
    """Extraction only, on documents already stored (no fetching)."""
    cfg = load_config()
    con = db.connect()
    run_id = con.execute("INSERT INTO runs(started_at, dry_run, mode, scope) VALUES (?,?,?,?)",
                         (db.now(), int(dry_run), "extract", "cached documents")).lastrowid
    con.commit()
    n_pass = prefilter_all(con, cfg)
    stats = extract_pending(con, run_id, load_watchlist(cfg), dry_run=dry_run, method=method, cfg=cfg, log=log)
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
    ap = argparse.ArgumentParser(prog="cmm")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("--dry-run", action="store_true", help="collect and pre-filter, estimate AI cost, call no API")
    s.add_argument("--offline", action="store_true", help="use cached pages only")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--global", dest="global_mode", action="store_true", help="every enabled source and pack (default)")
    g.add_argument("--pack", help="one country pack, e.g. poland")
    g.add_argument("--sources", help="comma-separated source ids (see `sources`)")
    s.add_argument("--method", choices=["ai", "rules"], default=None)
    x = sub.add_parser("extract", help="extract from cached documents (no fetching)")
    x.add_argument("--method", choices=["ai", "rules"], default=None)
    x.add_argument("--dry-run", action="store_true")
    b = sub.add_parser("brief")
    b.add_argument("--country", default="poland", help="pack name or country code/name, e.g. poland, AU, Canada")
    b.add_argument("--no-draft", action="store_true", help="omit the draft marking for this run")
    t = sub.add_parser("top10")
    t.add_argument("--no-draft", action="store_true")
    l = sub.add_parser("leads")
    l.add_argument("--top", type=int, default=10)
    l.add_argument("--country", default=None)
    sub.add_parser("sources")
    e = sub.add_parser("eval")
    e.add_argument("--method", choices=["ai", "rules"], default="rules")
    args = ap.parse_args(argv)
    if args.cmd == "scan":
        run_scan(args.sources.split(",") if args.sources else None, dry_run=args.dry_run, offline=args.offline,
                 method=args.method, mode="global" if args.global_mode else None, pack=args.pack)
    elif args.cmd == "extract":
        run_extract(method=args.method, dry_run=args.dry_run)
    elif args.cmd == "leads":
        print_leads(args.top, args.country)
    elif args.cmd == "sources":
        print_sources()
    elif args.cmd == "brief":
        from .briefing.build import generate

        paths = generate(country=args.country, draft=False if args.no_draft else None)
        print("\n".join(str(p) for p in paths))
    elif args.cmd == "top10":
        from .briefing.top10 import generate_top10

        paths = generate_top10(draft=False if args.no_draft else None)
        print("\n".join(str(p) for p in paths))
    elif args.cmd == "eval":
        from .evaluate import main as eval_main

        eval_main(method=args.method)
    return 0


if __name__ == "__main__":
    sys.exit(main())
