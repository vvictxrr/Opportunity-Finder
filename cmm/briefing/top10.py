"""Global "Top 10 leads" one-pager: the ten highest-scoring leads across every
country (peers and context entries excluded), one landscape page with a numbered
source list. Every cell is built from watchlist/extraction data; nothing is added."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from .. import db
from ..config import load_config, resolve
from ..extract_schema import SIGNALS, STAGE_LABELS
from ..leads import build_leads
from .country_note import PART_LABEL, SIGNAL_LABEL, Sources

MAX_SIGNALS = 3
MAX_EVIDENCE = 2


def _commodity(l) -> str:
    return ", ".join(l.get("commodities") or []) or "n/a"


def _why(l) -> str:
    s = l["scores"]
    best = s["overall"]["best_fit"]
    parts = [f"{PART_LABEL[p]} {s[p]['total']:.0f}" for p in ("financing", "trading", "processing") if s[p]["total"] >= 30]
    head = "; ".join(parts) or f"{PART_LABEL[best]} {s[best]['total']:.0f}"
    sigs = []
    # Signals that limit the opportunity are listed first so they are never cut.
    order = ["offtake_signed", "existing_debt_or_prepayment"] + [k for k in SIGNALS
                                                              if k not in ("offtake_signed", "existing_debt_or_prepayment")]
    for key in order:
        sg = l["signals"].get(key) or {}
        if sg.get("value"):
            sigs.append(SIGNAL_LABEL[key] + (" (inferred)" if sg.get("inferred") else ""))
    text = f"{head}. " + (", ".join(sigs[:MAX_SIGNALS]) + "." if sigs else "No sourced signals.")
    if l.get("named_partner"):
        text += f" Partner already named: {l['named_partner']}."
    return text


def _short(text: str, limit: int = 160) -> str:
    """Shorten at a word boundary; the full claim is in the briefing and dashboard."""
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0].rstrip(",;:") + " …"


def _evidence(l, src: Sources) -> str:
    out = []
    # A named partner in "Why it fits" must be cited here: its offtake evidence goes first.
    first = [e for e in ((l["signals"].get("offtake_signed") or {}).get("evidence") or []) if e.get("claim")]
    seen, picked = set(), []
    for e in first + list(l.get("evidence") or []):
        key = e.get("id") or e.get("url")
        if key not in seen and e.get("claim"):
            seen.add(key)
            picked.append(e)
    for e in picked[:MAX_EVIDENCE]:
        out.append(f"{_short(e['claim'])} {src.tag([e])}")
    if not out:  # scan-only lead: quote the document evidence instead
        for s in l["signals"].values():
            for ev in s.get("evidence", []):
                if ev.get("kind") == "document" and len(out) < MAX_EVIDENCE:
                    out.append(f"“{ev.get('quote_english') or ev.get('quote_original', '')}” {src.tag([ev])}")
    return " ".join(out) or "No evidence captured."


def build_top10_blocks(leads=None, cfg=None) -> tuple[list, Sources]:
    cfg = cfg or load_config()
    if leads is None:
        leads = build_leads(db.connect(), cfg)
    top = [l for l in leads if not l.get("context_only")][:10]
    src = Sources()
    rows = []
    for i, l in enumerate(top, 1):
        name = l["name"]
        if l.get("exchange") or l.get("ticker"):
            name += f" ({'; '.join(x for x in (l.get('exchange'), l.get('ticker')) if x)})"
        rows.append([str(i), name, l.get("country_name") or l.get("country", ""), _commodity(l),
                     STAGE_LABELS.get(l.get("stage") or "unknown", l.get("stage", "")),
                     f"{l['scores']['overall']['total']:.0f}", _why(l), _evidence(l, src)])
    n_countries = len({l.get("country") for l in leads})
    B = [("title", cfg["briefing"]["top10_title"]),
         ("subtitle", f"One-page screen, {date.today():%d %B %Y}. Ranked by overall score across {len(leads)} "
                      f"leads in {n_countries} countries; peers and context entries excluded."),
         ("table", ["#", "Company (listing)", "Country", "Commodity", "Stage", "Score", "Why it fits", "Evidence"],
          rows, [0.025, 0.13, 0.07, 0.09, 0.07, 0.04, 0.215, 0.36]),
         ("note", "Scores: points per business (financing arm, trading JV, processing business), as set in config.yaml. "
                  "Facts come from public sources listed below; † marks a citation whose URL is the likely but "
                  "unconfirmed carrier; long claims are shortened (…), full text in the dashboard. Most were read as search-result summaries captured "
                  f"{max((e.get('captured', '') for l in top for e in l.get('evidence', [])), default='')}: "
                  "verify before use."),
         ("sources", src.items)]
    return B, src


def generate_top10(draft: bool | None = None, out_dir: str | None = None) -> list[Path]:
    from .render_docx import render_docx
    from .render_pdf import render_pdf

    cfg = load_config()
    bc = cfg["briefing"]
    draft = bc["draft_watermark"] if draft is None else draft
    blocks, _ = build_top10_blocks(cfg=cfg)
    out = resolve(out_dir or cfg["paths"]["output_dir"])
    out.mkdir(parents=True, exist_ok=True)
    stem = f"Global_Top10_Leads_{date.today():%Y-%m-%d}"
    title = bc["top10_title"]
    pdf = render_pdf(blocks, out / f"{stem}.pdf", cfg, draft, title=title, landscape=True, compact=True)
    docx = render_docx(blocks, out / f"{stem}.docx", cfg, draft, title=title, landscape=True, compact=True)
    return [pdf, docx]
