"""brief, email, digest and top10."""
from __future__ import annotations

from pathlib import Path


def _written(command):
    """Windows does not let us replace a file that Word or a PDF reader has open. Say so in plain words."""
    def run(args):
        try:
            return command(args)
        except PermissionError as e:
            name = Path(e.filename).name if e.filename else "the last report"
            raise SystemExit(f"{name} could not be written. It is probably open in Word or a PDF reader. Close it there, then make the report again.") from None
    return run


def register(subparsers):
    b = subparsers.add_parser("brief", help="country briefing (PDF and Word) and its email version")
    b.add_argument("--country", default="poland", help="pack name or country code/name, e.g. poland, AU, Canada")
    b.add_argument("--no-draft", action="store_true", help="omit the draft marking for this run")
    b.set_defaults(func=_written(brief))
    e = subparsers.add_parser("email", help="only the email version of the country briefing (text and Word)")
    e.add_argument("--country", default="poland")
    e.add_argument("--no-draft", action="store_true")
    e.set_defaults(func=_written(email))
    d = subparsers.add_parser("digest", help="weekly digest: new leads, changed signals, new tenders")
    d.add_argument("--since", default=None, help="first day to include, e.g. 2026-12-22. Default: seven days ago")
    d.add_argument("--no-draft", action="store_true")
    d.set_defaults(func=_written(digest))
    t = subparsers.add_parser("top10", help="global Top 10 one-pager")
    t.add_argument("--no-draft", action="store_true")
    t.set_defaults(func=_written(top10))


def brief(args):
    from ..briefing.build import generate

    print("\n".join(str(p) for p in generate(country=args.country, draft=False if args.no_draft else None)))


def email(args):
    from ..briefing.build import generate_email

    print("\n".join(str(p) for p in generate_email(country=args.country, draft=False if args.no_draft else None)))


def digest(args):
    from datetime import date

    from .. import db
    from ..briefing.digest import weekly_digest
    from ..config import load_config

    try:
        since = date.fromisoformat(args.since) if args.since else None
    except ValueError:
        raise SystemExit(f"--since must be a date such as 2026-12-22, not {args.since!r}") from None
    print("\n".join(str(p) for p in weekly_digest(db.connect(), load_config(), since=since, draft=False if args.no_draft else None)))


def top10(args):
    from ..briefing.top10 import generate_top10

    print("\n".join(str(p) for p in generate_top10(draft=False if args.no_draft else None)))
