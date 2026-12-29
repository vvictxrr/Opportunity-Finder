"""brief and top10."""
from __future__ import annotations


def register(subparsers):
    b = subparsers.add_parser("brief", help="country briefing (PDF and Word)")
    b.add_argument("--country", default="poland", help="pack name or country code/name, e.g. poland, AU, Canada")
    b.add_argument("--no-draft", action="store_true", help="omit the draft marking for this run")
    b.set_defaults(func=brief)
    t = subparsers.add_parser("top10", help="global Top 10 one-pager")
    t.add_argument("--no-draft", action="store_true")
    t.set_defaults(func=top10)


def brief(args):
    from ..briefing.build import generate

    print("\n".join(str(p) for p in generate(country=args.country, draft=False if args.no_draft else None)))


def top10(args):
    from ..briefing.top10 import generate_top10

    print("\n".join(str(p) for p in generate_top10(draft=False if args.no_draft else None)))
