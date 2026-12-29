"""Before a command spends money: a clear yes, and only one paid run at a time.

Two paid runs at once would each pay for the same documents and each have a cap of its own."""
from __future__ import annotations

import sys
from contextlib import contextmanager

from .config import api_key, load_config, resolve
from .ui.files import Lock


def add_yes(parser) -> None:
    parser.add_argument("--yes", action="store_true", help="spend up to the cap without asking first")


@contextmanager
def paid_run(may_spend: bool, tier: str, max_cost: float | None, yes: bool):
    """Around the work of a command. Does nothing if it cannot spend, or if there is no key."""
    if not may_spend or api_key() is None:
        yield
        return
    cfg = load_config()
    db_path = resolve(cfg["paths"]["db"])
    lock = Lock(db_path.with_name(db_path.name + "-paid.lock"))
    if not lock.acquire(1):
        raise SystemExit("Another paid AI run is going, perhaps from the dashboard. Nothing was started. Wait for it to end.")
    try:
        if not yes:
            _ask(float(cfg["ai"]["caps_usd"][tier] if max_cost is None else max_cost))
        yield
    finally:
        lock.release()


def _ask(cap: float) -> None:
    question = f"This uses your API key and can spend up to USD {cap:.2f}. Type yes to go on: "
    try:
        answer = input(question) if sys.stdin and sys.stdin.isatty() else None
    except EOFError:
        answer = None
    if answer is None:
        raise SystemExit(f"This can spend up to USD {cap:.2f}. Nothing was started. Add --yes to agree, or --dry-run to see the likely cost.")
    if answer.strip().lower() not in ("y", "yes"):
        raise SystemExit("Nothing was spent.")
