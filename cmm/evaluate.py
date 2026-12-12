"""Precision / recall of the extractor against hand-labelled documents.

data/eval/labels.yaml lists the documents. For each one:
  file:   path under data/eval/docs/ (PDF, .txt with metadata header, or .html)
  expected: {<company>: {<signal>: true|false, ...}, ...}
A document is scored only when its file exists AND `expected` is filled in.
Signals not listed for a company count as false."""
from __future__ import annotations

import yaml

from .config import load_config, resolve
from .extract_schema import SIGNALS, validate_payload
from .extractor import CostGuard, ai_extract_document, rules_extract_document
from .leads import load_watchlist
from .prefilter import fold
from .sources.inbox import parse_text_file
from .textextract import html_to_text, pdf_to_text


def precision_recall(pairs: list[tuple[dict, dict]]) -> dict:
    """pairs: list of (expected, predicted), each {company: {signal: bool}}.
    Companies are matched on folded name containment."""
    out = {}
    for sig in SIGNALS:
        tp = fp = fn = 0
        for expected, predicted in pairs:
            for comp, exp in expected.items():
                pred = next((v for k, v in predicted.items() if fold(comp) in fold(k) or fold(k) in fold(comp)), {})
                e, p = bool(exp.get(sig)), bool(pred.get(sig))
                tp += e and p
                fp += (not e) and p
                fn += e and (not p)
            for k, v in predicted.items():  # predictions for companies nobody labelled
                if not any(fold(c) in fold(k) or fold(k) in fold(c) for c in expected) and v.get(sig):
                    fp += 1
        out[sig] = {"tp": tp, "fp": fp, "fn": fn,
                    "precision": tp / (tp + fp) if tp + fp else None,
                    "recall": tp / (tp + fn) if tp + fn else None}
    return out


def _read(path):
    s = path.suffix.lower()
    if s == ".pdf":
        return {}, pdf_to_text(path.read_bytes())
    if s in (".html", ".htm"):
        t, text = html_to_text(path.read_text(encoding="utf-8", errors="replace"))
        return {"TITLE": t}, text
    return parse_text_file(path.read_text(encoding="utf-8", errors="replace"))


def main(method="rules"):
    cfg = load_config()
    labels = yaml.safe_load(open(resolve("data/eval/labels.yaml"), encoding="utf-8"))["documents"]
    wl = load_watchlist(cfg)
    pairs, skipped = [], []
    guard = CostGuard(float(cfg["ai"]["max_cost_per_run_usd"]), cfg)
    for item in labels:
        path = resolve("data/eval/docs") / item["file"]
        if not path.exists() or not item.get("expected"):
            skipped.append(item["file"])
            continue
        meta, text = _read(path)
        doc = {"text": text, "title": meta.get("TITLE", ""), "published": meta.get("DATE", ""), "source": item.get("url", "")}
        raw = ai_extract_document(doc, cfg, guard)[0] if method == "ai" else rules_extract_document(doc, wl, cfg)
        payload, _ = validate_payload(raw, text)
        predicted = {x["company"]: {k: v["value"] for k, v in x["signals"].items()} for x in payload["leads"]}
        pairs.append((item["expected"], predicted))
    print(f"Method: {method}. Scored documents: {len(pairs)} of {len(labels)}.")
    if skipped:
        print(f"Not scored (file missing or not yet labelled): {len(skipped)}")
    if not pairs:
        print("No labelled documents available: precision/recall NOT computed.")
        return None
    res = precision_recall(pairs)
    print(f"{'signal':<24}{'TP':>4}{'FP':>4}{'FN':>4}{'precision':>11}{'recall':>8}")
    for sig, r in res.items():
        p = "-" if r["precision"] is None else f"{r['precision']:.2f}"
        rc = "-" if r["recall"] is None else f"{r['recall']:.2f}"
        print(f"{sig:<24}{r['tp']:>4}{r['fp']:>4}{r['fn']:>4}{p:>11}{rc:>8}")
    if method == "ai":
        print(f"API cost: ${guard.spent:.4f}")
    return res
