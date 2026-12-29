"""leads."""
from __future__ import annotations


def register(subparsers):
    p = subparsers.add_parser("leads", help="print the ranked leads")
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--country", default=None)
    p.set_defaults(func=run)


def run(args):
    from ..pipeline import print_leads

    print_leads(args.top, args.country)
