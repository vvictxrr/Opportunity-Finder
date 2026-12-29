"""extract and eval."""
from __future__ import annotations


def register(subparsers):
    x = subparsers.add_parser("extract", help="read documents already stored (no fetching)")
    x.add_argument("--method", choices=["ai", "rules"], default=None)
    x.add_argument("--dry-run", action="store_true")
    x.add_argument("--recheck", action="store_true", help="run the claim checker again on saved AI replies; costs nothing")
    x.set_defaults(func=extract)
    e = subparsers.add_parser("eval", help="precision and recall on the labelled documents")
    e.add_argument("--method", choices=["ai", "rules"], default="rules")
    e.set_defaults(func=evaluate)


def extract(args):
    from ..pipeline import run_extract

    run_extract(method="ai" if args.recheck else args.method, dry_run=args.dry_run, recheck=args.recheck)


def evaluate(args):
    from ..evaluate import main

    main(method=args.method)
