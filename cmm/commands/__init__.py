"""Command line commands, one module per area.

A module in this folder with register(subparsers) is found automatically:

    def register(subparsers):
        p = subparsers.add_parser("my-command", help="...")
        p.add_argument("--top", type=int, default=10)
        p.set_defaults(func=run)

    def run(args):          # return an exit code, or None for success
        ...

A module that fails to load is reported and skipped, so it cannot take the
other commands down with it. Names starting with an underscore are ignored."""
from __future__ import annotations

import importlib
import pkgutil
import sys


def register_all(subparsers, package: str = __name__) -> list[str]:
    """Register every command module. Returns the names that loaded."""
    loaded = []
    for info in sorted(pkgutil.iter_modules(importlib.import_module(package).__path__), key=lambda m: m.name):
        if info.name.startswith("_"):
            continue
        try:
            importlib.import_module(f"{package}.{info.name}").register(subparsers)
            loaded.append(info.name)
        except Exception as e:
            print(f"warning: commands in {info.name} are not available: {e!r}", file=sys.stderr)
    return loaded
