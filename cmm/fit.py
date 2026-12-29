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
    return f"({c['source_name'] or c['source_url'] or 'source not named'}, {when}; {_LEVEL[c['evidence_level']]}{kind}{f"; about {c['about']}" if c.get('about') else ''})"


def _sentence(c: dict) -> str:
    text = " ".join((c["statement"] or c["quote_english"] or c["quote_original"]).split()).rstrip(". ")
    return f"{text} {cite(c)}." if text else ""


def _basis(name: str, business: str, rub: dict) -> str:
    from .scoring import families_of

    fams, _ = families_of([name], rub)
    for tier in rub["commodity_tables"].get(business, []):
        if fams & set(tier["families"]):
            fam = sorted(fams & set(tier["families"]))[0]
            words = {**rub["listed_as"], **(rub["listed_as_xcelsior"] if business == "xcelsior" else {})}
            listed = words.get(fam, fam)
            about = "" if name.lower() == listed else f" What is proposed here concerns {name}."
            return f"{tier['basis'].format(listed=listed)} ({tier['source']}).{about}"
    b = rub["businesses"][business]
    return f"{b['label']} {b['purpose']} ({b['purpose_source']})." if "purpose_source" in b else ""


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
    out, seen, said = [], set(), set()

    def say(c) -> None:
        if c and c["id"] in allowed and c["id"] not in seen and (c["statement"] or c["id"]) not in said:
            seen.add(c["id"])
            said.add(c["statement"] or c["id"])
            out.append(_sentence(c))

    fit = results["commodity_fit"][0].used
    need = next((r for r in results["actionability"] if r.rule.get("need")), None)
    needed = need.used if need and need.used and need.used.share > 0 else None
    own_need = bool(needed and needed.share == 1 and needed.claim["label"] == "stated" and needed.claim["role"] in ("own", "project"))
    # 1. What the company needs, in its own words, or else what it does with the material.
    if own_need:
        say(needed.claim)
    if fit:
        say(fit.claim)
    earned = []
    for c in score.criteria:
        total = sum(r.rule["points"] for r in results[c.key])
        earned += [(c.weight * r.rule["points"] / total * r.low, r.used.claim) for r in results[c.key]
                   if r.used and r.low > 0 and r.used.claim and not any("market" in s for s in r.rule["from"])
                   and r.used.claim["field"] not in rub["not_about_the_deal"]]
    for _, c in sorted((e for e in earned if e[1]["id"] not in seen), key=lambda e: (-e[0], e[1]["id"]))[:1 if own_need else 2]:
        say(c)
    if not seen:
        out.append("No accepted evidence supports the fit yet.")
    if opportunity.get("not_recommended"):
        out.append(f"We advise against this. {opportunity['not_recommended'].strip()}")
        return " ".join(filter(None, out))
    # 2. Why the material suits this business.
    if fit and fit.share > 0:
        out.append(_basis(fit.text, score.business, rub))
    # 3. What is missing.
    gaps = []
    for c in score.criteria:
        total = sum(r.rule["points"] for r in results[c.key])
        gaps += [(c.weight * r.rule["points"] / total, r) for r in results[c.key] if not r.used and not r.spent_on and not r.rule.get("need")
                 and r.rule["from"][0].get("input") != "country" and not any("market" in s for s in r.rule["from"])]
    asks = [r.rule["ask"] for _, r in sorted(gaps, key=lambda g: -g[0])[:2]]
    if not own_need:
        spent = need and need.spent_on
        seeks = rub["businesses"][score.business]["seeks"]
        out.append(f"The need is not stated: no source we read says {'separately ' if spent else ''}that the company is {seeks}.")
    if asks:
        out.append("Still to find out: " + " ".join(asks))
    against, about = _against(score, results, evidence, claims, rub, own_need)
    out.append("The strongest reason against: " + against)
    # A warning that also earned points as a need is always named as a risk too.
    also = next((c for k, c in evidence.risks if k.get("always") and c["id"] in allowed and c["id"] not in about), None) if evidence else None
    if also:
        out.append(f"Also against it: {_sentence(also)}")
    return " ".join(filter(None, out))


def _against(score, results: dict, evidence, claims: list[dict], rub: dict, own_need: bool) -> tuple[str, list[int]]:
    """One reason, the most serious first, and the claims it rests on. Facts from sources come before our own ratings. A gap in our knowledge is not presented as a fault of the lead."""
    by_id = {c["id"]: c for c in claims}
    order = {"stop": 0, "cap": 1, "hold": 2}
    gates = sorted((g for g in score.gates if g.outcome in order and g.key not in ("identity_confirmed", "document_read", "commercial_reason", "F-0")),
                   key=lambda g: (order[g.outcome], g.cap or 0))
    if gates:
        return gates[0].reason, gates[0].claim_ids
    risk = evidence.main_risk if evidence else None
    for c in [risk] * bool(risk) + ([c for _, c in evidence.risks] if evidence else []):
        if c["id"] in by_id:
            return _sentence(c), [c["id"]]
    used = [r for rs in results.values() for r in rs if r.used and r.used.claim]
    if used and all(r.used.claim["label"] != "stated" for r in used):
        return "the case rests on our own inference or on unverified claims. No source we read states it.", []
    known = []
    for c in score.criteria:
        total = sum(r.rule["points"] for r in results[c.key])
        known += [(c.weight * r.rule["points"] / total * (1 - r.used.share), r) for r in results[c.key] if r.used and r.used.share < 0.5]
    if known:
        r = max(known, key=lambda t: t[0])[1]
        o = r.used
        words = rub["against"].get(r.rule["id"], rub["against"]["default"]).format(label=r.rule["label"].lower(), value=o.text)
        ours = any("market" in s for s in r.rule["from"])
        ours = ours or r.rule["id"] in ("T1", "X1")                     # the lists are the group's, not the source's
        return f"{words}{'' if ours or not o.claim else ' ' + cite(o.claim)}.", []
    if not own_need:
        return "nothing we read shows that the company wants this.", []
    return "none of our scoring rules counts against it. Read the evidence list before relying on that.", []
