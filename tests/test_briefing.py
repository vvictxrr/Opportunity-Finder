"""The v2 briefing, email and digest. No network: the checked files in the repository fill a fresh database."""
import re
import subprocess
from dataclasses import replace
from datetime import date

import pymupdf
import pytest
from docx import Document

from cmm import db, scoring, store
from cmm.briefing import build
from cmm.briefing.build import build_pages, collect, generate_v2, lead_page
from cmm.briefing.digest import weekly_digest
from cmm.briefing.facts import Notes, plain, said
from cmm.commands import register_all
from cmm.config import ROOT, load_config
from cmm.curated import sync_curated
from cmm.market import ensure_trade_data

TODAY = date(2026, 12, 29)
CFG = load_config()
FOOTER = CFG["briefing"]["footer"]
DRAFT = CFG["briefing"]["draft_text"]


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    c = db.connect(tmp_path_factory.mktemp("db") / "t.sqlite")
    sync_curated(c, CFG)
    ensure_trade_data(c)
    return c


@pytest.fixture(scope="module")
def made(con, tmp_path_factory):
    return generate_v2(con, CFG, "PL", draft=True, out_dir=tmp_path_factory.mktemp("out"), today=TODAY)


@pytest.fixture
def leads(con, monkeypatch):
    """Make exactly n leads qualify, whatever the scorer thinks today."""
    real = scoring.score_opportunities(con, CFG, today=TODAY)
    against = {o["id"] for o in store.list_opportunities(con) if o["not_recommended"]}
    order = [s.opportunity_id for s in real if s.opportunity_id not in against]

    def set_to(n):
        fake = [replace(s, main_list=s.opportunity_id in order[:n], held_because=[] if s.opportunity_id in order[:n] else s.held_because or ["A basic fact is missing."])
                for s in real]
        monkeypatch.setattr(build.scoring, "score_opportunities", lambda *a, **k: fake)
        return collect(con, CFG, "PL", TODAY)
    return set_to


def pdf_pages(path):
    with pymupdf.open(path) as d:
        return [p.get_text() for p in d]


def words(text):
    return re.sub(r"\s+", "", text.replace("•", ""))


def body_text(doc):
    """Every word of a Word file's body, in order, tables and links included."""
    out = []
    for p in doc.element.body.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"):
        out.append(p.text or "")
    return "".join(out)


def main_part(pages):
    n = next(i for i, p in enumerate(pages) if "\nAppendix A" in "\n" + p.replace(DRAFT, ""))
    return n


def test_at_most_six_pages_before_the_appendix(made):
    pages = pdf_pages(made[0])
    assert main_part(pages) <= 6
    assert any("Full ranked list" in p for p in pages) and any("Sources" in p for p in pages)


def test_every_page_but_the_appendix_lists_fits_on_one_sheet(con, tmp_path):
    rep = collect(con, CFG, "PL", TODAY)
    pages, count, _ = build_pages(rep, tmp_path)
    assert count <= CFG["briefing"]["max_main_pages"]
    from cmm.briefing.layout_pdf import fits
    assert all(fits(p) for p in pages[:-1])


def test_footer_and_draft_mark_on_every_page(made):
    for path in (made[0],):
        for p in pdf_pages(path):
            assert FOOTER in p and p.count(DRAFT) == 1
    for path in made[1:3]:
        sec = Document(path).sections
        assert len(sec) == 1 and FOOTER in sec[0].footer.paragraphs[0].text and sec[0].header.paragraphs[0].text == DRAFT
        assert not sec[0].different_first_page_header_footer
    assert made[3].read_text(encoding="utf-8").startswith(DRAFT)


def test_draft_mark_can_be_switched_off_in_the_config(con, tmp_path):
    cfg = {**CFG, "briefing": {**CFG["briefing"], "draft_watermark": False}}
    out = generate_v2(con, cfg, "PL", out_dir=tmp_path, today=TODAY)
    assert all(DRAFT not in p and FOOTER in p for p in pdf_pages(out[0]))
    assert Document(out[1]).sections[0].header.paragraphs[0].text == ""
    assert DRAFT not in out[3].read_text(encoding="utf-8")


def test_word_and_pdf_have_the_same_words(made):
    pdf = ""
    for i, p in enumerate(pdf_pages(made[0]), 1):
        for once in (FOOTER, DRAFT):
            p = p.replace(once, "")
        p = re.sub(rf"^\s*Page {i}\n", "", p) if re.match(rf"\s*Page {i}\n", p) else re.sub(rf"\nPage {i}\s*$", "", p)
        pdf += words(p)
    word = words(body_text(Document(made[1])))
    header = words("RankOpportunityBest fitLowHighStatus")            # a table over two pages repeats its header in the PDF
    assert sorted(pdf.replace(header, "")) == sorted(word.replace(header, ""))


def test_polish_letters_survive(made):
    assert "Wiśniewicz" in pdf_pages(made[0])[0] and "Wiśniewicz" in Document(made[1]).sections[0].footer.paragraphs[0].text
    for text in ("".join(pdf_pages(made[0])), body_text(Document(made[1])), made[3].read_text(encoding="utf-8")):
        assert any(n in text for n in ("Małapanew", "śląskie", "Węglokoks")) and "\ufffd" not in text and "■" not in text


def test_every_claim_sentence_has_a_note_that_its_page_explains(con, tmp_path):
    rep = collect(con, CFG, "PL", TODAY)
    pages, _, notes = build_pages(rep, tmp_path)
    statements = {" ".join(c["statement"].split()).rstrip(".") for i, c in rep.accepted.items() if i in notes.printed and c["statement"]}
    assert statements

    def runs(b):
        if b[0] == "bullets":
            return b[1]
        if b[0] == "table":
            return [c for row in [b[1], *b[2]] for c in row]
        return [b[1]] if b[0] in ("p", "h2") else []

    seen = 0
    for blocks in pages[:-1]:
        explained = {n for b in blocks if b[0] == "notes" for n, _ in b[1]}
        used = set()
        for b in blocks:
            for r in runs(b):
                r = [r] if isinstance(r, str) else r
                used |= {n for x in r if not isinstance(x, str) and x[0] == "ref" for n in x[1]}
                for i, x in enumerate(r):
                    if isinstance(x, str) and any(s in x for s in statements):
                        assert any(not isinstance(y, str) and y[0] == "ref" for y in r[i + 1:i + 5]), x
                        seen += 1
        assert used == explained
    assert seen > 20


def test_a_note_gives_source_dates_level_and_label(con):
    c = next(c for c in store.list_claims(con) if c["published_date"] and c["label"] == "stated")
    notes = Notes({c["id"]: c})
    said(c, notes)
    text = plain(notes.end_page()[0][1])
    assert c["source_name"].rstrip(".") in text and "published " in text and "read " in text and "stated by the source" in text


@pytest.mark.parametrize("label,mark", [("inferred", "[Inferred]"), ("unverified", "[Not verified]")])
def test_weak_facts_are_marked_in_the_text_itself(con, label, mark):
    c = {**store.list_claims(con)[0], "label": label}
    assert mark in plain(said(c, Notes({c["id"]: c})))


def test_a_claim_that_is_not_accepted_cannot_be_printed(con):
    c = store.list_claims(con)[0]
    with pytest.raises(ValueError):
        said(c, Notes({}))


@pytest.mark.parametrize("status", ["rejected", "review"])
def test_rejected_and_waiting_claims_never_reach_a_report(tmp_path, status):
    c = db.connect(tmp_path / "x.sqlite")
    sync_curated(c, CFG)
    ensure_trade_data(c)
    rep = collect(c, CFG, "PL", TODAY)
    lead = rep.main[0] if rep.main else rep.leads[0]
    shown = lead.claims[0]
    c.execute("UPDATE claims SET status=? WHERE id=?", (status, shown["id"]))
    c.commit()
    out = generate_v2(c, CFG, "PL", out_dir=tmp_path / "o", today=TODAY)
    phrase = words(shown["statement"].rstrip("."))
    for text in ("".join(pdf_pages(out[0])), body_text(Document(out[1])), out[3].read_text(encoding="utf-8")):
        assert phrase not in words(text)


@pytest.mark.parametrize("n", [0, 1, 5])
def test_the_main_list_is_never_padded(leads, tmp_path, n):
    rep = leads(n)
    pages, count, _ = build_pages(rep, tmp_path)
    first = "\n".join(plain(b[1]) for b in pages[0] if b[0] in ("p", "h2"))
    tables = [b for b in pages[0] if b[0] == "table"]
    held = {l.opp["title"] for l in rep.leads if not l.score.main_list}
    assert len(rep.main) == n and count == 3 + min(n, 3)
    if n:
        assert len(tables[0][2]) == n
        assert not any(t in plain(row[0]) for row in tables[0][2] for t in held)
    else:
        assert "No opportunity in our records is well enough supported" in first and tables[0][1][0] == "Idea and business"
    assert ("did not find them" in first) == (0 < n < 3)
    assert "Ideas to check first" in first
    assert "not advice to deal" in first or n == 0
    titles = [plain(p[0][1]) for p in pages]
    assert sum(any(l.opp["title"] in t for t in titles) for l in rep.main) == n
    # the page numbers printed on page 1 are right
    assert all(l.opp["title"] in titles[l.page - 1] for l in rep.main)


def test_held_and_advised_against_leads_are_not_on_the_main_list(con):
    rep = collect(con, CFG, "PL", TODAY)
    assert all(l.score.main_list and not l.opp["not_recommended"] for l in rep.main)
    assert not {l.opp["id"] for l in rep.main} & {l.opp["id"] for l in rep.ideas}
    assert not any(l.opp["not_recommended"] for l in rep.ideas)


def test_a_check_that_nobody_made_is_never_shown_as_passed(con):
    rep = collect(con, CFG, "PL", TODAY)
    checked = 0
    for l in rep.leads:
        gates = [g for g in l.best.gates if g.outcome == "not_checked"]
        if gates and not l.opp["not_recommended"]:
            text = "\n".join(plain(r) for b in lead_page(rep, l, "", 0, Notes(rep.accepted)) if b[0] == "bullets" for r in b[1])
            line = next(t for t in text.splitlines() if t.startswith("Not checked yet: "))
            assert all(g.label.lower() in line for g in gates)
            checked += 1
    assert checked


def test_each_lead_page_has_all_its_parts(con):
    rep = collect(con, CFG, "PL", TODAY)
    for l in rep.main:
        for level in (0, 7):
            heads = [plain(b[1]) for b in lead_page(rep, l, "", level, Notes(rep.accepted)) if b[0] == "h2"]
            for part in ("What it is", "Why it may fit", "Rough size", "Risks", "Questions to ask", "Next step"):
                assert any(h.startswith(part) for h in heads), (part, level)


def test_the_email_is_short_and_carries_the_caution(con, made):
    text = made[3].read_text(encoding="utf-8")
    body = text.split("\nNotes\n")[0]
    assert len(body.split()) < 330
    assert "None of this is advice to deal" in body
    assert "\u2014" not in text and "meeting" not in body.lower() and "coffee" not in body.lower()
    assert words(text.split("\nNotes\n")[0].replace(DRAFT, "")) == words(body_text(Document(made[2])).split("Notes[1]")[0])


def test_house_style_and_blocked_words(made):
    for text in ("".join(pdf_pages(made[0])), made[3].read_text(encoding="utf-8")):
        assert "\u2014" not in text
        for bad in (*CFG["briefing"]["blocked_phrases"], "coffee", "exciting", "unique opportunity"):
            assert bad.lower() not in text.lower()


def test_a_number_without_a_claim_is_dropped_and_logged(con):
    rep = collect(con, CFG, "PL", TODAY)
    lead = rep.leads[0]
    assert build.curated(rep, "Can you take 98765 tonnes?", lead.claims) == ""
    assert any("98765" in t for t in rep.left_out)


def test_git_ignores_the_private_folder():
    folder = CFG["briefing"]["reports_dir"]
    r = subprocess.run(["git", "check-ignore", f"{folder}/x.pdf"], cwd=ROOT, capture_output=True)
    if r.returncode == 128:
        pytest.skip("not a git checkout")
    assert r.returncode == 0
    assert not subprocess.run(["git", "ls-files", folder], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout


def test_digest_lists_only_what_is_new(tmp_path):
    c = db.connect(tmp_path / "d.sqlite")
    sync_curated(c, CFG)
    c.execute("UPDATE opportunities SET created_at='2026-11-01T00:00:00+00:00'")
    c.execute("UPDATE claims SET created_at='2026-11-01T00:00:00+00:00'")
    new = next(o for o in store.list_opportunities(c) if not o["not_recommended"])
    c.execute("UPDATE opportunities SET created_at='2026-12-28T00:00:00+00:00' WHERE id=?", (new["id"],))
    fact, hidden = [x for x in store.list_claims(c) if x["field"] != "context"][:2]
    c.execute("UPDATE claims SET created_at='2026-12-28T00:00:00+00:00' WHERE id IN (?,?)", (fact["id"], hidden["id"]))
    c.execute("UPDATE claims SET status='rejected' WHERE id=?", (hidden["id"],))
    c.commit()
    for nid, day in (("111-2026", "2026-12-27"), ("222-2026", "2026-10-01")):
        store.save_tender(c, source="ted", notice_id=nid, title=f"Dostawa żużla {nid}", buyer_name="Huta", published_date=day, accessed_date="2026-12-28",
                          source_url=f"https://ted.europa.eu/en/notice/-/detail/{nid}")
    pdf, docx = weekly_digest(c, CFG, since="2026-12-22", today=TODAY, out_dir=tmp_path)
    text = " ".join("".join(pdf_pages(pdf)).split())
    assert "New leads (1)" in text and new["title"] in text
    assert "New or changed signals (1)" in text and words(fact["statement"]) in words(text) and words(hidden["statement"]) not in words(text)
    assert "New tenders (1)" in text and "żużla 111-2026" in text and "222-2026" not in text
    assert FOOTER in text and DRAFT in text and "not advice to deal" in text
    page_marks = words(DRAFT + FOOTER) + "Page1"
    assert sorted(words(body_text(Document(docx))) + page_marks) == sorted(words(text))


def test_digest_with_nothing_new_says_so(con, tmp_path):
    pdf, _ = weekly_digest(con, CFG, since="2027-02-01", today=date(2027, 2, 8), out_dir=tmp_path)
    assert "New leads (0) None." in " ".join("".join(pdf_pages(pdf)).split())


def test_commands_exist():
    import argparse
    p = argparse.ArgumentParser()
    register_all(p.add_subparsers(dest="cmd"))
    assert p.parse_args(["digest", "--since", "2026-12-22"]).since == "2026-12-22"
    assert p.parse_args(["email", "--no-draft"]).no_draft
