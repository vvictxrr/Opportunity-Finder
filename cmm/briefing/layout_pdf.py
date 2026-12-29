"""PDF version of the v2 reports. Blocks: see layout.py.

The bundled fonts are Liberation Sans, under the SIL Open Font License 1.1
(full text: fonts/LICENSE-LiberationFonts.txt)."""
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (BaseDocTemplate, Frame, HRFlowable, Image, PageBreak, PageTemplate, Paragraph, Spacer, Table,
                                TableStyle)

from ..textextract import clean_tree
from .facts import bound, ref_text
from .layout import BOTTOM_MM, FULL, GREY, H1_LATER, INK, LEADING, LINK, MARGIN_MM, NOTES_HEAD, RULE, SIZE, SPACE, TOP_MM, WARN
from .render_pdf import _fonts

WIDTH = A4[0] - 2 * MARGIN_MM * mm
HEIGHT = A4[1] - (TOP_MM + BOTTOM_MM) * mm


def _xml(runs) -> str:
    out = []
    for r in bound(runs):
        if isinstance(r, str):
            out.append(escape(r))
        elif r[0] == "ref":
            out.append(f'<super rise="2.5" size="6.5"><font color="{LINK}">{ref_text(r[1])}</font></super>')
        elif r[0] == "mark":
            out.append(f'<font name="Body-Bold" color="{WARN}">[{escape(r[1])}]</font>')
        elif r[0] == "link":
            out.append(f'<a href={quoteattr(r[2])} color="{LINK}">{escape(r[1])}</a>')
        else:
            out.append(f"<{r[0]}>{escape(r[1])}</{r[0]}>")
    return "".join(out)


def _style(kind: str, **kw) -> ParagraphStyle:
    size = SIZE[kind]
    before, after = SPACE.get(kind, (0, 0))
    base = dict(fontName="Body", fontSize=size, leading=size * LEADING, spaceBefore=before, spaceAfter=after, textColor=colors.HexColor(INK),
                splitLongWords=1)
    return ParagraphStyle(kind, **{**base, **kw})


def flowables(blocks) -> list:
    _fonts()
    grey = colors.HexColor(GREY)
    st = {"title": _style("title", fontName="Body-Bold"), "sub": _style("sub", textColor=grey),
          "h1": _style("h1", fontName="Body-Bold", keepWithNext=1), "h2": _style("h2", fontName="Body-Bold", keepWithNext=1), "p": _style("p"),
          "small": _style("small", textColor=grey), "bullets": _style("bullets", leftIndent=11, bulletIndent=1),
          "cell": _style("cell"), "source": _style("source", leftIndent=17, firstLineIndent=-17, rightIndent=16), "head": _style("head", fontName="Body-Bold"), "notes": _style("notes", leftIndent=17, firstLineIndent=-17)}
    out = []
    for i, b in enumerate(blocks):
        kind = b[0]
        if kind == "bullets":
            out += [Paragraph(_xml(t), st[kind], bulletText="•") for t in b[1]]
        elif kind == "table":
            data = [[Paragraph(_xml(h), st["head"]) for h in b[1]]] + [[Paragraph(_xml(c), st["cell"]) for c in row] for row in b[2]]
            t = Table(data, colWidths=[w * WIDTH for w in b[3]], repeatRows=1, spaceBefore=2, spaceAfter=6)
            t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, 0), 0.9, colors.HexColor(INK)),
                                   ("LINEBELOW", (0, 1), (-1, -1), 0.4, colors.HexColor(RULE)), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                   ("RIGHTPADDING", (0, 0), (-1, -1), 7), ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
            out.append(t)
        elif kind == "chart":
            with PILImage.open(b[1]) as im:
                w, h = im.size
            out += [Image(str(b[1]), width=WIDTH, height=WIDTH * h / w), Spacer(1, 4)]
        elif kind == "notes":
            if b[1]:
                out += [Spacer(1, 5), HRFlowable(width="25%", thickness=0.5, color=colors.HexColor(RULE), hAlign="LEFT", spaceAfter=2),
                        Paragraph(NOTES_HEAD, _style("notes", fontName="Body-Bold"))]
                out += [Paragraph(f"[{n}] " + _xml(runs), st["notes"]) for n, runs in b[1]]
        else:
            later = kind == "h1" and i > 0
            out.append(Paragraph(_xml(b[1]), _style("h1", fontName="Body-Bold", keepWithNext=1, spaceBefore=H1_LATER) if later else st[kind]))
    return out


def filled(blocks) -> float:
    """How full a page these blocks make. 1.0 is exactly one page."""
    total = 0.0
    for f in flowables(blocks):
        total += f.wrap(WIDTH, HEIGHT)[1] + f.getSpaceBefore() + f.getSpaceAfter()
    return total / HEIGHT


def fits(blocks) -> bool:
    return filled(blocks) <= FULL


def write_pdf(pages: list[list], path: Path, *, footer: str, draft: str, title: str, author: str = "") -> Path:
    """`draft`: the words at the top of every page, or "" for none."""
    story, pages, title = [], clean_tree(pages), clean_tree(title)
    for i, blocks in enumerate(pages):
        story += ([PageBreak()] if i else []) + flowables(blocks)

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("Body", 7.5)
        canvas.setFillColor(colors.HexColor(GREY))
        canvas.drawString(MARGIN_MM * mm, 10 * mm, footer)
        canvas.drawRightString(A4[0] - MARGIN_MM * mm, 10 * mm, f"Page {doc.page}")
        if draft:
            canvas.setFont("Body-Bold", 8.5)
            canvas.setFillColor(colors.HexColor("#B00020"))
            canvas.drawRightString(A4[0] - MARGIN_MM * mm, A4[1] - 11 * mm, draft)
        canvas.restoreState()

    doc = BaseDocTemplate(str(path), pagesize=A4, title=title, author=author, lang="en-GB")
    frame = Frame(MARGIN_MM * mm, BOTTOM_MM * mm, WIDTH, HEIGHT, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="page", frames=[frame], onPage=on_page)])
    doc.build(story)
    return path
