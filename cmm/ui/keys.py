"""The Anthropic API key: saved to .env, never shown in full, never logged."""
from __future__ import annotations

import io
import os
import re

from .. import config
from .files import write_text

NAME = "ANTHROPIC_API_KEY"
_LINE = re.compile(rf"^\s*(?:export\s+)?{NAME}\s*=")
_LOOKS_LIKE_KEY = re.compile(r"sk-ant-[A-Za-z0-9_\-]+")


def env_file():
    return config.ROOT / ".env"


def _saved() -> str:
    """The key in .env, or ''."""
    if not env_file().exists():
        return ""
    from dotenv import dotenv_values

    return (dotenv_values(stream=io.StringIO(config.env_text(env_file()))).get(NAME) or "").strip()


def problem(key: str) -> str:
    """Why this cannot be a key, in plain words, or ''. The text never repeats the key."""
    if not key:
        return "The box is empty. Paste the key first."
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", key):
        return "A key holds only letters, digits, hyphens and underscores. Copy it again, without spaces or quotation marks."
    if not key.startswith("sk-ant-"):
        return "An Anthropic key starts with sk-ant-. Copy it again from the Anthropic Console."
    if len(key) < 30:
        return "This is too short to be a full key. Copy it again."
    return ""


def _other_lines() -> list[str]:
    if not env_file().exists():
        return []
    return [line for line in config.env_text(env_file()).splitlines() if not _LINE.match(line)]


def save(key: str) -> None:
    """Put the key in .env and use it from now on. Other lines in .env stay."""
    key = key.strip()
    if problem(key):
        raise ValueError(problem(key))
    write_text(env_file(), "\n".join([*_other_lines(), f"{NAME}={key}"]) + "\n")
    if os.name != "nt":
        env_file().chmod(0o600)
    os.environ[NAME] = key


def remove() -> None:
    if env_file().exists():
        lines = _other_lines()
        write_text(env_file(), "\n".join(lines) + "\n" if lines else "")
    os.environ.pop(NAME, None)


def status() -> dict:
    """{"set", "ending", "from_file"}: what may be shown. At most the last 4 characters."""
    key = config.api_key() or ""
    return {"set": bool(key), "ending": key[-4:] if len(key) >= 30 else "", "from_file": bool(key) and key == _saved()}


def hide(text: str) -> str:
    """The text without any key in it. Used for every line of a log."""
    key = os.environ.get(NAME, "").strip()
    if len(key) >= 8:
        text = text.replace(key, "[key hidden]")
    return _LOOKS_LIKE_KEY.sub("[key hidden]", text)
