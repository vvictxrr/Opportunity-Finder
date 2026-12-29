"""Make scraped or hand-written text safe to show in the dashboard.

Use esc() on every piece of text that did not come from our own code before
putting it in st.markdown, and safe_url() on every link."""
from __future__ import annotations

import html
import re
from urllib.parse import urlsplit

_MARKDOWN = re.compile(r"([\\`*_{}\[\]()#+!|~$:])")


def esc(text) -> str:
    """Show text exactly as written: no HTML, links, images, formatting, maths or emoji codes."""
    s = html.escape(re.sub(r"\s+", " ", str(text if text is not None else "")).strip(), quote=False)
    s = _MARKDOWN.sub(r"\\\1", s)
    # A backslash does not stop automatic links, icons and emoji codes. An invisible joiner does.
    s = re.sub(r":(?=//|[a-zA-Z_+-])", ":\u2060", s)
    s = re.sub(r"(?i)\b(www)\.", "\\1\u2060\\.", s)
    return re.sub(r"^([-=]|\d+(?=\.))", lambda m: "\\" + m[0] if not m[0].isdigit() else m[0] + "\\", s)


def safe_url(url) -> str:
    """The link if it is a plain web address, else ''."""
    u = str(url or "").strip()
    try:
        parts = urlsplit(u)
    except ValueError:
        return ""
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc or re.search(r"[\s<>\"'`\\]", u):
        return ""
    return u.replace("(", "%28").replace(")", "%29")


def link(label, url) -> str:
    """A markdown link, or only the label if the address is not safe."""
    u = safe_url(url)
    return f"[{esc(label)}]({u})" if u else esc(label)
