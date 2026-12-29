"""One chart: where one product comes from, by origin and by dispatch, on one scale.
Drawn with reportlab and saved as a picture, so that the PDF and the Word file show the same thing."""
from __future__ import annotations

from pathlib import Path

from .render_pdf import _fonts

INK, GREY, BAR, STRONG = "#191919", "#666666", "#B4BAC2", "#257DE0"
WIDTH, ROW, BAR_H, HEAD, NAMES = 492, 17, 10, 18, 78          # points


def rows_for_chart(view: dict, year: str, limit: int = 6) -> list[tuple[str, str, float | None, float | None]]:
    """(country code, name, tonnes by origin, tonnes by dispatch), biggest first. The rest becomes "Other"."""
    got: dict[str, list] = {}
    for i, key in enumerate(("by_origin", "by_dispatch")):
        for r in view[key]:
            if r["period"] == year and r["usable"] and r["quantity_t"]:
                got.setdefault(r["partner_code"], [r["partner"], 0.0, 0.0])[i + 1] = r["quantity_t"]
    rows = sorted(((c, *v) for c, v in got.items()), key=lambda r: -max(r[2], r[3]))
    rest = rows[limit:]
    if rest:
        rows = [*rows[:limit], ("", "Other", sum(r[2] for r in rest), sum(r[3] for r in rest))]
    return rows


def draw(rows, path: Path, *, highlight: str = "") -> Path | None:
    """A PNG at 300 dots per inch, or None if there is nothing to draw."""
    top = max((max(r[2], r[3]) for r in rows), default=0)
    if not top:
        return None
    import pymupdf
    from reportlab.graphics import renderPDF
    from reportlab.graphics.shapes import Drawing, Line, Rect, String
    from reportlab.lib.colors import HexColor

    _fonts()
    height = HEAD + ROW * len(rows) + 4
    d = Drawing(WIDTH, height)
    panel = (WIDTH - NAMES) / 2
    space = panel - 58                                         # room for the figure at the end of the bar
    for i, title in enumerate(("By origin: where it was mined or made", "By dispatch: where it was sent from")):
        x0 = NAMES + i * panel
        d.add(String(x0, height - 11, title, fontName="Body-Bold", fontSize=8.5, fillColor=HexColor(INK)))
        d.add(Line(x0, 2, x0, height - HEAD, strokeColor=HexColor("#C8CDD3"), strokeWidth=0.7))
        for n, r in enumerate(rows):
            y = height - HEAD - ROW * (n + 1) + (ROW - BAR_H) / 2
            strong = bool(highlight) and r[0] == highlight
            if i == 0:
                d.add(String(NAMES - 6, y + 1.8, r[1], fontName="Body-Bold" if strong else "Body", fontSize=8.5, textAnchor="end", fillColor=HexColor(INK)))
            value = r[2 + i]
            w = space * value / top
            if value:
                d.add(Rect(x0, y, max(w, 0.8), BAR_H, fillColor=HexColor(STRONG if strong else BAR), strokeColor=None))
            d.add(String(x0 + w + 4, y + 1.8, f"{value:,.0f} t" if value else "none", fontName="Body-Bold" if strong else "Body", fontSize=8.5,
                         fillColor=HexColor(INK if value else GREY)))
    with pymupdf.open("pdf", renderPDF.drawToString(d)) as pdf:
        pdf[0].get_pixmap(dpi=300).save(str(path))
    return path
