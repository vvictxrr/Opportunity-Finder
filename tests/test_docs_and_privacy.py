"""The commands we tell the user to type exist, and the public repository holds no private contact details."""
import argparse
import re
import shlex
import subprocess

import pytest

from cmm import commands
from cmm.config import ROOT

DOCS = ("README.md", "docs/FIRST_AI_RUN.md")
TYPED = sorted({c for d in DOCS for c in re.findall(r"py -m cmm\.pipeline ([^`\n]+)", (ROOT / d).read_text(encoding="utf-8"))})


@pytest.mark.parametrize("line", TYPED)
def test_every_documented_command_exists(line):
    ap = argparse.ArgumentParser()
    commands.register_all(ap.add_subparsers(dest="cmd", required=True))
    ap.parse_args(shlex.split(line))


def test_the_documents_name_commands():
    assert len(TYPED) >= 10
    first = (ROOT / "docs/FIRST_AI_RUN.md").read_text(encoding="utf-8")
    assert "py -m pip install -r requirements.txt" in first and "0.50\n```" not in first      # USD 0.50 is less than one call can cost


def test_no_contact_details_and_no_keys_in_the_repository():
    files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout.split("\0")
    if len(files) < 10:
        pytest.skip("not a git checkout")
    allowed = re.compile(rb"example|invalid|noreply|a@b|\.gov\.")
    for f in files:
        p = ROOT / f
        if not f or p.suffix not in (".md", ".txt", ".yaml", ".json", ".csv", ".py", ".xml", ".html", ".bat", ".yml") or "LICENSE" in f or not p.exists():
            continue
        raw = p.read_bytes()
        found = [a for a in re.findall(rb"[\w.+-]+@[A-Za-z][\w-]*\.[a-z]{2,}[\w.]*", raw) if not allowed.search(a.lower())]
        assert not found, (f, found[:3])
        assert not re.search(rb"sk-ant-(?!fake|api03-FAKE)[\w-]{30,}", raw), f


def test_the_dashboard_is_for_this_computer_only_and_keeps_its_protection():
    import tomllib

    server = tomllib.loads((ROOT / ".streamlit/config.toml").read_text(encoding="utf-8"))["server"]
    assert server["address"] == "localhost"
    assert server.get("enableXsrfProtection", True) and server.get("enableCORS", True)
