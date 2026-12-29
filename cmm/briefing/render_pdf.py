"""PDF renderer (reportlab). Plain layout, one accent colour, footer and
optional draft marking on every page."""
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape as _landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, ListFlowable, ListItem, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

from ..textextract import clean_tree

FONT_DIR = Path(__file__).parent / "fonts"


def _fonts():
    if "Body" in pdfmetrics.getRegisteredFontNames():
        return
    pdfmetrics.registerFont(TTFont("Body", str(FONT_DIR / "LiberationSans-Regular.ttf")))
    pdfmetrics.registerFont(TTFont("Body-Bold", str(FONT_DIR / "LiberationSans-Bold.ttf")))
    pdfmetrics.registerFont(TTFont("Body-Italic", str(FONT_DIR / "LiberationSans-Italic.ttf")))
    from reportlab.pdfbase.pdfmetrics import registerFontFamily
    registerFontFamily("Body", normal="Body", bold="Body-Bold", italic="Body-Italic", boldItalic="Body-Bold")


def render_pdf(blocks, path: Path, cfg: dict, draft: bool, title: str = "", landscape: bool = False,
               compact: bool = False) -> Path:
    _fonts()
    page = _landscape(A4) if landscape else A4
    bc, blocks = cfg["briefing"], clean_tree(blocks)
    accent = colors.HexColor(bc["accent_colour"])
    grey = colors.HexColor("#555555")
    S = {
        "title": ParagraphStyle("t", fontName="Body-Bold", fontSize=15 if compact else 20, leading=18 if compact else 24, textColor=accent, spaceAfter=4),
        "subtitle": ParagraphStyle("st", fontName="Body", fontSize=10.5, textColor=grey, spaceAfter=10),
        "h1": ParagraphStyle("h1", fontName="Body-Bold", fontSize=14, leading=17, textColor=accent, spaceBefore=8, spaceAfter=5),
        "h2": ParagraphStyle("h2", fontName="Body-Bold", fontSize=11.5, leading=14, textColor=accent, spaceBefore=7, spaceAfter=3),
        "h3": ParagraphStyle("h3", fontName="Body-Bold", fontSize=10, leading=12.5, spaceBefore=5, spaceAfter=2),
        "h4": ParagraphStyle("h4", fontName="Body-Bold", fontSize=9, leading=11, spaceBefore=3, spaceAfter=1, textColor=grey),
        "p": ParagraphStyle("p", fontName="Body", fontSize=9, leading=12, spaceAfter=4, alignment=TA_LEFT),
        "note": ParagraphStyle("n", fontName="Body-Italic", fontSize=8, leading=10.5, textColor=grey, spaceBefore=4),
        "cell": ParagraphStyle("c", fontName="Body", fontSize=6.5 if compact else 7.8, leading=7.7 if compact else 9.6),
        "cellh": ParagraphStyle("ch", fontName="Body-Bold", fontSize=6.9 if compact else 7.8,
                                leading=8.3 if compact else 9.6, textColor=colors.white),
        "src": ParagraphStyle("s", fontName="Body", fontSize=5.8 if compact else 7, leading=7 if compact else 8.8,
                              spaceAfter=0.5 if compact else 1.5),
        "li": ParagraphStyle("li", fontName="Body", fontSize=8.8, leading=11.4),
    }
    width = page[0] - 36 * mm

    def para(text, style="p"):
        return Paragraph(escape(text), S[style])

    story = []
    for b in blocks:
        kind = b[0]
        if kind in ("title", "subtitle", "h1", "h2", "h3", "h4", "p", "note"):
            story.append(para(b[1], kind))
        elif kind == "pagebreak":
            story.append(PageBreak())
        elif kind in ("bullets", "numbered"):
            items = [ListItem(para(t, "li"), leftIndent=10) for t in b[1]]
            story.append(ListFlowable(items, bulletType="bullet" if kind == "bullets" else "1",
                                      start=None if kind == "numbered" else "•",
                                      bulletFontName="Body", bulletFontSize=8, leftIndent=12))
            story.append(Spacer(1, 3))
        elif kind == "table":
            _, header, rows, widths = b
            data = [[Paragraph(escape(h), S["cellh"]) for h in header]] + \
                   [[Paragraph(escape(str(c)), S["cell"]) for c in r] for r in rows]
            t = Table(data, colWidths=[w * width for w in widths], repeatRows=1)
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), accent),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EEF3F8")]),
                ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#C8D3DF")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]))
            story.append(t)
            story.append(Spacer(1, 5))
        elif kind == "kv":
            data = [[Paragraph(escape(k), S["cellh"].clone("kvk", textColor=accent)), Paragraph(escape(str(v)), S["cell"])]
                    for k, v in b[1]]
            t = Table(data, colWidths=[0.27 * width, 0.73 * width])
            t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#C8D3DF")),
                                   ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                   ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]))
            story.append(KeepTogether([t, Spacer(1, 4)]))
        elif kind == "sources" and compact:
            # Two columns, basis/date stated once in the note above.
            cells = [Paragraph(f"[{i}]{' †' if s['uncertain'] else ''} {escape(s['source'])}. {escape(s['url'])}", S["src"])
                     for i, s in enumerate(b[1], 1)]
            half = (len(cells) + 1) // 2
            left, right = cells[:half], cells[half:] + [""] * (half - len(cells[half:]))
            t = Table([[a, c] for a, c in zip(left, right)], colWidths=[width / 2] * 2)
            t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                   ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0.5)]))
            story.append(t)
        elif kind == "sources":
            for i, s in enumerate(b[1], 1):
                mark = " †" if s["uncertain"] else ""
                basis = "search summary" if s["basis"] == "search_summary" else s["basis"]
                story.append(Paragraph(f"[{i}]{mark} {escape(s['source'])}. {escape(s['url'])} "
                                       f"<font color='#777777'>({escape(basis)}, captured {escape(s['captured'])})</font>",
                                       S["src"]))

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("Body", 7.5)
        canvas.setFillColor(grey)
        canvas.drawString(18 * mm, 10 * mm, bc["footer"])
        canvas.drawRightString(page[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.setStrokeColor(accent)
        canvas.setLineWidth(0.6)
        canvas.line(18 * mm, 13.5 * mm, page[0] - 18 * mm, 13.5 * mm)
        if draft:
            canvas.setFont("Body-Bold", 8.5)
            canvas.setFillColor(colors.HexColor("#B00020"))
            canvas.drawRightString(page[0] - 18 * mm, page[1] - 11 * mm, bc["draft_text"].upper())
        canvas.restoreState()

    doc = SimpleDocTemplate(str(path), pagesize=page, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=(11 if compact else 16) * mm, bottomMargin=18 * mm, title=title, author="")
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return path
