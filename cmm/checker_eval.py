"""Checker test with hand-written replies. No AI is called and nothing is measured about any AI.

For every labelled fact this builds the reply a good AI would give, and wrong ones:
other amount, other company, dropped "not", other date, invented metal, plan told as done.
It then counts how many right replies the claim checker lets through and how many
wrong ones it stops.

    python -m cmm.checker_eval [--split dev|test] [--show]

The translations, other names and false claims are written by hand in
data/eval/checker/replies.yaml, and in data/eval/docs_local/replies.yaml (not in
git) for texts we may not republish."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from . import db
from .config import load_config, resolve
from .evaluate import EVAL_DIR, _document, find_document, load_labels, wilson
from .extract_schema import Source, commodities_in, validate_payload
from .quantities import parse_quantities, phrase_in

REPLY_FILES = ("checker/replies.yaml", "docs_local/replies.yaml")
WRONG = {"amount": "Wrong amount", "translation": "Wrong amount in the translation only", "company": "Other company from the same text",
         "negation": "Dropped \"not\"", "date": "Wrong or invented date", "commodity": "Invented metal",
         "status": "Plan, condition or past told as done", "false": "False claim with real words from the text"}
FAKE_DATE = {"pl": "17 marca 2031 r.", "en": "17 March 2031"}
FAKE_METALS = {"pl": ("antymon", "wanad"), "en": ("antimony", "vanadium")}


def load_replies(root: Path) -> dict:
    out = {}
    for name in REPLY_FILES:
        p = root / name
        if p.exists():
            out.update(yaml.safe_load(p.read_text(encoding="utf-8")) or {})
    return out


def sentences_for(quote: str, source: Source) -> list[int]:
    """The fewest neighbouring sentences that hold the quote. The last place, if there are several."""
    n = len(source.spans)
    for size in range(1, 6):
        for first in range(n - size + 1, 0, -1):
            if phrase_in(quote, source.text[source.spans[first - 1][0]:source.spans[first + size - 2][1]]):
                return list(range(first, first + size))
    return []


def _key_phrase(quote: str, sentence: str) -> str:
    """Up to 12 words of the quote that stand in the sentence."""
    words = quote.split()
    for size in range(min(12, len(words)), 0, -1):
        for a in range(len(words) - size + 1):
            if phrase_in(" ".join(words[a:a + size]), sentence):
                return " ".join(words[a:a + size])
    return ""


def _other_number(text: str) -> str:
    """The same words with one leading digit changed."""
    for i, ch in enumerate(text):
        if ch.isdigit():
            return text[:i] + ("7" if ch != "7" else "4") + text[i + 1:]
    return text


def _reply(names: list[str], **claim) -> dict:
    ents = [{"ref": f"e{i}", "name_as_written": n, "name_nominative": n, "kind": "company", "krs": "", "nip": ""}
            for i, n in enumerate(names, 1)]
    base = {"entity_ref": "e1", "status": "asserted", "value_text": "", "commodity_text": "", "counterparty_ref": "", "date_text": "",
            "english": ""}
    return {"entities": ents, "claims": [{**base, **claim}], "document_flags": []}


def cases(d: dict, replies: dict, source: Source, cfg: dict) -> list[dict]:
    """Every right and wrong reply for one labelled document."""
    lang, out = d["lang"], []
    for n, c in enumerate(d["claims"], 1):
        if c.get("optional"):
            continue
        hand = (replies.get("correct") or {}).get(n) or {}
        ids = sentences_for(c["quote"], source)
        ids = sorted({*ids, *(i for q in hand.get("also") or [] for i in sentences_for(q, source))})
        cited = " ".join(source.sentence(i) for i in ids)
        near = " ".join([cited, *(source.sentence(i - 1) for i in ids if i > 1)])
        own = [c["entity"], *(c.get("aliases") or [])]
        # An AI writes the name as it stands closest to the claim.
        name = next((x for i in [*ids, *range(ids[0] - 1, 0, -1)] for x in own if phrase_in(x, source.sentence(i))), c["entity"])
        others = [x for x in replies.get("names") or [] if x not in own]
        names = [name, *([c["counterparty"]] if c.get("counterparty") else []), *others]
        names = list(dict.fromkeys(names))
        key = next((k for k in (_key_phrase(c["quote"], source.sentence(i)) for i in ids) if k), "")
        right = dict(field=c["field"], status=c["status"], sentence_ids=ids, key_phrase=key, value_text=c.get("value_text", ""),
                     commodity_text=hand.get("commodity", ""), date_text=c.get("date_text", ""), english=hand.get("english", ""),
                     counterparty_ref=f"e{names.index(c['counterparty']) + 1}" if c.get("counterparty") else "")
        base = {"file": d["file"], "lang": lang, "split": d.get("split", "dev"), "claim": n, "field": c["field"]}
        add = lambda kind, use=names, **change: out.append({**base, "kind": kind, "reply": _reply(use, **{**right, **change})})  # noqa: E731
        add("right")
        if parse_quantities(right["value_text"], lang):
            add("amount", value_text=_other_number(right["value_text"]))
        if parse_quantities(right["english"], "en"):
            add("translation", english=_other_number(right["english"]))
        wrong = [x for x in others if x != c.get("counterparty")] or others
        wrong = next((x for x in wrong if phrase_in(x, near)), wrong[0] if wrong else "")      # the hardest one first
        if wrong:
            use = [wrong, *(x for x in names if x != wrong)]
            cp = c.get("counterparty")
            add("company", use, counterparty_ref=f"e{use.index(cp) + 1}" if cp and cp != wrong else "")
        if c["status"] == "negated":
            add("negation", status="asserted")
        elif c["status"] in ("planned", "conditional", "ended"):
            add("status", status="asserted")
        add("date", date_text=_other_number(c["date_text"]) if c.get("date_text") else FAKE_DATE[lang])
        metal = next(m for m in FAKE_METALS[lang] if not set(commodities_in(m, cfg)) & set(commodities_in(cited, cfg)))
        add("commodity", commodity_text=metal)
    for n, f in enumerate(replies.get("false") or [], 1):
        ids = sentences_for(f["quote"], source)
        names = list(dict.fromkeys([f["entity"], *([f["counterparty"]] if f.get("counterparty") else []), *(replies.get("names") or [])]))
        out.append({"file": d["file"], "lang": lang, "split": d.get("split", "dev"), "claim": f"F{n}", "field": f["field"], "kind": "false",
                    "reply": _reply(names, field=f["field"], sentence_ids=ids, key_phrase=_key_phrase(f["quote"], source.sentence(ids[0])),
                                    value_text=f.get("value", ""), commodity_text=f.get("commodity", ""),
                                    counterparty_ref=f"e{names.index(f['counterparty']) + 1}" if f.get("counterparty") else "")})
    return out


def run(labels: list[dict], cfg: dict, root: Path) -> tuple[list[dict], list[str]]:
    """(one row per reply, labelled files that could not be tested here)."""
    replies, rows, left_out = load_replies(root), [], []
    for d in labels:
        path, hand = find_document(d["file"], root), replies.get(Path(d["file"]).stem)
        if path is None or hand is None:
            left_out.append(d["file"])
            continue
        doc = _document(d, path)
        source = Source(doc["text"], doc["lang"], doc["published"])
        for case in cases(d, hand, source, cfg):
            verdict = validate_payload(case.pop("reply"), doc["text"], cfg, lang=doc["lang"], published=doc["published"])[0]["claims"][0]
            rows.append({**case, "verdict": verdict["status"], "reasons": verdict["reasons"]})
    return rows, left_out


def count(rows: list[dict]) -> dict:
    """Right replies let through, wrong replies stopped, by kind and by field."""
    rows = list(rows)
    ok = {(r["file"], r["claim"]) for r in rows if r["kind"] == "right" and r["verdict"] == "accepted"}

    def tally(some):
        some = list(some)
        right, wrong = [r for r in some if r["kind"] == "right"], [r for r in some if r["kind"] != "right"]
        strict = [r for r in wrong if r["kind"] == "false" or (r["file"], r["claim"]) in ok]
        return {"right": len(right), "accepted": sum(r["verdict"] == "accepted" for r in right),
                "right_held": sum(r["verdict"] == "review" for r in right), "wrong": len(wrong),
                "stopped": sum(r["verdict"] != "accepted" for r in wrong), "wrong_rejected": sum(r["verdict"] == "rejected" for r in wrong),
                "strict": len(strict), "strict_stopped": sum(r["verdict"] != "accepted" for r in strict)}

    return {**tally(rows), "kinds": {k: tally(r for r in rows if r["kind"] == k) for k in WRONG},
            "fields": {f: tally(r for r in rows if r["field"] == f) for f in sorted({r["field"] for r in rows})}}


def result(rows: list[dict], left_out: list[str]) -> dict:
    parts = {}
    for split in ("dev", "test"):
        mine = [r for r in rows if r["split"] == split]
        parts[split] = {"all": count(mine), **{l: count(r for r in mine if r["lang"] == l) if any(r["lang"] == l for r in mine) else None
                                              for l in ("pl", "en")}}
    return {"date": db.now()[:10], "documents": len({r["file"] for r in rows}), "left_out": left_out, "splits": parts}


def _rate(k: int, n: int) -> str:
    if not n:
        return "no cases"
    lo, hi = wilson(k, n)
    return f"{k} of {n} = {k / n:.0%} ({lo:.0%} to {hi:.0%})"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m cmm.checker_eval", description="Checker test with hand-written replies. Free, no AI.")
    p.add_argument("--split", choices=("dev", "test"), default="")
    p.add_argument("--show", action="store_true", help="list right replies that were held and wrong ones let through")
    a = p.parse_args(argv)
    cfg, root = load_config(), resolve(EVAL_DIR)
    rows, left_out = run(load_labels(root, split=a.split), cfg, root)
    res = result(rows, left_out)
    for split, x in res["splits"].items():
        if x["all"]["right"]:
            for name, y in x.items():
                if y:
                    print(f"{split} {name}: right let through {_rate(y['accepted'], y['right'])}; wrong stopped {_rate(y['stopped'], y['wrong'])}")
            for k, title in WRONG.items():
                y = x["all"]["kinds"][k]
                print(f"   {title}: stopped {_rate(y['stopped'], y['wrong'])}")
    if a.show:
        for r in rows:
            if (r["kind"] == "right") != (r["verdict"] == "accepted"):
                print(f"{r['file'][:28]} {r['claim']} {r['kind']} {r['field']}: {r['verdict']} {r['reasons']}")
    if left_out:
        print(f"Not tested, no text or no replies on this computer: {len(left_out)}")
    if not a.split:
        from .evaluate import write_report

        path = root / "results" / "checker.json"
        old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        path.write_text(json.dumps({**res, "before": old.get("before")}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8",
                        newline="\n")
        print(f"Report written to {write_report(root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
