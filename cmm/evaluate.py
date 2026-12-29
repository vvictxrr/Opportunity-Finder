"""How good is the reading? Compares claims with hand-labelled documents.

Every data/eval/labels/*.yaml describes one document (format: data/eval/README.md).
A new file is picked up by itself. Results go to data/eval/results/<method>.json
and docs/EVAL.md is written from those.

What is compared: the claims the checker accepted, because only they are used.
A label is found only if company, field and yes/no meaning all agree."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import ai, db
from .ai import CostCapReached, CostGuard
from .claim_fields import FIELDS, SPECS
from .config import NO_KEY_MESSAGE, api_key, load_config, resolve
from .entities import EntityIndex, index_for, name_key
from .extract_schema import ASSERTIONS, Source, validate_payload
from .extractor import (RULES_VERSION, ApiTrouble, PartNotRead, prompt_version, read_with_ai, rules_extract_document, schema_version)
from .leads import load_watchlist
from .quantities import parse_quantities, phrase_in, same_number
from .sources.inbox import parse_text_file
from .textextract import html_to_text, pdf_to_text

EVAL_DIR = "data/eval"
MIN_CASES_FOR_A_RATE = 20       # below this a signal gets counts only (research/methods.md 6.2)
DOC_KEYS = {"file", "url", "lang", "split", "note", "labelled_by", "labelled_on", "relevant", "opportunity_types", "scope", "claims"}
CLAIM_KEYS = {"entity", "aliases", "krs", "field", "or_fields", "status", "quote", "value_text", "date_text", "counterparty", "optional", "note"}


class LabelError(ValueError):
    pass


# ---------------------------------------------------------------- labels
def _read(path: Path) -> tuple[dict, str]:
    s = path.suffix.lower()
    if s == ".pdf":
        return {}, pdf_to_text(path.read_bytes())
    if s in (".html", ".htm"):
        t, text = html_to_text(path.read_text(encoding="utf-8", errors="replace"))
        return {"TITLE": t}, text
    return parse_text_file(path.read_text(encoding="utf-8", errors="replace"))


def find_document(name: str, root: Path) -> Path | None:
    """docs/ is in git. docs_local/ is not: it holds texts we may not republish."""
    for folder in ("docs", "docs_local"):
        p = root / folder / name
        if p.exists():
            return p
    return None


def check_label(d, name: str, root: Path) -> list[str]:
    """Every mistake in one label file, in plain words."""
    if not isinstance(d, dict):
        return [f"{name}: must be a mapping with file, lang, relevant and claims"]
    out = [f"unknown key '{k}'" for k in d if k not in DOC_KEYS]
    out += [f"'{k}' is missing" for k in ("file", "lang", "relevant", "claims") if d.get(k) is None]
    if not isinstance(d.get("relevant"), bool):
        out.append("relevant must be true or false")
    if d.get("split", "dev") not in ("dev", "test"):
        out.append("split must be dev or test")
    scope = d.get("scope") or {}
    if scope.get("fields", "all") != "all":
        out += [f"scope: unknown field '{f}'" for f in scope["fields"] if f not in SPECS]
    if scope.get("statuses", "all") != "all":
        out += [f"scope: unknown status '{s}'" for s in scope["statuses"] if s not in ASSERTIONS]
    path = find_document(str(d.get("file")), root)
    text = _read(path)[1] if path else None
    for n, c in enumerate(d.get("claims") or [], 1):
        at = f"claim {n}"
        out += [f"{at}: unknown key '{k}'" for k in c if k not in CLAIM_KEYS]
        out += [f"{at}: '{k}' is missing" for k in ("entity", "field", "status", "quote") if not c.get(k)]
        out += [f"{at}: unknown field '{f}'" for f in [c.get("field"), *(c.get("or_fields") or [])] if f and f not in SPECS]
        if c.get("status") and c["status"] not in ASSERTIONS:
            out.append(f"{at}: unknown status '{c['status']}'")
        if text is None:
            continue
        for k in ("entity", "quote", "value_text", "date_text", "counterparty"):
            if c.get(k) and not phrase_in(str(c[k]), text):
                out.append(f"{at}: {k} is not in the document word for word: {str(c[k])[:70]!r}")
        for k in ("value_text", "date_text"):
            if c.get(k) and c.get("quote") and not phrase_in(str(c[k]), c["quote"]):
                out.append(f"{at}: {k} must be inside the quote")
    return [f"{name}: {x}" for x in out]


def load_labels(root: Path, *, split: str = "", lang: str = "") -> list[dict]:
    """Raises LabelError listing every mistake in every file."""
    labels, errors, seen = [], [], {}
    for p in sorted((root / "labels").glob("*.yaml")):
        try:
            d = yaml.safe_load(p.read_text(encoding="utf-8"))
        except yaml.YAMLError as e:
            errors.append(f"{p.name}: not valid YAML: {e}")
            continue
        mistakes = check_label(d, p.name, root)
        errors += mistakes
        if mistakes:
            continue
        if d["file"] in seen:
            errors.append(f"{p.name}: {d['file']} is already labelled in {seen[d['file']]}")
        seen[d["file"]] = p.name
        if (not split or d.get("split", "dev") == split) and (not lang or d["lang"] == lang):
            labels.append(d)
    if errors:
        raise LabelError("Label files need fixing:\n  " + "\n  ".join(errors))
    return labels


# ---------------------------------------------------------------- statistics
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """95% Wilson range for k out of n."""
    if n == 0:
        return None
    p, z2 = k / n, z * z
    mid, half = p + z2 / (2 * n), z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
    return max(0.0, (mid - half) / (1 + z2 / n)), min(1.0, (mid + half) / (1 + z2 / n))


COUNTS = ("found", "false", "missed", "wrong_company", "wrong_polarity", "repeats", "not_judged", "held", "refused",
          "status_exact", "values_right", "values")


def _zero() -> dict:
    return dict.fromkeys(COUNTS, 0)


@dataclass
class DocScore:
    file: str
    lang: str
    total: dict = field(default_factory=_zero)
    by_field: dict = field(default_factory=dict)
    details: list[str] = field(default_factory=list)
    unread: str = ""
    triage: str = ""             # yes | no | unsure | failed, or "" if there was no first pass
    triage_lost: bool = False    # relevant, but a clear "no" would have stopped it
    relevant: bool = True

    def count(self, what: str, fieldname: str, detail: str = "") -> None:
        self.total[what] += 1
        self.by_field.setdefault(fieldname, _zero())[what] += 1
        if detail:
            self.details.append(f"{what.replace('_', ' ')}: {detail}")


# ---------------------------------------------------------------- comparing one document
def _same_company(index: EntityIndex, label: dict, name: str) -> bool:
    """The same normalised name, or both lead to the same known company. Never a part of a name."""
    names = [label["entity"], *(label.get("aliases") or [])]
    if name_key(name) in {name_key(n) for n in names}:
        return True
    ids = {m.entity_id for m in map(index.match, names) if m.status == "matched"}
    m = index.match(name)
    return m.status == "matched" and m.entity_id in ids


def _sentences_of(quote: str, source: Source) -> set[int]:
    return {i for i, s in source.numbered() if phrase_in(quote, s) or (len(s) >= 20 and phrase_in(s, quote))}


def _value_right(label: dict, claim: dict, lang: str) -> bool:
    want, got = parse_quantities(label["value_text"], lang), parse_quantities(claim["value_text"], lang)
    if want:
        return bool(got) and any(same_number(a, b) and a.currency == b.currency and a.unit == b.unit for a in want for b in got)
    return phrase_in(label["value_text"], claim["value_text"]) or phrase_in(claim["value_text"], label["value_text"])


def _in_scope(d: dict, claim: dict) -> bool:
    scope = d.get("scope") or {}
    fields, statuses = scope.get("fields", "all"), scope.get("statuses", "all")
    return (fields == "all" or claim["field"] in fields) and (statuses == "all" or claim["assertion"] in statuses)


def score_document(d: dict, claims: list[dict], source: Source, index: EntityIndex) -> DocScore:
    """claims: rows from validate_payload, with every status."""
    out = DocScore(d["file"], d["lang"], relevant=d["relevant"])
    labels = [{**c, "_ids": _sentences_of(c["quote"], source), "_by": None} for c in d["claims"]]
    fits = lambda l, c: c["field"] in (l["field"], *(l.get("or_fields") or []))                       # noqa: E731
    yes = lambda status: status == "asserted"                                                         # noqa: E731
    near = lambda l, c: len(l["_ids"] & set(c["sentence_ids"]))                                       # noqa: E731
    usable = [c for c in claims if c["status"] == "accepted"]
    left = []
    # 1. Pair each accepted claim with a free label, those citing the same sentence first.
    pairs = sorted(((near(l, c), -i, -j) for i, l in enumerate(labels) for j, c in enumerate(usable)
                    if fits(l, c) and yes(l["status"]) == yes(c["assertion"]) and _same_company(index, l, c["name_as_written"])),
                   reverse=True)
    paired = {}
    for _, i, j in pairs:
        if labels[-i]["_by"] is None and -j not in paired:
            labels[-i]["_by"], paired[-j] = usable[-j], labels[-i]
    for j, c in enumerate(usable):
        l = paired.get(j)
        if l is None:
            left.append(c)
            continue
        if l.get("optional"):
            out.count("not_judged", c["field"])
            continue
        out.count("found", l["field"])
        out.total["status_exact"] += c["assertion"] == l["status"]
        if l.get("value_text"):
            right = _value_right(l, c, d["lang"])
            out.count("values", l["field"])
            if right:
                out.count("values_right", l["field"])
            else:
                out.details.append(f"value differs: {l['field']}: {c['value_text']!r}, label says {l['value_text']!r}")
    # 2. What is left is a repeat, a wrong meaning, a wrong company or simply wrong.
    for c in left:
        what = f"{c['field']} ({c['assertion']}) for {c['name_as_written']}: {c['quote_original'][:120]!r}"
        same = [l for l in labels if fits(l, c) and _same_company(index, l, c["name_as_written"])]
        if any(yes(l["status"]) == yes(c["assertion"]) for l in same):
            out.count("repeats", c["field"])
        elif any(near(l, c) for l in same):
            out.count("wrong_polarity", c["field"], what)
            out.count("false", c["field"])
        elif any(fits(l, c) and near(l, c) and yes(l["status"]) == yes(c["assertion"]) for l in labels):
            out.count("wrong_company", c["field"], what)
            out.count("false", c["field"])
        elif not _in_scope(d, c):
            out.count("not_judged", c["field"])
        else:
            out.count("false", c["field"], what)
    # 3. Labels nobody found, and whether the checker had held them back.
    for l in labels:
        if l["_by"] is not None or l.get("optional"):
            continue
        out.count("missed", l["field"], f"{l['field']} ({l['status']}) for {l['entity']}: {l['quote'][:120]!r}")
        behind = [c for c in claims if c["status"] != "accepted" and fits(l, c) and yes(l["status"]) == yes(c["assertion"])
                  and _same_company(index, l, c["name_as_written"])]
        if behind:
            held = next((c for c in behind if c["status"] == "review"), None)
            out.count("held" if held else "refused", l["field"], "; ".join((held or behind[0])["reasons"]))
    return out


def add_up(scores: list[DocScore]) -> dict:
    total, by_field = _zero(), {}
    for s in scores:
        for k in COUNTS:
            total[k] += s.total[k]
        for f, row in s.by_field.items():
            slot = by_field.setdefault(f, _zero())
            for k in COUNTS:
                slot[k] += row[k]
    judged, true = total["found"] + total["false"], total["found"] + total["missed"]
    relevant = [s for s in scores if s.relevant and s.triage]
    kept = sum(not s.triage_lost for s in relevant)
    return {"documents": len(scores), "unread": sum(bool(s.unread) for s in scores), **total,
            "precision": total["found"] / judged if judged else None, "precision_range": wilson(total["found"], judged),
            "recall": total["found"] / true if true else None, "recall_range": wilson(total["found"], true),
            "triage_relevant": len(relevant), "triage_kept": kept, "triage_range": wilson(kept, len(relevant)),
            "by_field": {f: by_field[f] for f in FIELDS if f in by_field}}


# ---------------------------------------------------------------- running
def _document(d: dict, path: Path) -> dict:
    meta, text = _read(path)
    return {"text": text, "title": meta.get("TITLE", ""), "published": meta.get("DATE", ""), "url": d.get("url", ""), "lang": d["lang"],
            "sha256": ai.sha(text)}


def evaluate(labels: list[dict], method: str, cfg: dict, root: Path, *, guard: CostGuard, con=None, client=None, run_id=None,
             log=print) -> tuple[list[DocScore], dict]:
    """Score every labelled document that is on this computer. Unread ones count as misses."""
    wl = load_watchlist(cfg)
    index = index_for(wl)
    scores, info = [], {"no_text": [], "stopped": ""}
    errors = 0
    for d in labels:
        path = find_document(d["file"], root)
        if path is None:
            info["no_text"].append(d["file"])
            continue
        doc = _document(d, path)
        source = Source(doc["text"], doc["lang"], doc["published"])
        triage, unread = None, ""
        try:
            if method == "ai":
                triage, payload, _ = read_with_ai(doc, cfg, guard, con=con, client=client, run_id=run_id)
            else:
                payload, _ = validate_payload(rules_extract_document(doc, wl, cfg, index), doc["text"], cfg, lang=doc["lang"],
                                              published=doc["published"])
            errors = 0
        except CostCapReached as e:
            info["stopped"] = str(e)
            break
        except (PartNotRead, ApiTrouble) as e:
            unread, payload = str(e), {"claims": []}
            errors = errors + 1 if isinstance(e, ApiTrouble) else 0
            if isinstance(e, ApiTrouble) and (e.status == "auth_error" or errors >= int(cfg["ai"]["max_errors_in_a_row"])):
                info["stopped"] = "the API key was refused" if e.status == "auth_error" else f"API errors: {e}"
                break
        s = score_document(d, payload["claims"], source, index)
        s.unread = unread
        if triage:
            s.triage, s.triage_lost = triage.relevant, bool(d["relevant"] and triage.clear_no)
        scores.append(s)
        log(f"  {d['file']}: found {s.total['found']}, false {s.total['false']}, missed {s.total['missed']}"
            + (f" (NOT READ: {unread})" if unread else ""))
    return scores, info


def result_record(method: str, scores: list[DocScore], info: dict, cfg: dict, guard: CostGuard, split: str) -> dict:
    out = {"method": method, "date": db.now()[:10], "split": split or "all", "all": add_up(scores), "no_text": info["no_text"],
           "stopped": info["stopped"],
           "languages": {l: add_up([s for s in scores if s.lang == l]) for l in sorted({"pl", "en"} | {s.lang for s in scores})},
           "documents": [{"file": s.file, "lang": s.lang, "unread": s.unread, "triage": s.triage, "details": s.details,
                          **{k: s.total[k] for k in ("found", "false", "missed")}} for s in scores]}
    if method == "ai":
        out.update(models={t: ai.tier_config(cfg, t)["model"] for t in ("triage", "extract", "support")},
                   prompt_version=prompt_version(), schema_version=schema_version(), cost_usd=round(guard.spent, 4))
    else:
        out["rules_version"] = RULES_VERSION
    return out


def _rate(k: int, n: int) -> str:
    if not n:
        return "no cases"
    lo, hi = wilson(k, n)
    return f"{k} of {n} = {k / n:.0%} (range {lo:.0%} to {hi:.0%})"


def _table(r: dict) -> list[str]:
    out = ["| Field | Found | False | Missed | Wrong company | Wrong meaning | Precision | Recall |", "|---|---|---|---|---|---|---|---|"]
    for f, c in r["by_field"].items():
        judged, true = c["found"] + c["false"], c["found"] + c["missed"]
        if not judged + true:
            continue
        rate = lambda k, n: _rate(k, n) if n >= MIN_CASES_FOR_A_RATE else "too few"                    # noqa: E731
        out.append(f"| {SPECS[f].label} | {c['found']} | {c['false']} | {c['missed']} | {c['wrong_company']} | {c['wrong_polarity']} | "
                   f"{rate(c['found'], judged)} | {rate(c['found'], true)} |")
    return out if len(out) > 2 else ["No labelled or found claims."]


def _block(title: str, r: dict, method: str) -> list[str]:
    if not r["documents"]:
        return [f"**{title}:** no labelled documents were scored.", ""]
    out = [f"**{title}:** {r['documents']} documents.", "",
           f"- Precision (are the claims right?): {_rate(r['found'], r['found'] + r['false'])}",
           f"- Recall (were they found?): {_rate(r['found'], r['found'] + r['missed'])}",
           f"- Wrong company: {r['wrong_company']}. Wrong meaning (yes for no, or no for yes): {r['wrong_polarity']}. The target for both is zero.",
           f"- Amounts and values right: {_rate(r['values_right'], r['values'])}",
           f"- Missed claims that were seen but held for a person: {r['held']}; thrown out by the checker: {r['refused']}",
           f"- Repeats of a claim already counted: {r['repeats']}. Outside what the labels cover, so not judged: {r['not_judged']}"]
    if method == "ai":
        out += [f"- Relevant documents kept by the first pass: {_rate(r['triage_kept'], r['triage_relevant'])}",
                f"- Documents the AI could not read, counted as missed: {r['unread']}"]
    return out + ["", *_table(r), ""]


def _checker_table(first: str, rows: list[tuple[str, dict | None, dict]], right: bool = True, wrong: bool = True) -> list[str]:
    """rows: (name, counts before the fixes, counts now)."""
    head = [first] + (["Right replies let through: before", "now"] if right else []) + (["Wrong replies stopped: before", "now"] if wrong else [])
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for name, old, new in rows:
        cells = [name]
        for use, k, n in ((right, "accepted", "right"), (wrong, "stopped", "wrong")):
            if use:
                cells += [_rate(old[k], old[n]) if old else "not measured", _rate(new[k], new[n])]
        out.append("| " + " | ".join(cells) + " |")
    return out + [""]


def checker_section(r: dict | None) -> list[str]:
    """The checker test (cmm/checker_eval.py). It says nothing about any AI."""
    from .checker_eval import WRONG

    out = ["## Checker test with hand-written replies", ""]
    if r is None:
        return out + ["Not run yet: `python -m cmm.checker_eval`.", ""]
    before = (r.get("before") or {}).get("splits") or {}
    out += ["**This is not AI accuracy.** No AI was called. For each labelled fact a right AI-style reply and several wrong ones were written "
            "by hand or by a fixed rule. The test counts how many right ones the claim checker lets through and how many wrong ones it stops "
            "(held for a person, or thrown out).", "",
            f"Run on {r['date']} with `python -m cmm.checker_eval`: {r['documents']} documents. Some texts may not be republished, so a copy of the "
            "repository without `data/eval/docs_local/` gives other numbers.", "",
            "- The checker was changed using the dev documents only. The test documents were kept out of that work.",
            "- \"Before\" is the checker before those changes, on the same replies.",
            "- The replies were written by the same AI agent that made the labels and later changed the checker. It had read the word lists first. "
            "It then wrote the replies for the test documents too, so it knew those texts. Treat the test figures as optimistic.",
            "- After the fixes the agent looked at the failures on the test documents. One word was added after that, for the dev document 16; "
            "it changed no test figure. Any further tuning needs new test documents.",
            "- The replies come in groups of one fact each, so they are not independent, and the true uncertainty is larger than the range.",
            "- A wrong reply can be stopped for a reason that would stop the right one too. \"Counted strictly\" leaves those cases out.",
            "- The checker cannot tell which of two companies in one sentence is meant. The later AI support check is meant for that. It is not tested here.", ""]
    names = {"all": "All", "pl": "Polish", "en": "English"}
    for split, title in (("test", "Test documents (the figures that count)"), ("dev", "Dev documents (used for the fixes)")):
        now, old = r["splits"][split], before.get(split) or {}
        out += [f"### {title}", ""]
        out += _checker_table("Language", [(names[l], old.get(l), now[l]) for l in names if now.get(l)])
        x = now["all"]
        out += [f"Counted strictly, wrong replies stopped: {_rate(x['strict_stopped'], x['strict'])}.", ""]
        olds = (old.get("all") or {}).get("kinds") or {}
        out += _checker_table("Kind of wrong reply", [(t, olds.get(k), x["kinds"][k]) for k, t in WRONG.items() if x["kinds"][k]["wrong"]], right=False)
        olds = (old.get("all") or {}).get("fields") or {}
        out += [f"By field. Fewer than {MIN_CASES_FOR_A_RATE} cases say little, and most fields have fewer. Fields without a right reply had only false claims.", ""]
        out += _checker_table("Field", [(SPECS[f].label, olds.get(f), x["fields"][f]) for f in FIELDS if f in x["fields"]])
    return out


def write_report(root: Path, path: Path | None = None) -> Path:
    """docs/EVAL.md from every saved result, so no run wipes out another one's section."""
    folder, path = root / "results", path or resolve("docs/EVAL.md")
    saved = {m: json.loads((folder / f"{m}.json").read_text(encoding="utf-8")) if (folder / f"{m}.json").exists() else None
             for m in ("ai", "rules", "checker", "relabel")}
    path.write_text(report(saved), encoding="utf-8", newline="\n")
    return path


def report(results: dict[str, dict | None]) -> str:
    out = ["# Evaluation: how well the tool reads documents", ""]
    if results.get("ai") is None:
        out += ["> **How accurate the AI reading is has not been measured.** There was no API key, so no AI was ever called. Nothing on this page "
                "says how often the AI is right or what it misses. To measure it, put your key in place (`docs/FIRST_AI_RUN.md`) and run, on Windows:",
                ">", "> `py -m cmm.pipeline eval --method ai --dry-run` (shows the cost, spends nothing)", ">",
                "> `py -m cmm.pipeline eval --method ai --max-cost 5` (stops at 5 US dollars)", ""]
    out += [
           "Written by `python -m cmm.pipeline eval` and `python -m cmm.checker_eval`. Do not edit by hand. The label format is in `data/eval/README.md`.", "",
           "How to read this:", "",
           "- Only claims that the checker accepted are scored. A claim counts as found if company, field and meaning all agree with a label.",
           "- \"Range\" is the 95% Wilson range. With few cases it is wide, and then the percentage alone means little.",
           "- Claims from one document are not independent, so the true uncertainty is larger than the range shows.",
           f"- A single field gets a percentage only with {MIN_CASES_FOR_A_RATE} or more cases.",
           "- Labels are made by reading the document, before seeing what the tool found.", ""]
    if results.get("relabel"):
        out += [results["relabel"]["text"], ""]
    out += checker_section(results.get("checker"))
    for method, title in (("ai", "AI reading"), ("rules", "Free English rules (not AI)")):
        r = results.get(method)
        out += [f"## {title}", ""]
        if r is None:
            out += ["**Not measured yet.** " + ("No evaluation has been run with a real API key. The AI steps were tested only with replies "
                    "written by hand, which says nothing about how accurate the AI is. Steps: `docs/FIRST_AI_RUN.md`." if method == "ai"
                    else "Run `python -m cmm.pipeline eval`."), ""]
            continue
        version = (f"Models: {', '.join(f'{k} {v}' for k, v in r['models'].items())}. Prompt {r['prompt_version']}, schema "
                   f"{r['schema_version']}. Paid in this run: USD {r['cost_usd']:.4f}; saved replies are reused at no cost."
                   if method == "ai" else f"Version: {r['rules_version']}. The rules read English only, and only companies on the watchlist.")
        out += [f"Run on {r['date']}, split: {r['split']}. {version}", ""]
        if r["stopped"]:
            out += [f"**Incomplete: the run stopped early ({r['stopped']}).** The figures cover only the documents read before that.", ""]
        if r["no_text"]:
            out += [f"Labelled but not scored, because the text is not on this computer: {', '.join(r['no_text'])}", ""]
        out += _block("All languages", r["all"], method)
        for lang, name in (("pl", "Polish"), ("en", "English")):
            out += _block(name, r["languages"][lang], method)
        for lang, x in r["languages"].items():
            if lang not in ("pl", "en"):
                out += _block(f"Language '{lang}'", x, method)
        out += ["### Document by document", ""]
        for d in r["documents"]:
            out.append(f"- `{d['file']}` ({d['lang']}): found {d['found']}, false {d['false']}, missed {d['missed']}"
                       + (f". Not read: {d['unread']}" if d["unread"] else ""))
            out += [f"  - {x}" for x in d["details"]]
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def estimate(labels: list[dict], cfg: dict, root: Path, guard: CostGuard, log=print) -> float:
    from .ai_steps import Estimate
    from .extractor import _add_estimate, _Reader

    est, con = Estimate(guard, cfg), db.connect()
    for d in labels:
        path = find_document(d["file"], root)
        if path:
            doc = _document(d, path)
            missing = _Reader(doc, cfg, guard, con).missing_chars()
            if missing:
                _add_estimate(est, cfg, doc, missing, False)
    log("Estimate only. No AI call was made and nothing was spent.")
    for line in est.lines() if est.tiers else ["Every labelled document has a saved AI reading, so the evaluation is free or almost free."]:
        log(line)
    log(f"Cap for a run: USD {guard.limit:.2f}.")
    return est.cost


def main(method: str = "rules", *, split: str = "", lang: str = "", dry_run: bool = False, check: bool = False,
         max_cost: float | None = None, cfg: dict | None = None, root: Path | None = None, report_path: Path | None = None,
         log=print) -> dict | None:
    """Returns the result record, or None if nothing was scored. Only a full run
    (no split or language filter) replaces the saved result and the report."""
    cfg, root = cfg or load_config(), root or resolve(EVAL_DIR)
    if max_cost is not None and not 0 < max_cost < float("inf"):
        raise ValueError("--max-cost must be a positive number of US dollars")
    labels = load_labels(root, split=split, lang=lang)
    if check:
        there = sum(find_document(d["file"], root) is not None for d in labels)
        log(f"{len(labels)} label files are correct; {there} have their text on this computer.")
        return None
    guard = CostGuard(cfg["ai"]["caps_usd"]["scan"] if max_cost is None else max_cost, cfg)
    if dry_run:
        if method == "ai":
            estimate(labels, cfg, root, guard, log)
        else:
            log("The rules are free. No estimate is needed.")
        return None
    con = client = run_id = None
    if method == "ai":
        if api_key() is None:
            log(NO_KEY_MESSAGE)
            log("The AI was not evaluated.")
            return None
        for t in ("triage", "extract", "support"):
            guard.price(ai.tier_config(cfg, t)["model"])
        con, client = db.connect(), ai.make_client(api_key())
        run_id = con.execute("INSERT INTO runs(started_at, dry_run, mode, scope) VALUES (?,0,'eval',?)", (db.now(), split or "all")).lastrowid
        con.commit()
    log(f"Method: {method}. Label files: {len(labels)}.")
    try:
        scores, info = evaluate(labels, method, cfg, root, guard=guard, con=con, client=client, run_id=run_id, log=log)
    finally:
        if con is not None:
            con.execute("UPDATE runs SET finished_at=?, extraction_method='ai' WHERE id=?", (db.now(), run_id))
            con.commit()
    if info["stopped"]:
        log(f"Stopped: {info['stopped']}. Replies already paid for are saved; run it again to go on.")
    if not scores:
        log("No labelled document could be scored, so there is no result.")
        return None
    r = result_record(method, scores, info, cfg, guard, split)
    for line in _block("All languages", r["all"], method)[:-2]:
        if not line.startswith("|"):
            log(line.replace("**", ""))
    if method == "ai":
        log(f"AI cost of this run: USD {guard.spent:.4f}")
    if split or lang:
        log("Part of the set only, so docs/EVAL.md was not changed.")
        return r
    results = root / "results"
    results.mkdir(exist_ok=True)
    (results / f"{method}.json").write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    path = write_report(root, report_path)
    log(f"Report written to {path}")
    return r
