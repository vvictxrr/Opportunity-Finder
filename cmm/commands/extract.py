"""extract, eval and final-check."""
from __future__ import annotations

import json

from ..spending import add_yes, paid_run


def register(subparsers):
    x = subparsers.add_parser("extract", help="read documents already stored (no fetching)")
    x.add_argument("--method", choices=["ai", "rules"], default=None)
    x.add_argument("--dry-run", action="store_true", help="show documents, tokens and cost for each AI step; spends nothing")
    x.add_argument("--limit", type=int, default=None, metavar="N", help="read at most N documents")
    x.add_argument("--lang", default="", help="only documents in this language, e.g. pl")
    _max_cost(x)
    x.add_argument("--read-all", action="store_true", help="read documents even if the cheap first pass says they are not relevant")
    x.add_argument("--recheck", action="store_true", help="run the claim checker again on saved AI replies; costs nothing")
    x.set_defaults(func=extract)
    e = subparsers.add_parser("eval", help="compare what was read with the hand-labelled documents; writes docs/EVAL.md")
    e.add_argument("--method", choices=["ai", "rules"], default="rules")
    e.add_argument("--check", action="store_true", help="only check the label files for mistakes")
    e.add_argument("--dry-run", action="store_true", help="estimate the AI cost; spends nothing")
    e.add_argument("--split", choices=["dev", "test"], default="")
    e.add_argument("--lang", default="")
    _max_cost(e)
    e.set_defaults(func=evaluate)
    f = subparsers.add_parser("final-check", help="the strongest AI model argues against the top leads (estimate only without --run)")
    f.add_argument("--run", action="store_true", help="carry it out and spend money")
    f.add_argument("--top", type=int, default=None, help="how many of the best leads (default: config/ai.yaml)")
    f.add_argument("--opportunity", action="append", metavar="ID", help="check this lead only; may be repeated")
    _max_cost(f)
    f.set_defaults(func=final_check)


def _max_cost(parser):
    parser.add_argument("--max-cost", type=float, default=None, metavar="USD", help="AI spending cap for this run (default: config/ai.yaml)")
    add_yes(parser)


def extract(args):
    from ..pipeline import run_extract

    with paid_run(not (args.dry_run or args.recheck) and args.method != "rules", "scan", args.max_cost, args.yes):
        return _plain(lambda: run_extract(method="ai" if args.recheck else args.method, dry_run=args.dry_run, recheck=args.recheck,
                                          max_cost=args.max_cost, limit=args.limit, lang=args.lang, read_all=args.read_all))


def evaluate(args):
    from ..evaluate import main

    with paid_run(args.method == "ai" and not (args.dry_run or args.check), "scan", args.max_cost, args.yes):
        return _plain(lambda: main(method=args.method, split=args.split, lang=args.lang, dry_run=args.dry_run, check=args.check,
                                   max_cost=args.max_cost))


def final_check(args):
    from .. import db
    from ..ai import tier_config
    from ..config import load_config
    from ..final_check import run_final_check

    def go():
        con = db.connect()
        run_id = con.execute("INSERT INTO runs(started_at, dry_run, mode, scope) VALUES (?,?,'final check','')",
                             (db.now(), int(not args.run))).lastrowid
        con.commit()
        stats = {}
        try:
            stats = run_final_check(con, run=args.run, ids=args.opportunity, top_n=args.top, max_cost=args.max_cost, run_id=run_id)
        finally:
            con.execute("UPDATE runs SET finished_at=?, notes=?, stopped_reason=? WHERE id=?",
                        (db.now(), json.dumps(stats), stats.get("stopped", ""), run_id))
            con.commit()
    with paid_run(args.run or bool(tier_config(load_config(), "final").get("enabled")), "final", args.max_cost, args.yes):
        return _plain(go)


def _plain(work):
    """A wrong option or label gives one clear message, not a traceback."""
    try:
        work()
    except (ValueError, RuntimeError) as e:
        print(f"Error: {e}")
        return 1
