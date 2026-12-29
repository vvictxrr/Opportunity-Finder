"""Small file helpers for the dashboard: safe writes and a lock that ends with its program."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path


def write_text(path: Path, text: str) -> None:
    """Write a new file, then swap it in, so a crash never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    for attempt in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:              # Windows: somebody is reading the old file this very moment
            if attempt == 19:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.05)


def read_json(path: Path) -> dict:
    """{} if the file is missing or damaged."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


class Lock:
    """Held by one program at a time. The system frees it when that program ends, even after a crash."""

    def __init__(self, path: Path):
        self.path, self.handle = Path(path), None

    def acquire(self, wait_seconds: float = 0) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        end = time.monotonic() + wait_seconds
        while True:
            handle = open(self.path, "a+b")
            try:
                if os.name == "nt":
                    import msvcrt

                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.handle = handle
                return True
            except OSError:
                handle.close()
                if time.monotonic() >= end:
                    return False
                time.sleep(0.1)

    def release(self) -> None:
        if self.handle:
            self.handle.close()
            self.handle = None

    def is_held(self) -> bool:
        """True if some program holds it now."""
        if self.acquire():
            self.release()
            return False
        return True
