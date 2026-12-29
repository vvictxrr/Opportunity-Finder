"""What the user sets on the Settings page. Kept in data/ui/settings.json, on this computer only."""
from __future__ import annotations

import json
import math

from ..config import resolve
from .files import read_json, write_text

MAX_CAP = 100.0


def path():
    return resolve("data/ui/settings.json")


def load(cfg: dict) -> dict:
    """{"scan_cap", "final_cap", "draft", "name"}. A missing or wrong value falls back to the config."""
    out = {"scan_cap": float(cfg["ai"]["caps_usd"]["scan"]), "final_cap": float(cfg["ai"]["caps_usd"]["final"]),
           "draft": bool(cfg["briefing"].get("draft_watermark", True)), "name": ""}
    saved = read_json(path())
    for k in ("scan_cap", "final_cap"):
        v = saved.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and 0 <= v <= MAX_CAP:
            out[k] = float(v)
    if isinstance(saved.get("draft"), bool):
        out["draft"] = saved["draft"]
    if isinstance(saved.get("name"), str):
        out["name"] = saved["name"].strip()[:80]
    return out


def save(cfg: dict, **changes) -> None:
    write_text(path(), json.dumps({**load(cfg), **changes}, ensure_ascii=False, indent=1))


def reviewer(cfg: dict) -> str:
    """Who took a decision. Never empty: an empty name would mean that nobody decided."""
    return load(cfg)["name"] or "dashboard user"
