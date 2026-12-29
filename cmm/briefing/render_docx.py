"""Word renderer (python-docx) so the briefing can be edited. Same content
blocks as the PDF; footer and draft marking in every page's header/footer."""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

from ..textextract import clean_tree


def _rgb(hex_):
    h = hex_.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _shade(cell, hex_):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_.lstrip("#"))
    tcPr.append(shd)


def _page_field(paragraph):
    run = paragraph.add_run()
    for tag, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if tag:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), tag)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        run._r.append(el)


def render_docx(blocks, path: Path, cfg: dict, draft: bool, title: str = "", landscape: bool = False,
                compact: bool = False) -> Path:
    bc, blocks = cfg["briefing"], clean_tree(blocks)
    accent = _rgb(bc["accent_colour"])
    doc = Document()
    sec = doc.sections[0]
    if landscape:
        from docx.enum.section import WD_ORIENT
        sec.orientation = WD_ORIENT.LANDSCAPE
        sec.page_width, sec.page_height = Mm(297), Mm(210)
    else:
        sec.page_width, sec.page_height = Mm(210), Mm(297)
    doc.core_properties.title = title
    sec.left_margin = sec.right_margin = Mm(18)
    sec.top_margin, sec.bottom_margin = Mm(16), Mm(18)
    base = doc.styles["Normal"]
    base.font.name = "Arial"
    base.font.size = Pt(9)
    base.paragraph_format.space_after = Pt(3)
    base.paragraph_format.line_spacing = 1.05
    for ls in ("List Bullet", "List Number"):
        doc.styles[ls].paragraph_format.space_after = Pt(1)
        doc.styles[ls].font.size = Pt(8.5)
    for name, size in (("Heading 1", 14), ("Heading 2", 11.5), ("Heading 3", 10), ("Heading 4", 9), ("Title", 20)):
        st = doc.styles[name]
        st.font.name = "Arial"
        st.font.size = Pt(size)
        st.font.color.rgb = accent if name in ("Heading 1", "Heading 2", "Title") else RGBColor(0x33, 0x33, 0x33)
        st.font.bold = True
        st.font.italic = False
        st.paragraph_format.space_before = Pt(8 if name == "Heading 1" else 5)
        st.paragraph_format.space_after = Pt(3)

    # Header: draft marking. Footer: preparer + page number.
    if draft:
        hp = sec.header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = hp.add_run(bc["draft_text"].upper())
        r.bold, r.font.size, r.font.color.rgb = True, Pt(8.5), RGBColor(0xB0, 0x00, 0x20)
    fp = sec.footer.paragraphs[0]
    r = fp.add_run(bc["footer"] + "    Page ")
    r.font.size = Pt(7.5)
    _page_field(fp)

    def table(header, rows, widths):
        t = doc.add_table(rows=1, cols=len(header))
        t.style = "Table Grid"
        total = Mm(261 if landscape else 174)
        for i, h in enumerate(header):
            c = t.rows[0].cells[i]
            c.text = ""
            run = c.paragraphs[0].add_run(h)
            run.bold, run.font.size, run.font.color.rgb = True, Pt(8), RGBColor(0xFF, 0xFF, 0xFF)
            _shade(c, bc["accent_colour"])
        for ri, row in enumerate(rows):
            cells = t.add_row().cells
            for i, v in enumerate(row):
                cells[i].text = ""
                run = cells[i].paragraphs[0].add_run(str(v))
                run.font.size = Pt(6.5 if compact else 7.5)
                if ri % 2 == 1:
                    _shade(cells[i], "#EEF3F8")
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = int(total * w)
        gap = doc.add_paragraph()
        gap.paragraph_format.space_after = Pt(0)
        gap.paragraph_format.line_spacing = 0.6

    for b in blocks:
        kind = b[0]
        if kind == "title":
            doc.add_paragraph(b[1], style="Title")
        elif kind == "subtitle":
            p = doc.add_paragraph(b[1])
            p.runs[0].font.color.rgb = RGBColor(0x55, 0x55, 0x55)
        elif kind in ("h1", "h2", "h3", "h4"):
            doc.add_heading(b[1], level=int(kind[1]))
        elif kind == "p":
            doc.add_paragraph(b[1])
        elif kind == "note":
            p = doc.add_paragraph()
            r = p.add_run(b[1])
            r.italic, r.font.size, r.font.color.rgb = True, Pt(8), RGBColor(0x55, 0x55, 0x55)
        elif kind == "pagebreak":
            doc.add_page_break()
        elif kind == "bullets":
            for t in b[1]:
                doc.add_paragraph(t, style="List Bullet")
        elif kind == "numbered":
            for t in b[1]:
                doc.add_paragraph(t, style="List Number")
        elif kind == "table":
            table(b[1], b[2], b[3])
        elif kind == "kv":
            table(["Item", "Detail"], b[1], [0.27, 0.73])
        elif kind == "sources":
            for i, s in enumerate(b[1], 1):
                mark = " †" if s["uncertain"] else ""
                basis = "search summary" if s["basis"] == "search_summary" else s["basis"]
                p = doc.add_paragraph()
                r = p.add_run(f"[{i}]{mark} {s['source']}. {s['url']} ({basis}, captured {s['captured']})")
                r.font.size = Pt(7.5)
    doc.save(str(path))
    return path
