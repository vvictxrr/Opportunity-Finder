"""scan and sources."""
from __future__ import annotations


def register(subparsers):
    s = subparsers.add_parser("scan", help="collect documents, then read them")
    s.add_argument("--dry-run", action="store_true", help="collect and pre-filter, estimate AI cost, call no API")
    s.add_argument("--offline", action="store_true", help="use cached pages only")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--global", dest="global_mode", action="store_true", help="every enabled source and pack (default)")
    g.add_argument("--pack", help="one country pack, e.g. poland")
    g.add_argument("--sources", help="comma-separated source ids (see `sources`)")
    s.add_argument("--method", choices=["ai", "rules"], default=None)
    s.set_defaults(func=scan)
    subparsers.add_parser("sources", help="list configured sources").set_defaults(func=sources)


def scan(args):
    from ..pipeline import run_scan

    run_scan(args.sources.split(",") if args.sources else None, dry_run=args.dry_run, offline=args.offline,
             method=args.method, mode="global" if args.global_mode else None, pack=args.pack)


def sources(args):
    from ..pipeline import print_sources

    print_sources()
