"""Builds a country briefing ("[Country]: Critical Minerals and Metals
Opportunities") once, as a list of blocks, and hands it to the PDF and Word
renderers. Works for any country: wording specific to a country comes from its
pack (config/countries/<pack>/pack.yaml -> briefing); anything a pack leaves
out falls back to the generic text here.

Every factual sentence carries a numbered citation that resolves to the
Sources list. Narrative text is assembled from the watchlist / policy /
extraction data; it does not add facts of its own."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from .. import db
from ..calculator import DealInputs, breakeven_shortfall, run_deal, sensitivity
from ..config import country_code, country_name, load_config, pack_for, resolve
from ..extract_schema import OPPORTUNITY_LABELS, SIGNALS, STAGE_LABELS
from ..leads import build_leads, load_policy

PART_LABEL = {"financing": "Financing arm", "trading": "Trading JV", "processing": "Processing business"}
SIGNAL_LABEL = {
    "raising_capital": "Raising capital", "funding_gap": "Funding gap stated", "grant_received": "Grant received",
    "seeking_offtake": "Seeking offtake / trading partner", "seeking_feedstock": "Seeking feedstock",
    "seeking_investor": "Seeking investor / partner", "buys_target_commodity": "Buys the JV's commodities",
    "production_within_24m": "Production within 24 months",
    "feasibility_study_completed": "Feasibility study (PFS/DFS) completed",
    "offtake_signed": "Offtake already signed", "existing_debt_or_prepayment": "Existing debt or prepayment",
}

GENERIC_FIT_INTROS = {
    "financing": "Producers or future producers of metals on the financing arm's list that need capital, or will need buyers.",
    "trading": "Users of chrome ore or chromite, manganese, ferroalloys, coal, antimony and magnesium, and producers whose "
               "output the JV could buy. Purchasing signals inferred from what a plant makes are labelled as such.",
    "processing": "All entries are 'to assess': fit with ultra-fine oxide recovery and ore sorting depends on mineralogy, "
                  "which is rarely published.",
}


class Sources:
    """Numbered source registry. The same URL always gets the same number."""

    def __init__(self):
        self.items: list[dict] = []
        self._idx: dict[str, int] = {}

    def cite(self, ev: dict) -> int:
        url = ev.get("url") or ev.get("source", "unknown")
        if url not in self._idx:
            self.items.append({"url": url, "source": ev.get("source", ""), "title": ev.get("title", ""),
                               "basis": ev.get("basis", ""), "captured": ev.get("captured", ""),
                               "uncertain": bool(ev.get("url_uncertain"))})
            self._idx[url] = len(self.items)
        elif ev.get("url_uncertain") is False:
            pass
        return self._idx[url]

    def tag(self, evs) -> str:
        nums = sorted({self.cite(e) for e in evs})
        return "[" + ", ".join(str(n) for n in nums) + "]" if nums else ""


def _ev_by_id(lead):
    return {e["id"]: e for e in lead.get("evidence", []) if "id" in e}


def _fits_text(lead) -> str:
    s = lead["scores"]
    parts = [PART_LABEL[p] for p in ("financing", "trading", "processing") if s[p]["total"] >= 30]
    return ", ".join(parts) or PART_LABEL[s["overall"]["best_fit"]]


def _types_text(lead) -> str:
    return ", ".join(OPPORTUNITY_LABELS[t] for t in lead.get("opportunity_types", []))


def _signal_lines(lead, src: Sources) -> list[str]:
    out = []
    for key in SIGNALS:
        s = lead["signals"].get(key) or {}
        if not s.get("value"):
            continue
        tag = src.tag(s.get("evidence", []))
        amt = f" ({s['amount']})" if s.get("amount") else ""
        if s.get("counterparty") and key in ("offtake_signed", "existing_debt_or_prepayment"):
            amt = f" ({s['counterparty']}{', ' + s['amount'] if s.get('amount') else ''})"
        inf = " (inferred from the evidence, not stated)" if s.get("inferred") else ""
        out.append(f"{SIGNAL_LABEL[key]}{amt}{inf} {tag}")
    return out


def _evidence_lines(lead, src: Sources, limit=6) -> list[str]:
    lines = []
    for e in lead.get("evidence", [])[:limit]:
        lines.append(f"{e['claim']} {src.tag([e])}")
    for d in lead.get("documents", [])[:3]:
        for key, s in lead["signals"].items():
            for ev in s.get("evidence", []):
                if ev.get("kind") == "document" and ev.get("url") == d["url"]:
                    q = ev["quote_original"]
                    tr = f" (English: {ev['quote_english']})" if ev.get("quote_english") and ev["quote_english"] != q else ""
                    lines.append(f"“{q}”{tr} {src.tag([ev])}")
    return lines


def illustrative_deal(cfg) -> tuple[DealInputs, dict]:
    d = cfg["briefing"]["illustrative_deal"]
    inp = DealInputs(advance=d["advance_usd"], interest_rate=d["interest_rate"], arrangement_fee=d["arrangement_fee"],
                     production_tpy=(d["production_tpy"],), offtake_share=d["offtake_share"],
                     base_price_usd_t=d["base_price_usd_t"], trading_margin_usd_t=d["trading_margin_usd_t"],
                     offtake_years=d["offtake_years"], repayment_years=d["repayment_years"])
    res = run_deal(inp)
    return inp, {"result": res, "breakeven": breakeven_shortfall(inp),
                 "sens": sensitivity(inp, shortfalls=(0.0, 0.2, 0.3, 0.4, 0.5), margins=(0.0, 4.0, 8.0, 12.0))}


def _listing_text(l) -> str:
    t = l.get("listing", "") or "unknown"
    if not l.get("listing_confirmed") and "unconfirm" not in t and t != "unknown":
        t += " (unconfirmed)"
    if l.get("listing_note"):
        t += f". {l['listing_note']}"
    return t


def _pct(x):
    return "n/a" if x is None else f"{x * 100:.1f}%"


def _cite_evs(item: dict, leads: list[dict], policy: dict) -> list[dict]:
    """Resolve a pack risk item's `cite` list to evidence dicts, in a stable order."""
    evs = []
    for c in item.get("cite") or []:
        if "policy" in c:
            sec = next((s for s in policy.get("sections", []) if s.get("id") == c["policy"]), None)
            if sec:
                a, b = (c.get("points") or [None, None]) + [None] * (2 - len(c.get("points") or []))
                evs += sec["points"][slice(a, b)]
    lead_cites = {c["lead"]: c.get("evidence", "last") for c in item.get("cite") or [] if "lead" in c}
    for l in leads:  # lead order, as the briefing lists them
        if l["id"] not in lead_cites:
            continue
        want = lead_cites[l["id"]]
        evs += l["evidence"][-1:] if want == "last" else [e for e in l["evidence"] if e.get("id") == want]
    return evs


def _builtin_risk(name, leads, candidates, policy, src) -> str | None:
    if name == "data_gaps":
        low = [l["name"] for l in candidates if l.get("confidence") == "low"]
        return ("Data gaps: facts were captured from search summaries; capacities, volumes and purchasing data are missing "
                f"for most buyers. Low-confidence entries: {', '.join(low) or 'none'}.")
    if name == "inferred":
        inferred = [l["name"] for l in candidates if any(s.get("inferred") for s in l["signals"].values() if s.get("value"))]
        return (f"Inferred purchasing: for {len(inferred)} buyers the purchase of the JV's commodities is inferred from what the "
                "plant makes (e.g. magnesia-chrome refractories need chrome ore), not from a stated contract.")
    if name == "offtake_tied":
        tied = [l for l in candidates if l["signals"].get("offtake_signed", {}).get("value")]
        if not tied:
            return None
        names = "; ".join(f"{l['name']}{' (' + l['named_partner'] + ')' if l.get('named_partner') else ''}" for l in tied)
        evs = [e for l in tied for e in l["signals"]["offtake_signed"]["evidence"]]
        return f"Offtake already committed: {names}. Any offer must fit around these contracts. {src.tag(evs)}"
    if name == "existing_debt":
        lent = [l for l in candidates if l["signals"].get("existing_debt_or_prepayment", {}).get("value")]
        if not lent:
            return None
        evs = [e for l in lent for e in l["signals"]["existing_debt_or_prepayment"]["evidence"]]
        return (f"Existing lenders: {', '.join(l['name'] for l in lent)} already carry debt, prepayment, stream or royalty "
                f"financing that would rank ahead of new money. {src.tag(evs)}")
    return None


DEFAULT_RISKS = [{"builtin": "data_gaps"}, {"builtin": "inferred"}, {"builtin": "offtake_tied"}, {"builtin": "existing_debt"}]


def build_blocks(leads=None, cfg=None, country: str = "PL") -> tuple[list, Sources, dict]:
    cfg = cfg or load_config()
    bc = cfg["briefing"]
    code = country_code(cfg, country)
    cname = country_name(cfg, code)
    pack = pack_for(cfg, code) or {}
    bp = pack.get("briefing") or {}
    if leads is None:
        con = db.connect()
        leads = build_leads(con, cfg, country=code)
    policy = load_policy(cfg, code) or {"sections": []}
    src = Sources()
    B: list = []
    candidates = [l for l in leads if not l.get("context_only")]
    top5 = candidates[: bc["top_n_summary"]]
    profiles = candidates[: bc["top_n_profiles"]]
    methods = {d.get("method") for l in leads for d in l.get("documents", [])}
    n_doc_leads = sum(1 for l in leads if l.get("documents"))
    captured = (policy.get("defaults") or {}).get("captured") or max(
        (e.get("captured", "") for l in leads for e in l.get("evidence", [])), default="")

    # ---- Title + summary -------------------------------------------------
    B.append(("title", bp.get("title") or bc["title_template"].format(country=cname)))
    B.append(("subtitle", f"Briefing note, {date.today():%d %B %Y}"))
    B.append(("h1", "1. Summary"))
    B.append(("p", f"This note screens {cname} for commercial openings for the group's three businesses: financing of "
                   "critical-metal producers against long-term offtake, trading of chrome ore, manganese ore, coal, vanadium, "
                   "antimony and magnesium, and recovery of fine oxide minerals from tailings and fines. "
                   f"It covers {len(leads)} companies, projects and sites, each scored separately for the three businesses "
                   "with a points system set out in section 3. The five highest-scoring opportunities are below."))
    rows = []
    for i, l in enumerate(top5, 1):
        rows.append([str(i), l["name"], _fits_text(l), f"{l['scores']['overall']['total']:.0f}", l.get("next_step", "")])
    B.append(("table", ["#", "Opportunity", "Fits", "Score", "Suggested next step"], rows, [0.04, 0.25, 0.17, 0.07, 0.47]))
    for part, blurb in (("financing", "Financing arm"), ("trading", "Trading JV"), ("processing", "Processing business")):
        fits = sorted([l for l in candidates if l["scores"][part]["total"] >= 30],
                      key=lambda l: l["scores"][part]["total"], reverse=True)
        names = ", ".join(l["name"].split(" (")[0] for l in fits[:4]) or "none"
        extra = (bp.get("part_notes") or {}).get(part, "")
        B.append(("p", f"{blurb}: {len(fits)} fits. Strongest: {names}.{extra}"))
    B.append(("note", "Evidence status: every fact in this draft comes from public web sources captured on "
                      f"{captured}. Most were read as search-result summaries, not full "
                      "articles, because the build machine could not reach the publishers directly. Sources marked † were "
                      "matched to a claim by the researcher rather than pinned by the search tool. "
                      + ("No document was processed by the AI extractor in this run. " if "ai" not in methods else "")
                      + "Verify each point against its source before sending."))

    # ---- Why <country> now ------------------------------------------------
    B.append(("pagebreak",))
    B.append(("h1", f"2. Why {cname} now"))
    if not policy.get("sections"):
        where = f"config/countries/{pack['slug']}/policy.yaml" if pack else "a country pack's policy.yaml"
        B.append(("p", f"No sourced policy or funding points have been captured for {cname} yet. Add them to {where} "
                       "and regenerate this note."))
    for sec in policy.get("sections", []):
        B.append(("h3", sec["title"]))
        B.append(("bullets", [f"{p['text']} {src.tag([p])}" for p in sec["points"]]))

    # ---- Opportunities by group fit -------------------------------------
    if policy.get("sections"):      # a one-line section 2 does not get a page of its own
        B.append(("pagebreak",))
    B.append(("h1", "3. Opportunities by group fit"))
    B.append(("p", "Scores add points for commodity fit, stated signals (capital raising, grants, offtake, purchasing), "
                   "opportunity type and project stage, and subtract points for an existing trading partner, low confidence "
                   "or context-only status. Inferred signals count half. Weights are in config.yaml; the dashboard shows the "
                   "full breakdown for every lead. A score of 30 or more for a business counts as a fit."))
    intros = {**GENERIC_FIT_INTROS, **(bp.get("fit_intros") or {})}

    def fit_table(part, title, intro, keep):
        sel = [l for l in candidates if keep(l)]
        sel.sort(key=lambda l: l["scores"][part]["total"], reverse=True)
        B.append(("h2", title))
        B.append(("p", intro))
        rows = []
        for l in sel:
            sig = "; ".join(s.split(" [")[0] for s in _signal_lines(l, src)) or "none stated"
            flag = " Has named partner." if l.get("named_partner") else ""
            loc = l.get("location", "") if l.get("pack") != "global" else ", ".join(
                x for x in (l.get("location"), l.get("region"), l.get("country_name")) if x)
            rows.append([l["name"], f"{loc}", STAGE_LABELS.get(l.get("stage", ""), l.get("stage", "")),
                         f"{l['scores'][part]['total']:.0f}", sig + flag])
        if not rows:
            B.append(("p", f"None of the {cname} leads in this note qualify."))
            return
        B.append(("table", ["Lead", "Location", "Stage", "Score", "Signals"], rows, [0.30, 0.18, 0.11, 0.07, 0.34]))

    fit_table("financing", "3.1 Financing and offtake", intros["financing"],
              lambda l: l["scores"]["financing"]["total"] >= 30)
    fit_table("trading", "3.2 Trading: buyers and sellers", intros["trading"],
              lambda l: l["scores"]["trading"]["total"] >= 30)
    fit_table("processing", "3.3 Processing: waste heaps, tailings and plants (to assess)", intros["processing"],
              lambda l: "feedstock" in l.get("opportunity_types", []))
    context = [l for l in leads if l.get("context_only")]
    if context:
        B.append(("h2", "3.4 Context and peers (not leads)"))
        B.append(("bullets", [f"{l['name']}: {l.get('next_step', '')} {src.tag(l.get('evidence', [])[:1])}" for l in context]))

    # ---- Profiles --------------------------------------------------------
    B.append(("pagebreak",))
    B.append(("h1", "4. Lead profiles"))
    deal_inp, deal = illustrative_deal(cfg)
    deal_shown = False
    for i, l in enumerate(profiles, 1):
        B.append(("h2", f"4.{i} {l['name']}"))
        facts = [["Location", f"{l.get('location', '')} ({l.get('region', '')})"],
                 ["Listing", _listing_text(l)],
                 ["Stage", STAGE_LABELS.get(l.get("stage", ""), l.get("stage", ""))],
                 ["Outputs / inputs", ", ".join(l.get("commodities", []))],
                 ["Capacity", l.get("capacity", "") or "not found"],
                 ["Opportunity type", _types_text(l)],
                 ["Scores", f"overall {l['scores']['overall']['total']:.0f}; financing {l['scores']['financing']['total']:.0f}, "
                            f"trading {l['scores']['trading']['total']:.0f}, processing {l['scores']['processing']['total']:.0f}"],
                 ["Confidence", l.get("confidence", "")]]
        if l.get("pack") == "global" and l.get("project"):
            facts.insert(0, ["Project", l["project"]])
        if l.get("named_partner"):
            facts.append(["Named partner", l["named_partner"]])
        B.append(("kv", facts))
        B.append(("p", f"What it does: {l.get('what_it_does', '')} {src.tag(l.get('evidence', [])[:1])}"))
        if l.get("mineralogy_note"):
            B.append(("p", f"Mineralogy: {l['mineralogy_note']}"))
        sig = _signal_lines(l, src)
        if sig:
            B.append(("p", "Signals: " + "; ".join(sig) + "."))
        B.append(("p", f"What it might need from the group: {l.get('next_step', '')}"))
        B.append(("h4", "Evidence"))
        B.append(("bullets", _evidence_lines(l, src)))
        if l.get("risks"):
            B.append(("h4", "Risks"))
            B.append(("bullets", l["risks"]))
        if not deal_shown and set(l.get("opportunity_types", [])) & {"financing", "offtake"}:
            deal_shown = True
            r = deal["result"]
            B.append(("h4", "Illustrative deal economics (illustrative, not based on company data)"))
            B.append(("p", f"A generic prepayment to show how such a deal could work, not a proposal for {l['name']}: "
                           f"USD {deal_inp.advance_usd / 1e6:.0f}m advance at {deal_inp.interest_rate:.0%} interest with a "
                           f"{deal_inp.arrangement_fee:.0%} fee, repaid over {deal_inp.repayment_years} years in delivered "
                           f"tonnes; the financier buys {deal_inp.offtake_share:.0%} of {deal_inp.production_tpy[0]:,.0f} t/yr for "
                           f"{deal_inp.offtake_years} years at USD {deal_inp.base_price_usd_t:.0f}/t and earns "
                           f"USD {deal_inp.trading_margin_usd_t:.0f}/t trading margin."))
            B.append(("kv", [["Combined IRR", _pct(r.irr)], ["Multiple on invested capital", f"{r.moic:.2f}x"],
                             ["Payback", f"{r.payback_years:.1f} years" if r.payback_years else "not reached"],
                             ["Peak capital at risk", f"USD {r.peak_capital_at_risk / 1e6:.1f}m"],
                             ["Financing income (interest + fee)", f"USD {r.financing_income / 1e6:.2f}m"],
                             ["Trading income", f"USD {r.trading_income / 1e6:.2f}m"],
                             ["Shortfall at which the financier loses money", _pct(deal["breakeven"])]]))
            s = deal["sens"]
            rows = [[f"{sf:.0%}"] + [_pct(v) for v in row] for sf, row in zip(s["shortfalls"], s["irr"])]
            B.append(("table", ["Shortfall \\ margin (USD/t)"] + [f"{m:.0f}" for m in s["margins"]], rows,
                      [0.28] + [0.18] * len(s["margins"])))

    # ---- Risks -----------------------------------------------------------
    B.append(("h1", "5. Risks and unknowns"))
    risk_lines = []
    for item in bp.get("risks") or DEFAULT_RISKS:
        if "builtin" in item:
            line = _builtin_risk(item["builtin"], leads, candidates, policy, src)
            if line:
                risk_lines.append(line)
            continue
        if item.get("cite"):
            risk_lines.append(f"{item['text']} {src.tag(_cite_evs(item, leads, policy))}")
        else:
            risk_lines.append(item["text"])
    B.append(("bullets", risk_lines))

    # ---- Next steps ------------------------------------------------------
    B.append(("h1", "6. Suggested next steps"))
    steps = [f"{l['name']}: {l.get('next_step', '')}" for l in top5]
    research = [l["name"] for l in candidates if l.get("confidence") == "low" or not l.get("capacity")][:8]
    steps.append("Verify every source in this draft against the full article, and capture key pages into the tool's inbox "
                 "folder so the extractor can quote them directly.")
    steps.append(bp.get("scan_step") or f"Run the tool with an Anthropic API key and network access to scan {cname} "
                                        "filings and news for new leads and fresh signals.")
    if research:
        steps.append("Research further: " + ", ".join(research) + ".")
    B.append(("numbered", steps))

    # ---- Sources ---------------------------------------------------------
    B.append(("h1", "7. Sources"))
    B.append(("sources", src.items))
    meta = {"leads": len(leads), "candidates": len(candidates), "doc_leads": n_doc_leads,
            "methods": sorted(m for m in methods if m), "country": code, "country_name": cname,
            "title": B[0][1]}
    return B, src, meta


def file_stem(cfg: dict, code: str) -> str:
    pack = pack_for(cfg, code) or {}
    bp = pack.get("briefing") or {}
    cname = country_name(cfg, code)
    return bp.get("file_stem") or cfg["briefing"]["file_stem_template"].format(
        country=cname, country_file=cname.replace(" ", "_"))


def generate(country: str = "poland", draft: bool | None = None, out_dir: str | None = None) -> list[Path]:
    from .render_docx import render_docx
    from .render_pdf import render_pdf

    cfg = load_config()
    bc = cfg["briefing"]
    draft = bc["draft_watermark"] if draft is None else draft
    code = country_code(cfg, country)
    blocks, src, meta = build_blocks(cfg=cfg, country=code)
    if meta["leads"] == 0:
        raise SystemExit(f"No leads for {meta['country_name']} ({code}): nothing to brief on.")
    out = resolve(out_dir or cfg["paths"]["output_dir"])
    out.mkdir(parents=True, exist_ok=True)
    stem = f"{file_stem(cfg, code)}_{date.today():%Y-%m-%d}"
    pdf = render_pdf(blocks, out / f"{stem}.pdf", cfg, draft, title=meta["title"])
    docx = render_docx(blocks, out / f"{stem}.docx", cfg, draft, title=meta["title"])
    return [pdf, docx]
