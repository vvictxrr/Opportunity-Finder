"""Command line entry point.

    python -m pof.pipeline scan [--dry-run] [--offline] [--sources inbox,rss,...] [--method ai|rules]
    python -m pof.pipeline brief            # build PDF + DOCX briefing
    python -m pof.pipeline leads [--top 10] # print the ranked table
    python -m pof.pipeline eval             # precision/recall on data/eval
"""
from __future__ import annotations

import argparse
import json
import sys

from . import db
from .config import api_key, load_config
from .extractor import extract_pending
from .http import PoliteFetcher
from .leads import build_leads, load_watchlist
from .prefilter import passes
from .sources import crma, espi, grants, inbox, rss

SOURCES = {
    "inbox": inbox.collect,
    "espi": espi.collect,
    "polish_news": rss.collect_polish_news,
    "international": rss.collect_international,
    "crma": crma.collect,
    "grants": grants.collect,
}


def run_scan(sources=None, dry_run=False, offline=False, method=None, log=print) -> dict:
    cfg = load_config()
    con = db.connect()
    cur = con.execute("INSERT INTO runs(started_at, dry_run) VALUES (?,?)", (db.now(), int(dry_run)))
    run_id = cur.lastrowid
    con.commit()
    fetcher = PoliteFetcher(cfg, offline=offline)
    new_docs = 0
    for name in sources or SOURCES:
        log(f"[{name}] collecting ...")
        try:
            ids = SOURCES[name](con, fetcher, run_id, cfg)
        except Exception as e:  # one broken source must not stop the run
            db.log_source(con, run_id, name, "", "error", repr(e))
            log(f"[{name}] error: {e!r}")
            ids = []
        new_docs += len(ids)
        log(f"[{name}] {len(ids)} new/changed documents")
    # pre-filter everything not yet filtered or changed
    n_pass = 0
    for d in con.execute("SELECT id, title, text FROM documents").fetchall():
        ok, hits = passes(f"{d['title']}\n{d['text']}", cfg)
        con.execute("UPDATE documents SET prefilter_pass=?, prefilter_hits=? WHERE id=?",
                    (int(ok), json.dumps(hits, ensure_ascii=False), d["id"]))
        n_pass += ok
    con.commit()
    if method is None and api_key() is None:
        log("No ANTHROPIC_API_KEY found: using the rule-based extractor (quotes only, no translation).")
    stats = extract_pending(con, run_id, load_watchlist(cfg), dry_run=dry_run, method=method, cfg=cfg, log=log)
    con.execute("UPDATE runs SET finished_at=?, documents_new=?, documents_prefiltered=?, ai_calls=?, ai_cache_hits=?,"
                " input_tokens=?, output_tokens=?, cost_usd=?, notes=? WHERE id=?",
                (db.now(), new_docs, n_pass, stats["ai_calls"], stats["cache_hits"], stats["input_tokens"],
                 stats["output_tokens"], stats["cost_usd"], json.dumps(stats), run_id))
    con.commit()
    blocked = con.execute("SELECT status, COUNT(*) n FROM source_log WHERE run_id=? GROUP BY status", (run_id,)).fetchall()
    stats["source_status"] = {r["status"]: r["n"] for r in blocked}
    stats.update(run_id=run_id, new_documents=new_docs, prefilter_pass=n_pass)
    log(json.dumps(stats, indent=2))
    return stats


def print_leads(top=10):
    con = db.connect()
    leads = build_leads(con)
    print(f"{'#':>2}  {'Overall':>7} {'Fin':>5} {'Trd':>5} {'Proc':>5}  {'Lead':<55} Types / flags")
    for i, l in enumerate(leads[:top], 1):
        s = l["scores"]
        flags = ",".join(l.get("opportunity_types", []))
        if l.get("named_partner"):
            flags += " | PARTNER: " + l["named_partner"]
        if l.get("context_only"):
            flags += " | context"
        print(f"{i:>2}  {s['overall']['total']:>7} {s['financing']['total']:>5} {s['trading']['total']:>5} "
              f"{s['processing']['total']:>5}  {l['name'][:55]:<55} {flags}")
    return leads


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pof")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("--dry-run", action="store_true", help="collect and pre-filter, estimate AI cost, call no API")
    s.add_argument("--offline", action="store_true", help="use cached pages only")
    s.add_argument("--sources", default=",".join(SOURCES))
    s.add_argument("--method", choices=["ai", "rules"], default=None)
    b = sub.add_parser("brief")
    b.add_argument("--no-draft", action="store_true", help="omit the draft marking for this run")
    l = sub.add_parser("leads")
    l.add_argument("--top", type=int, default=10)
    e = sub.add_parser("eval")
    e.add_argument("--method", choices=["ai", "rules"], default="rules")
    args = ap.parse_args(argv)
    if args.cmd == "scan":
        run_scan(args.sources.split(","), dry_run=args.dry_run, offline=args.offline, method=args.method)
    elif args.cmd == "leads":
        print_leads(args.top)
    elif args.cmd == "brief":
        from .briefing.build import generate

        paths = generate(draft=False if args.no_draft else None)
        print("\n".join(str(p) for p in paths))
    elif args.cmd == "eval":
        from .evaluate import main as eval_main

        eval_main(method=args.method)
    return 0


if __name__ == "__main__":
    sys.exit(main())
