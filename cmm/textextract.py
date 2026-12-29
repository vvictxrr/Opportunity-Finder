"""Turn fetched bytes (HTML, PDF, plain text) into clean text."""
from __future__ import annotations

import io
import re

from bs4 import BeautifulSoup


MAX_TEXT_CHARS = 3_000_000      # about 1,000 dense pages. Stops a small file that unpacks into gigabytes of text
_CONTROL = re.compile("[\x00-\x08\x0b-\x1f\x7f\ud800-\udfff\ufffe\uffff]")
_HIDDEN = re.compile("[\u200b\u2060\ufeff\u202a-\u202e\u2066-\u2069]")


def clean(text: str) -> str:
    """Without the characters that no file format accepts, and without invisible ones, which can hide words from every check."""
    return _HIDDEN.sub("", _CONTROL.sub(" ", text))


def clean_tree(obj):
    """clean() for every text inside lists, tuples and dicts."""
    if isinstance(obj, str):
        return clean(obj)
    if isinstance(obj, dict):
        return {k: clean_tree(v) for k, v in obj.items()}
    return type(obj)(clean_tree(v) for v in obj) if type(obj) in (list, tuple) else obj


def _join_pages(pages) -> str:
    out, size = [], 0
    for text in pages:
        out.append(text)
        size += len(text)
        if size > MAX_TEXT_CHARS:
            break
    return "\n\n".join(out)


def html_to_text(html: str) -> tuple[str, str]:
    """Return (title, main text). Drops scripts, navigation and footers."""
    soup = BeautifulSoup(html, "html.parser")
    title = (soup.title.get_text(strip=True) if soup.title else "") or ""
    h1 = soup.find("h1")
    if h1 and h1.get_text(strip=True):
        title = h1.get_text(strip=True)
    for tag in soup(["script", "style", "noscript", "nav", "header", "footer", "aside", "form", "iframe"]):
        tag.decompose()
    main = soup.find("article") or soup.find("main") or soup.body or soup
    paras = [p.get_text(" ", strip=True) for p in main.find_all(["p", "li", "h2", "h3", "td"])]
    text = "\n\n".join(p for p in paras if len(p) > 1)
    if len(text) < 200:
        text = main.get_text("\n", strip=True)
    return title, normalise(text)


def pdf_to_text(data: bytes) -> str:
    """Extract text with PyMuPDF, falling back to pdfplumber."""
    try:
        import pymupdf as fitz  # PyMuPDF

        with fitz.open(stream=data, filetype="pdf") as doc:
            text = _join_pages(page.get_text() for page in doc)
        if text.strip():
            return normalise(text)
    except Exception:
        pass
    import pdfplumber

    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return normalise(_join_pages((p.extract_text() or "") for p in pdf.pages))


def normalise(text: str) -> str:
    text = text.replace(" ", " ").replace("\r", "").replace("\f", "\n\n")
    text = clean(text[:MAX_TEXT_CHARS])
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ---------------------------------------------------------------------------
# Sentences. Claims cite sentence numbers, so the split must be deterministic:
# the same text always gives the same numbers.
# ---------------------------------------------------------------------------
# Abbreviations that are followed by more of the same sentence.
_NEVER_END = {
    "ul", "al", "pl", "os", "ok", "nr", "art", "pkt", "ust", "poz", "par", "tzw", "m.in", "np", "tj", "tzn", "sp",
    "św", "prof", "dr", "inż", "mgr", "hab", "im", "gen", "woj", "pow", "gm", "str", "tel", "godz", "zob", "por",
    "ww", "ks", "red", "wg", "ca", "min", "maks", "max", "śp",
    "no", "nos", "mr", "mrs", "ms", "st", "vs", "approx", "e.g", "i.e", "fig", "sec", "cf", "est", "u.s", "u.k",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sept", "sep", "oct", "nov", "dec",
}
# Abbreviations that sometimes end a sentence ("w 2025 r.", "KGHM S.A.").
_MAY_END = {"r", "s.a", "o.o", "z.o.o", "p.s.a", "s.k.a", "sp.k", "sp.j", "tys", "mln", "mld", "itd", "itp", "inc", "ltd",
            "corp", "co", "plc"}
_BOUNDARY = re.compile(r"(?P<stop>(?<![.!?])[.!?]+[\"”»)\]]*)(?P<gap>\s+)|\n{2,}")
MAX_SENTENCE_CHARS = 2000    # tables and lists without full stops are cut at a space


def _ends_sentence(text: str, start: int, m: re.Match) -> bool:
    if not m.group("stop"):
        return True                                  # blank line
    nxt = text[m.end():m.end() + 1]
    if "\n\n" in m.group("gap") or not nxt:
        return True
    if nxt.isdigit() or nxt.islower():
        return False
    if not m.group("stop").startswith(".") or len(m.group("stop").rstrip("\"”»)]")) > 1:
        return True
    before = text[start:m.start()]
    word = re.split(r"[\s(\[„\"/]", before)[-1]
    low = word.lower()
    if low in _NEVER_END or (len(word) == 1 and word.isupper()):
        return False
    if low in _MAY_END:
        # "W 2025 r. Huta X ..." is an opening, not a sentence of its own.
        return len(before.split()) > 5
    return True


def sentence_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) character positions of every sentence, in order."""
    raw, start = [], 0
    for m in _BOUNDARY.finditer(text):
        if m.start() < start or not _ends_sentence(text, start, m):
            continue
        raw.append((start, m.end("stop") if m.group("stop") else m.start()))
        start = m.end()
    raw.append((start, len(text)))
    out = []
    for a, b in raw:
        while b - a > MAX_SENTENCE_CHARS:
            cut = max(text.rfind("\n", a + 1, a + MAX_SENTENCE_CHARS), text.rfind(" ", a + 1, a + MAX_SENTENCE_CHARS))
            cut = cut if cut > a else a + MAX_SENTENCE_CHARS
            out.append((a, cut))
            a = cut
        out.append((a, b))
    trimmed = []
    for a, b in out:
        while a < b and text[a].isspace():
            a += 1
        while b > a and text[b - 1].isspace():
            b -= 1
        if b > a:
            trimmed.append((a, b))
    return trimmed


def split_sentences(text: str) -> list[str]:
    return [text[a:b] for a, b in sentence_spans(text)]
