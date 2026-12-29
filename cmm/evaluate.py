"""Precision / recall of the extractor against hand-labelled documents.

data/eval/labels.yaml lists the documents. For each one:
  file:   path under data/eval/docs/ (PDF, .txt with metadata header, or .html)
  expected: {<company>: {<signal>: true|false, ...}, ...}
A document is scored only when its file exists AND `expected` is filled in.
Signals not listed for a company count as false."""
from __future__ import annotations

import yaml

from .config import NO_KEY_MESSAGE, api_key, load_config, resolve
from .extract_schema import SIGNALS, validate_payload
from .entities import index_for, name_key
from .ai import CostCapReached, CostGuard
from .extractor import ApiTrouble, PartNotRead, ai_extract_document, rules_extract_document
from .leads import load_watchlist
from .sources.inbox import parse_text_file
from .textextract import html_to_text, pdf_to_text


def precision_recall(pairs: list[tuple[dict, dict]]) -> dict:
    """pairs: list of (expected, predicted), each {company: {signal: bool}}.
    Companies match only if their normalised names are equal, or if both lead
    to the same known company through the entity index (see main)."""
    out = {}
    pairs = [({name_key(k): v for k, v in e.items()}, {name_key(k): v for k, v in p.items()}) for e, p in pairs]
    for sig in SIGNALS:
        tp = fp = fn = 0
        for expected, predicted in pairs:
            for comp in {**expected, **predicted}:
                e, p = bool(expected.get(comp, {}).get(sig)), bool(predicted.get(comp, {}).get(sig))
                tp += e and p
                fp += (not e) and p
                fn += e and (not p)
        out[sig] = {"tp": tp, "fp": fp, "fn": fn,
                    "precision": tp / (tp + fp) if tp + fp else None,
                    "recall": tp / (tp + fn) if tp + fn else None}
    return out


def _by_company(index, signals: dict) -> dict:
    """Rename companies to their entity id where the index knows them."""
    out: dict[str, dict] = {}
    for name, sigs in signals.items():
        m = index.match(name)
        slot = out.setdefault(m.entity_id or name, {})
        for k, v in sigs.items():
            slot[k] = slot.get(k) or v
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
    index = index_for(wl)
    pairs, skipped, unread = [], [], []
    guard = CostGuard(cfg["ai"]["caps_usd"]["scan"], cfg)
    if method == "ai" and api_key() is None:
        print(NO_KEY_MESSAGE)
        return None
    for item in labels:
        path = resolve("data/eval/docs") / item["file"]
        if not path.exists() or not item.get("expected"):
            skipped.append(item["file"])
            continue
        meta, text = _read(path)
        doc = {"text": text, "title": meta.get("TITLE", ""), "published": meta.get("DATE", ""), "url": item.get("url", ""),
               "lang": item.get("lang", "")}
        try:
            raw = ai_extract_document(doc, cfg, guard) if method == "ai" else rules_extract_document(doc, wl, cfg, index)
        except CostCapReached as e:
            print(f"Stopped: {e}")
            break
        except (PartNotRead, ApiTrouble) as e:      # an unread document found nothing: every label is a miss
            unread.append(f"{item['file']}: {e}")
            raw = {}
        payload, _ = validate_payload(raw, text, cfg, lang=doc["lang"], published=doc["published"])
        predicted = {x["company"]: {k: v["value"] for k, v in x["signals"].items()} for x in payload["leads"]}
        pairs.append((_by_company(index, item["expected"]), _by_company(index, predicted)))
    print(f"Method: {method}. Scored documents: {len(pairs)} of {len(labels)}.")
    if skipped:
        print(f"Not scored (file missing or not yet labelled): {len(skipped)}")
    for u in unread:
        print(f"Not read, counted as missed: {u}")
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
