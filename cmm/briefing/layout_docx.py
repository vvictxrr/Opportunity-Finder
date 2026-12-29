"""Word version of the v2 reports: the same blocks and the same words as the PDF."""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

from ..textextract import clean_tree
from .facts import bound, ref_text
from .layout import BOTTOM_MM, GREY, H1_LATER, INK, LEADING, LINK, MARGIN_MM, NOTES_HEAD, RULE, SIZE, SPACE, TOP_MM, WARN

FONT = "Arial"
WIDTH = Mm(210 - 2 * MARGIN_MM)
STYLES = {"title": "Title", "h1": "Heading 1", "h2": "Heading 2", "bullets": "List Bullet"}


def _rgb(hex_: str) -> RGBColor:
    return RGBColor.from_string(hex_.lstrip("#"))


def _element(tag: str, **attrs):
    el = OxmlElement(tag)
    for k, v in attrs.items():
        el.set(qn(f"w:{k}"), str(v))
    return el


def _add(p, runs, size: float, *, bold: bool = False, colour: str = "") -> None:
    def run(text, **kw):
        r = p.add_run(text)
        r.font.size = Pt(kw.get("size", size))
        r.bold = kw.get("bold", bold) or None
        r.italic = kw.get("italic") or None
        c = kw.get("colour", colour)
        if c:
            r.font.color.rgb = _rgb(c)
        return r

    for r in bound(runs):
        if isinstance(r, str):
            run(r)
        elif r[0] == "ref":
            run(ref_text(r[1]), size=size, colour=LINK).font.superscript = True
        elif r[0] == "mark":
            run(f"[{r[1]}]", bold=True, colour=WARN)
        elif r[0] == "link":
            rid = p.part.relate_to(r[2], RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
            link = OxmlElement("w:hyperlink")
            link.set(qn("r:id"), rid)
            made = run(r[1], colour=LINK)
            link.append(made._r)
            p._p.append(link)
        else:
            run(r[1], bold=r[0] == "b" or bold, italic=r[0] == "i")


def _spacing(p, before: float, after: float, size: float) -> None:
    f = p.paragraph_format
    f.space_before, f.space_after, f.line_spacing = Pt(before), Pt(after), Pt(round(size * LEADING, 1))


def _borders(tag: str, **sides):
    el = OxmlElement(tag)
    for side in ("top", "left", "bottom", "right"):
        if side in sides:
            size, colour = sides[side]
            el.append(_element(f"w:{side}", val="single", sz=size, space=0 if tag == "w:tcBorders" else 1, color=colour.lstrip("#")))
    return el


def _table(doc, header, rows, widths) -> None:
    t = doc.add_table(rows=0, cols=len(header))
    t.autofit = False
    pr = t._tbl.tblPr
    pr.append(_element("w:tblLayout", type="fixed")) if pr.find(qn("w:tblLayout")) is None else None
    margins = _element("w:tblCellMar")
    margins.append(_element("w:left", w=0, type="dxa"))
    margins.append(_element("w:right", w=120, type="dxa"))
    pr.append(margins)
    for i, row in enumerate([header, *rows]):
        r = t.add_row()
        props = r._tr.get_or_add_trPr()
        props.append(_element("w:cantSplit"))
        if i == 0:
            props.append(_element("w:tblHeader"))
        for cell, text, w in zip(r.cells, row, widths):
            cell.width = int(WIDTH * w)
            p = cell.paragraphs[0]
            _spacing(p, 2, 2.5, SIZE["cell"])
            _add(p, text, SIZE["cell"], bold=i == 0)
            cell._tc.get_or_add_tcPr().append(_borders("w:tcBorders", bottom=(8, INK) if i == 0 else (4, RULE)))
    for col, w in zip(t.columns, widths):
        col.width = int(WIDTH * w)
    gap = doc.add_paragraph()
    _spacing(gap, 0, 0, 4)


def _page_number(p) -> None:
    code = OxmlElement("w:instrText")
    code.set(qn("xml:space"), "preserve")
    code.text = "PAGE"
    shown = OxmlElement("w:t")
    shown.text = "1"
    for part in (_element("w:fldChar", fldCharType="begin"), code, _element("w:fldChar", fldCharType="separate"), shown, _element("w:fldChar", fldCharType="end")):
        r = p.add_run()                                       # a run each, so that the number keeps the footer's size
        r.font.size, r.font.color.rgb = Pt(7.5), _rgb(GREY)
        r._r.append(part)


def _setup(doc, footer: str, draft: str) -> None:
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.left_margin = sec.right_margin = Mm(MARGIN_MM)
    sec.top_margin, sec.bottom_margin = Mm(TOP_MM), Mm(BOTTOM_MM)
    sec.header_distance, sec.footer_distance = Mm(8), Mm(8)
    for name, kind in (("Normal", "p"), ("Title", "title"), ("Heading 1", "h1"), ("Heading 2", "h2"), ("List Bullet", "bullets")):
        st = doc.styles[name]
        st.font.name, st.font.size, st.font.color.rgb = FONT, Pt(SIZE[kind]), _rgb(INK)
        fonts = st.element.get_or_add_rPr().get_or_add_rFonts()
        for a in list(fonts.attrib):
            if a.endswith("Theme"):
                del fonts.attrib[a]
        for a in ("ascii", "hAnsi", "eastAsia", "cs"):
            fonts.set(qn(f"w:{a}"), FONT)
        st.font.bold = name in ("Title", "Heading 1", "Heading 2")
        st.font.italic = False
        same = st.element.find(qn("w:pPr") + "/" + qn("w:contextualSpacing"))
        if same is not None:                                  # it would remove the space between bullets
            same.getparent().remove(same)
    border = doc.styles["Title"].element.pPr.find(qn("w:pBdr"))
    if border is not None:
        doc.styles["Title"].element.pPr.remove(border)
    lang = doc.styles["Normal"].element.get_or_add_rPr()
    lang.append(_element("w:lang", val="en-GB"))
    if draft:
        p = sec.header.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        _add(p, draft, 8.5, bold=True, colour="#B00020")
    p = sec.footer.paragraphs[0]
    tabs = doc.styles["Footer"].element.find(qn("w:pPr") + "/" + qn("w:tabs"))
    if tabs is not None:                                      # the template's own stops come before ours
        tabs.getparent().remove(tabs)
    p.paragraph_format.tab_stops.add_tab_stop(WIDTH, WD_TAB_ALIGNMENT.RIGHT)
    _add(p, footer + "\tPage ", 7.5, colour=GREY)
    _page_number(p)


def write_docx(pages: list[list], path: Path, *, footer: str, draft: str, title: str, author: str = "") -> Path:
    doc = Document()
    pages, title = clean_tree(pages), clean_tree(title)
    _setup(doc, footer, draft)
    doc.core_properties.title, doc.core_properties.author, doc.core_properties.comments = title, author, ""
    for i, blocks in enumerate(pages):
        first = i > 0
        for at, b in enumerate(blocks):
            kind = b[0]
            before = len(doc.paragraphs)
            if kind == "table":
                _table(doc, *b[1:])
            elif kind == "chart":
                p = doc.add_paragraph()
                p.paragraph_format.space_after = Pt(4)
                p.add_run().add_picture(str(b[1]), width=WIDTH)
                p._p.xpath(".//wp:docPr")[0].set("descr", b[2])
            elif kind == "bullets":
                for t in b[1]:
                    p = doc.add_paragraph(style="List Bullet")
                    p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = Pt(11), Pt(-11)
                    p.paragraph_format.tab_stops.add_tab_stop(Pt(11))
                    _spacing(p, *SPACE[kind], SIZE[kind])
                    _add(p, t, SIZE[kind])
            elif kind == "notes":
                for n, (words, bold) in enumerate([(NOTES_HEAD, True)] + [([f"[{n}] ", *runs], False) for n, runs in b[1]] if b[1] else []):
                    p = doc.add_paragraph()
                    _spacing(p, 0 if n else 8, 0, SIZE["notes"])
                    p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = Pt(17), Pt(-17)
                    if not n:
                        p.paragraph_format.keep_with_next = True
                    _add(p, words, SIZE["notes"], bold=bold)
            else:
                p = doc.add_paragraph(style=STYLES.get(kind))
                _spacing(p, H1_LATER if kind == "h1" and at else SPACE[kind][0], SPACE[kind][1], SIZE[kind])
                if kind == "source":
                    p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = Pt(17), Pt(-17)
                p.paragraph_format.keep_with_next = kind in ("h1", "h2") or None
                _add(p, b[1], SIZE[kind], bold=kind in ("title", "h1", "h2"), colour=GREY if kind in ("sub", "small") else "")
            if first and len(doc.paragraphs) > before:
                doc.paragraphs[before].paragraph_format.page_break_before = True
                first = False
    doc.save(str(path))
    return path
