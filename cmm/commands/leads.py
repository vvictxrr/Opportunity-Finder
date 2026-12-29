"""leads: the ranked opportunities, or the old lead list with --old."""
from __future__ import annotations


def register(subparsers):
    p = subparsers.add_parser("leads", help="print the ranked opportunities, scored for each business")
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--country", default=None)
    p.add_argument("--id", default=None, help="show one opportunity in full: every rule, gate and flag")
    p.add_argument("--weight", action="append", default=[], metavar="CRITERION=NUMBER",
                   help="try another weight for this run only, for example deal_size=25. Can be repeated")
    p.add_argument("--old", action="store_true", help="the old lead list (watchlist and scans)")
    p.set_defaults(func=run)


def run(args):
    if args.old:
        from ..pipeline import print_leads

        print_leads(args.top, args.country)
        return None
    from .. import db, store
    from ..config import country_code, load_config
    from ..scoring import score_opportunities

    cfg = load_config()
    try:
        weights = {k.strip(): float(v) for k, _, v in (w.partition("=") for w in args.weight)}
        con = db.connect()
        scores = score_opportunities(con, cfg, weights=weights)
    except ValueError as e:
        print(f"error: {e}")
        return 2
    opps = {o["id"]: o for o in store.list_opportunities(con)}
    if not opps:
        print("No opportunities are loaded yet. Run: python -m cmm.pipeline curated\nThe old lead list: python -m cmm.pipeline leads --old")
        return None
    if args.id:
        found = [s for s in scores if s.opportunity_id == args.id]
        if not found:
            print(f"error: no opportunity {args.id!r}")
            return 2
        print_detail(found[0], opps[args.id], cfg)
        return None
    if args.country:
        code = country_code(cfg, args.country)
        scores = [s for s in scores if opps[s.opportunity_id]["country"] == code]
    print_table(scores[:args.top], opps, cfg)
    return None


def print_table(scores, opps: dict, cfg: dict) -> None:
    print("Points out of 100. Low counts what is not known as nothing, high counts it as full. Weights are proposals.")
    print(f"{'#':>3} {'Range':>7} {'Low':>5} {'High':>5}  {'Best for':<12} {'Trd':>5} {'Xcel':>5} {'Fine':>5} {'AST':>5}  {'Main list':<9} Opportunity")
    for s in scores:
        by = {b.business: b.low for b in s.businesses}
        print(f"{s.rank or '-':>3} {f'{s.rank_low}-{s.rank_high}' if s.rank else '-':>7} {s.low:>5} {s.high:>5}  {s.best_business:<12} {by['trading']:>5} {by['xcelsior']:>5} "
              f"{by['finetech']:>5} {by['ast']:>5}  {'yes' if s.main_list else 'held' if s.rank else 'advise no':<9} {opps[s.opportunity_id]['title']}")
    print("Range: best and worst rank when the weights move by 25%. For every rule: leads --id OPPORTUNITY_ID")


def print_detail(s, opp: dict, cfg: dict) -> None:
    rub = cfg["rubric"]
    print(f"{opp['title']}  [{s.opportunity_id}]\n{f'Rank {s.rank} (range {s.rank_low} to {s.rank_high})' if s.rank else 'Not ranked: we advise against it'}. Score {s.low} to {s.high}, best for "
          f"{rub['businesses'][s.best_business]['label']}. Rubric {s.rubric_version}.")
    print("Main list: yes" if s.main_list else "Held off the main list:\n  - " + "\n  - ".join(s.held_because))
    print(f"\n{s.why_it_fits}\n")
    for b in s.businesses:
        print(f"{rub['businesses'][b.business]['label']}: {b.low} to {b.high}. {b.band}")
        for c in b.criteria:
            print(f"  {c.label:<22} {c.low:>5.1f} to {c.high:>4.1f} of {c.weight:>4.1f}  {c.reason}")
        for g in b.gates:
            print(f"  [{g.outcome.replace('_', ' ')}{f' {g.cap:g}' if g.cap is not None else ''}] {g.label}: {g.reason}")
    for title, rows in (("Flags", s.flags), ("Ask next", s.unknowns), ("About linked companies (not this company's own facts)", s.linked_facts), ("History (not scored)", s.history)):
        if rows:
            print(f"\n{title}:\n  - " + "\n  - ".join(rows))
