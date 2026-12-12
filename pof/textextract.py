"""Turn fetched bytes (HTML, PDF, plain text) into clean text."""
from __future__ import annotations

import io
import re

from bs4 import BeautifulSoup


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
            text = "\n\n".join(page.get_text() for page in doc)
        if text.strip():
            return normalise(text)
    except Exception:
        pass
    import pdfplumber

    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return normalise("\n\n".join((p.extract_text() or "") for p in pdf.pages))


def normalise(text: str) -> str:
    text = text.replace(" ", " ").replace("\r", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-ZĄĆĘŁŃÓŚŹŻ0-9\"„(])|\n{2,}", text)
    return [p.strip() for p in parts if p and p.strip()]
