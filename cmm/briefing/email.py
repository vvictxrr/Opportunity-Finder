"""The one-page email: plain text to paste, and the same words as a Word file."""
from __future__ import annotations

from pathlib import Path

from .facts import Notes, plain, read_fit, said
from .layout_docx import write_docx


MAX_WORDS = 325               # with the notes, about one printed page


def email_blocks(rep) -> list:
    from .build import asks, strongest

    notes = Notes(rep.accepted)
    main, ideas = rep.main[:int(rep.set["email_leads"])], rep.ideas[:2]
    names = [rep.business(b) for b in dict.fromkeys(l.score.best_business for l in main)]
    out = [("p", [("b", f"Subject: {rep.country}: openings in metals and minerals")]), ("p", "Dear [name],"),
           ("p", f"I have looked at public sources on metals and minerals in {rep.country}"
                 + (f", with {' and '.join(names)} in mind" if names else "") + ". This is my own independent research.")]
    if main:
        out.append(("p", ("One opening has" if len(main) == 1 else "These openings have") + " enough evidence to discuss. None of this is advice to deal: the "
                    "scores are low where facts are missing, and each has a serious point against it." if all(l.score.low < 50 for l in main) else
                    "These openings have enough evidence to discuss. None of this is advice to deal, and each has a point against it."))
        for i, l in enumerate(main, 1):
            fit = read_fit(l.score.why_it_fits, l.claims, notes.copy())
            key = [c for c in fit.key if c not in fit.against] or l.claims
            q = (asks(rep, l) or l.score.unknowns or [""])[0]
            out.append(("p", [("b", f"{i}. {l.opp['title']}"), f" ({rep.business(l.score.best_business)}, score {l.range} of 100). ", *(said(key[0], notes) if key else []),
                              " Against it: ", *strongest(l, fit, notes), f" First question: {q}"]))
    else:
        out.append(("p", "I found no opening with enough evidence to put forward today, and I would rather say so than fill a list. None of this is advice to deal."))
    room = MAX_WORDS - sum(len(plain(b[1]).split()) for b in out) - 30         # 30: the closing lines and the draft mark
    if ideas and room >= 14 + sum(len(l.opp["title"].split()) for l in ideas):   # the attached note lists them anyway
        out.append(("p", "Ideas that need a check first: " + "; ".join(l.opp["title"].rstrip("?.") for l in ideas) + ". A basic fact is missing for each."))
    out += [("p", "A short note with all sources is attached. I would value your view on what is wrong or missing."),
            ("p", "Kind regards,"), ("p", rep.set["author"])]
    if tail := notes.end_page():
        out.append(("notes", tail))
    return out


def email_text(blocks, draft: str) -> str:
    lines = [draft, ""] if draft else []
    for b in blocks:
        if b[0] == "notes":
            lines += ["Notes", *[f"[{n}] {plain(r)}" + "".join(f" {x[2]}" for x in r if not isinstance(x, str) and x[0] == "link") for n, r in b[1]]]
        else:
            lines += [plain(b[1]), ""]
    return "\n".join(lines).rstrip() + "\n"


def write_email(rep, stem: Path, *, footer: str, draft: str, author: str = "") -> list[Path]:
    blocks = email_blocks(rep)
    docx = write_docx([blocks], stem.with_name(stem.name + ".docx"), footer=footer, draft=draft, title="Email version", author=author)
    txt = stem.with_name(stem.name + ".txt")
    txt.write_text(email_text(blocks, draft), encoding="utf-8")
    return [docx, txt]
