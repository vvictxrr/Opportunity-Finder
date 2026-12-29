"""score: score every opportunity and keep a copy of the ranking, to show moves later."""
from __future__ import annotations


def register(subparsers):
    p = subparsers.add_parser("score", help="load the checked files, score every opportunity and store the ranking")
    p.set_defaults(func=run)


def run(args):
    from .. import db, store
    from ..config import load_config
    from ..pipeline import load_curated_files
    from ..scoring import score_opportunities
    from ..ui import snapshots
    from .leads import print_table

    cfg, con = load_config(), db.connect()
    load_curated_files(con, cfg, print)
    if snapshots.save(con, cfg, "score") is None:
        print("There are no opportunities to score.")
        return 1
    print_table(score_opportunities(con, cfg), {o["id"]: o for o in store.list_opportunities(con)}, cfg)
    print("The ranking was stored.")
