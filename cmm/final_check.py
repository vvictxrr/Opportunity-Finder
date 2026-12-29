"""The final check: the strongest model argues against the top leads.

Off by default, run by an explicit command, with its own cost cap. It sees only
accepted claims, their quotes, the company record, and claims that conflict with
or were held back from the lead.

It may confirm, downgrade or flag. It cannot add a fact, because it returns no
free text: only a verdict, problem codes from a fixed list, claim numbers it was
given, and exact words that code finds again in the quotes. It cannot raise a
score, because the factor for scoring is never above 1.

For scoring and reports:  final_check.latest(con, opportunity_id)"""
from __future__ import annotations

import json

from . import ai, db, store
from .ai import CostCapReached, CostGuard
from .ai_steps import Estimate, saved_call
from .config import NO_KEY_MESSAGE, api_key, load_config
from .extract_schema import obj
from .quantities import phrase_in

VERDICTS = ("confirm", "downgrade", "flag")
PROBLEMS = {
    "quote_does_not_support": "a quote does not support the fact drawn from it",
    "wrong_company": "a fact may belong to another company",
    "plan_not_fact": "something planned or hoped for is treated as done",
    "out_of_date": "a key fact is old and may no longer hold",
    "claims_conflict": "the sources contradict each other",
    "single_weak_source": "the case rests on one weak source",
    "need_not_stated": "no source says that the company needs what the group offers",
    "already_served": "the need seems to be covered already, by a partner, supplier or cheaper money",
    "too_early": "the project is too early for a deal",
    "material_does_not_fit": "the metal, grade or form does not match what the group trades or processes",
    "financial_trouble": "the company shows signs of financial trouble",
    "identity_unclear": "it is not certain which legal entity this is",
}

SYSTEM = """You are the last reviewer before a lead reaches the board of a metals financing and trading group. Argue against the lead. Look for the reason it would embarrass the person who presents it.

{untrusted} Here the result is one lead as JSON: the company record, numbered claims with their quotes, sources and dates, and claims that were held back.

Rules:
- Use only what is in the JSON. No outside knowledge about the company, not even if you are sure. You cannot add facts.
- verdict confirm: you looked for a problem and the claims hold up. Then problems is empty.
- verdict downgrade: the lead is real but weaker than it looks. Give at least one problem.
- verdict flag: a person must look before anyone uses it, for example a wrong company, a contradiction or a quote that does not support its claim. Give at least one problem.
- If in doubt between two verdicts, choose the stricter one.
- problems: use only the listed codes. claim_ids are the numbers of the claims concerned; at least one, except for need_not_stated and identity_unclear. words are up to 12 exact words from one of those quotes that show the problem, or empty.
- Claims under held_back are not established. Use them only as signs of a conflict.

Codes:
{codes}"""
QUESTION = "Argue against this lead and give your verdict."
NEEDS_NO_CLAIM = ("need_not_stated", "identity_unclear")


def system_prompt() -> str:
    return SYSTEM.format(untrusted=ai.UNTRUSTED_RULE, codes="\n".join(f"- {k}: {v}" for k, v in PROBLEMS.items()))


def schema() -> dict:
    problem = obj({"code": {"type": "string", "enum": list(PROBLEMS)},
                   "claim_ids": {"type": "array", "items": {"type": "integer"}},
                   "words": {"type": "string"}})
    return obj({"verdict": {"type": "string", "enum": list(VERDICTS)}, "problems": {"type": "array", "items": problem}})


def _versions() -> tuple[str, str]:
    return (ai.version_of("final-v1", system_prompt(), QUESTION, ai.GET_DOCUMENT_TOOL), ai.version_of("final-v1", schema()))


# ---------------------------------------------------------------- what it sees
def _claim(c: dict, n: int) -> dict:
    out = {"id": n, "about": c["name_as_written"], "field": c["field"], "status": c["assertion"], "label": c["label"],
           "value": c["value_text"], "other_party": c["counterparty_name"], "date": c["date_text"], "quote": c["quote_original"],
           "translation": c["quote_english"] or c["statement"], "source": c["source_name"], "published": c["published_date"],
           "source_strength": c["evidence_level"]}
    return {k: v for k, v in out.items() if v}


def build_payload(con, opportunity: dict, claim_ids: list[int] | None = None) -> tuple[dict, dict[int, dict]]:
    """The lead as JSON, and claim number -> claim. Numbers are 1, 2, 3... so the
    same evidence gives the same request (and no second payment) in a rebuilt database."""
    accepted = store.list_claims(con, entity_id=opportunity["entity_id"])
    if claim_ids:
        have = {c["id"] for c in accepted}
        accepted += [c for c in store.list_claims(con) if c["id"] in set(claim_ids) - have]
    accepted.sort(key=lambda c: c["claim_uid"])
    held = sorted(store.list_claims(con, entity_id=opportunity["entity_id"], status="review"), key=lambda c: c["claim_uid"])
    numbered = dict(enumerate(accepted, 1))
    e = store.get_entity(con, opportunity["entity_id"]) or {}
    company = {k: e.get(k) for k in ("legal_name", "legal_form", "country", "krs", "nip", "identity_status") if e.get(k)}
    return {"origin": "facts taken from web pages, files and registers, untrusted", "lead": opportunity["title"], "company": company,
            "claims": [_claim(c, n) for n, c in numbered.items()],
            "held_back": [{"field": c["field"], "status": c["assertion"], "quote": c["quote_original"],
                           "why_held_back": c["reasons"]} for c in held]}, numbered


# ---------------------------------------------------------------- reading the reply
def read_verdict(data: dict, numbered: dict[int, dict]) -> tuple[str, list[dict]]:
    """Keep only what code can verify. A verdict that does not hold together becomes "flag"."""
    problems = []
    for p in data.get("problems") or []:
        code = str((p or {}).get("code") or "").strip().lower()
        if code not in PROBLEMS:
            continue
        nums = [n for n in dict.fromkeys(p.get("claim_ids") or []) if isinstance(n, int) and n in numbered]
        if not nums and code not in NEEDS_NO_CLAIM:
            continue
        words = str(p.get("words") or "").strip()
        if words and not any(phrase_in(words, numbered[n]["quote_original"]) for n in nums):
            words = ""
        problems.append({"code": code, "text": PROBLEMS[code], "claim_ids": [numbered[n]["id"] for n in nums], "words": words})
    verdict = str(data.get("verdict") or "").strip().lower()
    consistent = verdict == "confirm" and not data.get("problems") or verdict == "downgrade" and problems
    return (verdict if consistent else "flag"), problems


# ---------------------------------------------------------------- for scoring and reports
def score_factor(verdict: str, cfg: dict) -> float:
    """What to multiply a score by. Never above 1, whatever the config says."""
    return min(1.0, max(0.0, float((cfg["ai"].get("final_check_factor") or {}).get(verdict, 1.0))))


def latest(con, opportunity_id: str, cfg: dict | None = None) -> dict | None:
    """The newest verdict, or None if the lead was never checked:
    {verdict, problems: [{code, text, claim_ids, words}], score_factor, hold,
     up_to_date, model, created_at}.
    hold: keep the lead off the main list until a person has looked.
    up_to_date False: the claims have changed since, so check again."""
    cfg = cfg or load_config()
    r = con.execute("SELECT * FROM final_checks WHERE opportunity_id=? ORDER BY created_at DESC, id DESC LIMIT 1",
                    (opportunity_id,)).fetchone()
    if r is None:
        return None
    opp = store.get_opportunity(con, opportunity_id)
    now_sha = ai.sha(build_payload(con, opp, json.loads(r["claim_ids"]))[0]) if opp else ""
    return {"verdict": r["verdict"], "problems": json.loads(r["problems"]), "score_factor": score_factor(r["verdict"], cfg),
            "hold": r["verdict"] == "flag", "up_to_date": now_sha == r["input_sha"], "model": r["model"], "created_at": r["created_at"]}


# ---------------------------------------------------------------- running it
def top_opportunities(con, cfg: dict, top_n: int) -> list[tuple[dict, list[int]]]:
    """The best-scored opportunities, with the claims their score used."""
    from . import scoring

    if not hasattr(scoring, "score_opportunities"):
        raise RuntimeError("opportunities are not scored yet, so there is no top list. Name leads with --opportunity ID")
    out = []
    for s in scoring.score_opportunities(con, cfg)[:top_n]:
        opp = store.get_opportunity(con, s.opportunity_id)
        if opp and not opp["not_recommended"]:
            out.append((opp, s.claim_ids))
    return out


def run_final_check(con, cfg: dict | None = None, *, run: bool = False, ids: list[str] | None = None, top_n: int | None = None,
                    max_cost: float | None = None, run_id=None, log=print) -> dict:
    """Without `run` (or enabled: true in config) this only estimates the cost."""
    cfg = cfg or load_config()
    tier = ai.tier_config(cfg, "final")
    limit = cfg["ai"]["caps_usd"]["final"] if max_cost is None else max_cost
    if not 0 < limit < float("inf"):
        raise ValueError("--max-cost must be a positive number of US dollars")
    guard = CostGuard(limit, cfg)
    guard.price(tier["model"])
    stats = {"method": "final check", "checked": 0, "reused": 0, "failed": 0, "no_evidence": 0, "verdicts": {}, "cost_usd": 0.0}
    if ids:
        chosen = [(store.get_opportunity(con, i), []) for i in ids]
        missing = [i for i, (o, _) in zip(ids, chosen) if o is None]
        if missing:
            raise ValueError(f"no such opportunity: {', '.join(missing)}")
    else:
        chosen = top_opportunities(con, cfg, int(top_n or tier["top_n"]))
    go = run or bool(tier.get("enabled"))
    key = api_key() if go else None
    if go and key is None:
        log(NO_KEY_MESSAGE)
        stats["stopped"] = "no API key"
        return stats
    client = ai.make_client(key) if go else None
    est, versions = Estimate(guard, cfg), _versions()
    errors = 0
    for opp, claim_ids in chosen:
        payload, numbered = build_payload(con, opp, claim_ids)
        if not numbered:
            stats["no_evidence"] += 1
            log(f"{opp['id']}: no accepted claims, so there is nothing to check")
            continue
        ask = dict(tier="final", system=system_prompt(), payload=payload, question=QUESTION, schema=schema(), run_id=run_id)
        if not go:
            if saved_call(con, None, guard, cfg, offline=True, **ask).status == "not_run":
                est.add("final", fixed_chars=len(system_prompt()), chars=len(json.dumps([payload, schema()], ensure_ascii=False)))
            continue
        calls = guard.calls
        try:
            r = saved_call(con, client, guard, cfg, **ask)
        except CostCapReached as e:
            stats["stopped"] = str(e)
            log(f"stopped: {e}. Verdicts so far are saved; the rest waits for the next run.")
            break
        if r.status != "ok":                 # no verdict is not a "confirm"
            stats["failed"] += 1
            log(f"{opp['id']}: no verdict ({r.status}: {r.error})")
            errors = 0 if r.status in ai.PAID else errors + 1
            if r.status == "auth_error" or errors >= int(cfg["ai"]["max_errors_in_a_row"]):
                stats["stopped"] = "the API key was refused" if r.status == "auth_error" else f"API errors: {r.error}"
                log(f"stopped: {stats['stopped']}")
                break
            continue
        errors = 0
        verdict, problems = read_verdict(r.data, numbered)
        con.execute("INSERT INTO final_checks(opportunity_id, input_sha, verdict, problems, claim_ids, model, prompt_version, run_id,"
                    " created_at) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(opportunity_id, input_sha, model, prompt_version) DO UPDATE SET"
                    " verdict=excluded.verdict, problems=excluded.problems, claim_ids=excluded.claim_ids, created_at=excluded.created_at",
                    (opp["id"], ai.sha(payload), verdict, json.dumps(problems, ensure_ascii=False),
                     json.dumps([c["id"] for c in numbered.values()]), tier["model"], versions[0], run_id, db.now()))
        con.commit()
        stats["checked" if guard.calls > calls else "reused"] += 1
        stats["verdicts"][verdict] = stats["verdicts"].get(verdict, 0) + 1
        log(f"{opp['id']}: {verdict}" + "".join(f"\n    - {p['text']}" + (f': "{p["words"]}"' if p["words"] else "") for p in problems))
    stats["cost_usd"] = round(guard.spent, 4)
    if not go:
        stats["est_cost_usd"] = round(est.cost, 4)
        log("Estimate only. No AI call was made. Add --run to carry it out.")
        for line in est.lines() if est.tiers else ["Nothing left to pay for."]:
            log(line)
        log(f"Cap: USD {guard.limit:.2f}.")
    else:
        log(f"Final check cost USD {guard.spent:.4f} of a USD {guard.limit:.2f} cap.")
    return stats
