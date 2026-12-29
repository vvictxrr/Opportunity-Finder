"""Sizes and wording shared by the PDF and Word versions of the v2 reports.

A page is a list of blocks:
  ("title", runs) ("sub", runs) ("h1", runs) ("h2", runs) ("p", runs) ("small", runs) ("source", runs)
  ("bullets", [runs, ...])
  ("table", [header, ...], [[runs, ...], ...], [width share, ...])
  ("chart", path, description)
  ("notes", [(number, runs), ...])
Runs are described in facts.py. Both versions print exactly these words."""
from __future__ import annotations

MARGIN_MM = 18
TOP_MM, BOTTOM_MM = 18, 19
SIZE = {"title": 19, "sub": 10, "h1": 15, "h2": 11, "p": 10, "small": 8.5, "bullets": 10, "cell": 9, "head": 9, "notes": 7.5, "source": 8}
LEADING = 1.22
# (space before, space after), in points
SPACE = {"title": (0, 3), "sub": (0, 7), "h1": (0, 5), "h2": (7, 2), "p": (0, 4), "small": (0, 4), "bullets": (0, 2), "source": (0, 2)}
INK, GREY, RULE, WARN, LINK = "#191919", "#555555", "#C8CDD3", "#9A4B00", "#1F4E79"
NOTES_HEAD = "Notes"
H1_LATER = 12                     # space before a main heading that is not at the top of a page
FULL = 0.94                       # how much of a page the PDF may fill, so that Word, which sets text slightly wider, fits too
