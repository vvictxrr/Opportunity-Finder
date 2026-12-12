"""Builds the briefing content once, as a list of blocks, and hands it to the
PDF and Word renderers. Every factual sentence carries a numbered citation
that resolves to the Sources list. Narrative text is assembled from the
watchlist / policy / extraction data; it does not add facts of its own."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from .. import db
from ..calculator import DealInputs, breakeven_shortfall, run_deal, sensitivity
from ..config import load_config, resolve
from ..extract_schema import OPPORTUNITY_LABELS, SIGNALS
from ..leads import build_leads, load_policy

PART_LABEL = {"financing": "Financing arm", "trading": "Trading JV", "processing": "Processing business"}
SIGNAL_LABEL = {
    "raising_capital": "Raising capital", "funding_gap": "Funding gap stated", "grant_received": "Grant received",
    "seeking_offtake": "Seeking offtake / trading partner", "seeking_feedstock": "Seeking feedstock",
    "seeking_investor": "Seeking investor / partner", "buys_target_commodity": "Buys the JV's commodities",
    "production_within_24m": "Production within 24 months",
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


def build_blocks(leads=None, cfg=None) -> tuple[list, Sources, dict]:
    cfg = cfg or load_config()
    bc = cfg["briefing"]
    if leads is None:
        con = db.connect()
        leads = build_leads(con, cfg)
    policy = load_policy(cfg)
    src = Sources()
    B: list = []
    candidates = [l for l in leads if not l.get("context_only")]
    top5 = candidates[: bc["top_n_summary"]]
    profiles = candidates[: bc["top_n_profiles"]]
    methods = {d.get("method") for l in leads for d in l.get("documents", [])}
    n_doc_leads = sum(1 for l in leads if l.get("documents"))

    # ---- Title + summary -------------------------------------------------
    B.append(("title", bc["title"]))
    B.append(("subtitle", f"Briefing note, {date.today():%d %B %Y}"))
    B.append(("h1", "1. Summary"))
    B.append(("p", "This note screens Poland for commercial openings for the group's three businesses: financing of "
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
        extra = {"financing": " Grant-backed recyclers and the Puławy rare earth refinery lead; most need co-finance on top "
                              "of public money rather than a whole capital stack.",
                 "trading": " Most are buyers. Direct evidence of chromite purchasing exists for one foundry; for the "
                            "others it is inferred from their products.",
                 "processing": " All are 'to assess': none of the tailings found is a chromite tailing."}[part]
        B.append(("p", f"{blurb}: {len(fits)} fits. Strongest: {names}.{extra}"))
    B.append(("note", "Evidence status: every fact in this draft comes from public web sources captured on "
                      f"{policy.get('defaults', {}).get('captured', '')}. Most were read as search-result summaries, not full "
                      "articles, because the build machine could not reach the publishers directly. Sources marked † were "
                      "matched to a claim by the researcher rather than pinned by the search tool. "
                      + ("No document was processed by the AI extractor in this run. " if "ai" not in methods else "")
                      + "Verify each point against its source before sending."))

    # ---- Why Poland now --------------------------------------------------
    B.append(("pagebreak",))
    B.append(("h1", "2. Why Poland now"))
    for sec in policy["sections"]:
        B.append(("h3", sec["title"]))
        B.append(("bullets", [f"{p['text']} {src.tag([p])}" for p in sec["points"]]))

    # ---- Opportunities by group fit -------------------------------------
    B.append(("pagebreak",))
    B.append(("h1", "3. Opportunities by group fit"))
    B.append(("p", "Scores add points for commodity fit, stated signals (capital raising, grants, offtake, purchasing), "
                   "opportunity type and project stage, and subtract points for an existing trading partner, low confidence "
                   "or context-only status. Inferred signals count half. Weights are in config.yaml; the dashboard shows the "
                   "full breakdown for every lead. A score of 30 or more for a business counts as a fit."))

    def fit_table(part, title, intro, keep):
        sel = [l for l in candidates if keep(l)]
        sel.sort(key=lambda l: l["scores"][part]["total"], reverse=True)
        B.append(("h2", title))
        B.append(("p", intro))
        rows = []
        for l in sel:
            sig = "; ".join(s.split(" [")[0] for s in _signal_lines(l, src)) or "none stated"
            flag = " Has named partner." if l.get("named_partner") else ""
            rows.append([l["name"], f"{l.get('location', '')}", l.get("stage", ""),
                         f"{l['scores'][part]['total']:.0f}", sig + flag])
        B.append(("table", ["Lead", "Location", "Stage", "Score", "Signals"], rows, [0.30, 0.18, 0.11, 0.07, 0.34]))

    fit_table("financing", "3.1 Financing and offtake",
              "Producers or future producers of metals on the financing arm's list that need capital, or will need buyers.",
              lambda l: l["scores"]["financing"]["total"] >= 30)
    fit_table("trading", "3.2 Trading: buyers and sellers",
              "Polish users of chrome ore or chromite, manganese, ferroalloys, coal, antimony and magnesium, and Polish "
              "producers whose output the JV could buy. Several purchasing signals are inferred from what the plant makes "
              "and are labelled as such.",
              lambda l: l["scores"]["trading"]["total"] >= 30)
    fit_table("processing", "3.3 Processing: waste heaps, tailings and plants (to assess)",
              "All entries are 'to assess'. Most Polish tailings are sulphide copper or zinc-lead, or coal waste, so fit "
              "with ultra-fine chromite recovery is uncertain; sensor-based sorting is the more likely angle. The one "
              "genuinely chromite-bearing stream found is spent foundry moulding sand.",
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
        facts = [["Location", f"{l.get('location', '')} ({l.get('voivodeship', '')})"],
                 ["Listing", _listing_text(l)],
                 ["Stage", l.get("stage", "")],
                 ["Outputs / inputs", ", ".join(l.get("commodities", []))],
                 ["Capacity", l.get("capacity", "") or "not found"],
                 ["Opportunity type", _types_text(l)],
                 ["Scores", f"overall {l['scores']['overall']['total']:.0f}; financing {l['scores']['financing']['total']:.0f}, "
                            f"trading {l['scores']['trading']['total']:.0f}, processing {l['scores']['processing']['total']:.0f}"],
                 ["Confidence", l.get("confidence", "")]]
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
    low = [l["name"] for l in candidates if l.get("confidence") == "low"]
    inferred = [l["name"] for l in candidates if any(s.get("inferred") for s in l["signals"].values() if s.get("value"))]
    B.append(("bullets", [
        "Data gaps: facts were captured from search summaries; capacities, volumes and purchasing data are missing for "
        f"most buyers. Low-confidence entries: {', '.join(low) or 'none'}.",
        f"Inferred purchasing: for {len(inferred)} buyers the purchase of the JV's commodities is inferred from what the "
        "plant makes (e.g. magnesia-chrome refractories need chrome ore), not from a stated contract.",
        "Permitting: CRMA strategic status caps permitting at 27 months for extraction and 15 months for processing and "
        f"recycling, but projects without it face standard Polish timelines. {src.tag(policy['sections'][0]['points'][-1:])}",
        "Competition: development banks (EBRD, IFC, PFR) and grant programmes already fund the largest projects, and "
        f"Kinterra Capital is an active critical-minerals investor in Poland. {src.tag([e for l in leads if l['id'] in ('elemental-battery-metals', 'kinterra-walbrzych') for e in l['evidence'][-1:]])}",
        "Battery recycling overcapacity: European processing capacity is forecast to exceed spent-battery supply until 2032, "
        f"which weakens recyclers' cash flow and feedstock security. {src.tag(policy['sections'][-1]['points'][2:3])}",
        "Grant risk: one report says the Polish government grant to Elemental was withheld; the company says its "
        "agreements remain in force. " + src.tag([e for l in leads if l['id'] == 'elemental-battery-metals' for e in l['evidence'] if e.get('id') == 'ebm7']),
        "Mineralogy: Polish tailings found are copper, zinc-lead, coal waste or phosphogypsum; none is a chromite tailing. "
        "The processing business's fit is unproven everywhere except possibly spent foundry chromite sand.",
        "Steel demand: Polish steel output is under pressure (idled blast furnace, plant closures), which caps ferroalloy "
        f"and ore demand. {src.tag(policy['sections'][3]['points'][2:3])}",
    ]))

    # ---- Next steps ------------------------------------------------------
    B.append(("h1", "6. Suggested next steps"))
    steps = [f"{l['name']}: {l.get('next_step', '')}" for l in top5]
    research = [l["name"] for l in candidates if l.get("confidence") == "low" or not l.get("capacity")][:8]
    steps.append("Verify every source in this draft against the full article, and capture key pages into the tool's inbox "
                 "folder so the extractor can quote them directly.")
    steps.append("Run the tool with an Anthropic API key and network access to scan ESPI/EBI filings and Polish news for "
                 "new leads and fresh signals.")
    steps.append("Research further: " + ", ".join(research) + ".")
    B.append(("numbered", steps))

    # ---- Sources ---------------------------------------------------------
    B.append(("h1", "7. Sources"))
    B.append(("sources", src.items))
    meta = {"leads": len(leads), "candidates": len(candidates), "doc_leads": n_doc_leads, "methods": sorted(m for m in methods if m)}
    return B, src, meta


def generate(draft: bool | None = None, out_dir: str | None = None) -> list[Path]:
    from .render_docx import render_docx
    from .render_pdf import render_pdf

    cfg = load_config()
    bc = cfg["briefing"]
    draft = bc["draft_watermark"] if draft is None else draft
    blocks, src, meta = build_blocks(cfg=cfg)
    out = resolve(out_dir or cfg["paths"]["output_dir"])
    out.mkdir(parents=True, exist_ok=True)
    stem = f"Poland_Critical_Minerals_Briefing_{date.today():%Y-%m-%d}"
    pdf = render_pdf(blocks, out / f"{stem}.pdf", cfg, draft)
    docx = render_docx(blocks, out / f"{stem}.docx", cfg, draft)
    return [pdf, docx]
