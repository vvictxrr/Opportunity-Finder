"""The "why it fits" paragraph, put together by code from accepted claims.

Every sentence names its evidence. The words come from the claims, from the
basis lines in config/scoring.yaml, or from the fixed phrases below. Nothing is
added, and nothing is praised."""
from __future__ import annotations

from .config import load_config

_LEVEL = {"register_filing": "register or filing", "full_document": "full document read", "news_article": "news article read",
          "search_summary": "search summary only, the page itself was not opened"}


def cite(c: dict) -> str:
    """(source, date, how strong)."""
    when = f"published {c['published_date']}" if c["published_date"] else f"read {c['accessed_date']}" if c["accessed_date"] else "no date"
    kind = {"inferred": "; our inference, not stated by the source",
            "unverified": "" if c["evidence_level"] == "search_summary" else "; not verified"}.get(c["label"], "")
    return f"({c['source_name'] or c['source_url'] or 'source not named'}, {when}; {_LEVEL[c['evidence_level']]}{kind})"


def _sentence(c: dict) -> str:
    text = " ".join((c["statement"] or c["quote_english"] or c["quote_original"]).split()).rstrip(". ")
    return f"{text} {cite(c)}." if text else ""


def _basis(name: str, business: str, rub: dict) -> str:
    from .scoring import families_of

    fams, _ = families_of([name], rub)
    for tier in rub["commodity_tables"].get(business, []):
        if fams & set(tier["families"]):
            return f"{tier['basis'].format(name=name, Name=name[:1].upper() + name[1:])} ({tier['source']})."
    return ""


def why_it_fits(opportunity: dict, claims: list[dict], cfg: dict | None = None, *, score=None, results=None, evidence=None) -> str:
    """Accepted claims only. `score`, `results` and `evidence` come from the
    scorer; without them only the claims the opportunity cites are used."""
    cfg = cfg or load_config()
    rub = cfg["rubric"]
    claims = [c for c in claims if c["status"] == "accepted"]
    if results is None:
        refs = opportunity.get("evidence_refs") or []
        cited = [c for c in claims if c["evidence_ref"] in refs and c["assertion"] == "asserted"]
        if not cited:
            return "No accepted evidence supports this opportunity yet."
        return " ".join(filter(None, map(_sentence, cited[:3])))

    allowed = {c["id"] for c in claims}
    out, seen = [], set()

    def say(c) -> None:
        if c and c["id"] in allowed and c["id"] not in seen and c["statement"] not in {x["statement"] for x in claims if x["id"] in seen and x["statement"]}:
            seen.add(c["id"])
            out.append(_sentence(c))

    # 1. The material, and why it matters to this business.
    fit = results["commodity_fit"][0].used
    if fit and fit.share > 0:
        say(fit.claim)
        out.append(_basis(fit.text, score.business, rub))
    # 2. The two claims that earn the most elsewhere.
    earned = []
    for c in score.criteria:
        total = sum(r.rule["points"] for r in results[c.key])
        earned += [(c.weight * r.rule["points"] / total * r.low, r.used.claim) for r in results[c.key]
                   if r.used and r.low > 0 and r.used.claim and not r.rule.get("need")
                   and not any("market" in s for s in r.rule["from"]) and r.used.claim["field"] not in rub["not_about_the_deal"]]
    for _, c in sorted((e for e in earned if e[1]["id"] not in seen), key=lambda e: -e[0])[:2]:
        say(c)
    # 3. The need: stated, or said plainly not to be.
    need = next((r for r in results["actionability"] if r.rule.get("need")), None)
    if need and need.used and need.used.share > 0:
        say(need.used.claim)
        if need.used.claim["label"] == "unverified":
            out.append("We have not verified that the company itself states a need.")
        elif need.used.share < 1 or need.used.claim["label"] != "stated":
            out.append("The company itself has not stated a need in the sources we used: we infer it.")
    elif need and need.used:
        out.append(f"A source indicates that there is no such need {cite(need.used.claim)}.")
    elif not (need and need.spent_on):
        out.append("No accepted source says that the company needs this.")
    if not out or not seen:
        out.insert(0, "No accepted evidence supports the fit yet.")
    out.append("The strongest reason against: " + _against(score, results, evidence, claims))
    return " ".join(filter(None, out))


def _against(score, results: dict, evidence, claims: list[dict]) -> str:
    """One reason, the most serious first."""
    by_id = {c["id"]: c for c in claims}

    def first(ids) -> str:
        c = next((by_id[i] for i in ids if i in by_id), None)
        return f" {cite(c)}" if c else ""

    order = {"stop": 0, "cap": 1, "hold": 2}
    gates = sorted((g for g in score.gates if g.outcome in order and g.key not in ("identity_confirmed", "document_read", "F-0")),
                   key=lambda g: (order[g.outcome], g.cap or 0))
    if gates:
        return gates[0].reason
    linked = next((g for g in score.gates if g.key == "insolvency" and g.reason.startswith("A linked party")), None)
    if linked:
        return linked.reason
    known, unknown = [], []
    for c in score.criteria:
        total = sum(r.rule["points"] for r in results[c.key])
        for r in results[c.key]:
            worth = c.weight * r.rule["points"] / total
            if r.used:
                known.append((worth * (1 - r.used.share), r))
            elif not r.rule.get("need") and not r.spent_on:           # the need has its own sentence
                unknown.append((worth, r))
    lost, worst = max(known, key=lambda t: t[0], default=(0, None))
    gap, missing = max(unknown, key=lambda t: t[0], default=(0, None))
    if worst and lost >= max(3.0, gap / 2):
        o = worst.used
        return f"{worst.rule['label'].lower()} counts against it: {o.text}{first([o.claim['id']]) if o.claim else ''}."
    if missing:
        why = f" ({missing.note})" if missing.note else ""
        return f"no usable evidence on {missing.rule['label'][:1].lower() + missing.rule['label'][1:]}{why}. The question to ask: {missing.rule['ask']}"
    if worst and lost > 0:
        return f"{worst.rule['label'].lower()} is not at its best: {worst.used.text}{first([worst.used.claim['id']]) if worst.used.claim else ''}."
    return "none found in the accepted evidence, which is not proof that there is none."
