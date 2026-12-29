"""curated: load the git-tracked country files into the database."""
from __future__ import annotations


def register(subparsers):
    p = subparsers.add_parser("curated", help="check the curated country files and load them into the database")
    p.add_argument("--check", action="store_true", help="check the files only; change nothing")
    p.set_defaults(func=run)


def run(args):
    from .. import curated, db
    from ..config import load_config

    cfg = load_config()
    try:
        if args.check:
            for pack in cfg["packs"].values():
                c = curated.load_curated(pack["dir"])
                print(f"{pack['slug']}: {len(c.entities)} entities, {len(c.evidence)} evidence, "
                      f"{len(c.opportunities)} opportunities: OK")
        else:
            print(curated.sync_curated(db.connect(), cfg))
    except curated.CuratedError as e:
        print(e)
        return 1
