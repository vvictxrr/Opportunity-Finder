"""What start.bat runs: prepare everything once, then start the dashboard and open the browser.

Uses only what comes with Python, because it runs before anything is installed.

    py -m cmm.ui.launcher            start (or, if it is already running, only open the browser)
    py -m cmm.ui.launcher --check    install, start, see that the page answers, stop"""
from __future__ import annotations

import hashlib
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

from .files import Lock, read_json, write_text

ROOT = Path(__file__).resolve().parents[2]
VENV = ROOT / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
STATE = ROOT / "data" / "ui"
MIN_PYTHON = (3, 11)
FIRST_PORT = 8501


class Problem(Exception):
    """Something the user can act on, in plain words."""


def say(text: str) -> None:
    print(text, flush=True)


def works(python: Path) -> bool:
    """It starts, has pip, and is the Python version start.bat chose (an unfinished one of another version is made again)."""
    try:
        return subprocess.run([str(python), "-c", f"import sys, pip; sys.exit(sys.version_info[:2] != {tuple(sys.version_info[:2])})"],
                              cwd=ROOT, capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def prepare() -> None:
    """Create the private environment and install what is missing."""
    if not works(PYTHON):
        say("Preparing a private Python environment (first time only) ...")
        r = subprocess.run([sys.executable, "-m", "venv", "--clear", str(VENV)], cwd=ROOT)
        if r.returncode or not works(PYTHON):
            raise Problem("The private Python environment could not be created. Close other windows of this tool, delete the folder .venv "
                          "inside the tool's folder, and try again.")
    wanted = hashlib.sha256((ROOT / "requirements.txt").read_bytes()).hexdigest()
    stamp = VENV / "installed.txt"
    if stamp.exists() and stamp.read_text(encoding="utf-8") == wanted:
        return
    say("Installing the parts the tool needs. The first time this can take several minutes. Please wait ...")
    log = STATE / "install.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "wb") as f:
        r = subprocess.run([str(PYTHON), "-m", "pip", "install", "--disable-pip-version-check", "--only-binary", ":all:", "-r", "requirements.txt"],
                           cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode:
        raise Problem(why_install_failed(log.read_text(encoding="utf-8", errors="replace")) + f"\nThe details are in {log}")
    stamp.write_text(wanted, encoding="utf-8")
    say("Installed.")


def why_install_failed(log: str) -> str:
    low = log.lower()
    if "no space left" in low or "errno 28" in low:
        return "The disk is full. Free about 1 GB and try again."
    if any(x in low for x in ("getaddrinfo", "connection", "timed out", "proxyerror", "name resolution")):
        return "The download failed. Check the internet connection and double-click start.bat again."
    if "no matching distribution" in low or "requires-python" in low:
        return (f"One part is not available for your Python version ({sys.version.split()[0]}). Install Python 3.13 from python.org and "
                "double-click start.bat again. You can keep the other version.")
    if "winerror 206" in low or "filename or extension is too long" in low or "long path" in low:
        return "The folder path is too long for Windows. Move the tool to a short path such as C:\\OpportunityFinder and try again."
    if "access is denied" in low or "winerror 5" in low or "permission" in low:
        return "Windows did not allow a file to be written. Close other windows of this tool and try again."
    return "Installing did not work. Double-click start.bat again. If it fails again, send the log file to someone who can help."


def free_port() -> int:
    for port in range(FIRST_PORT, FIRST_PORT + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)):            # nobody answers there
                return port
    raise Problem("No free port was found. Restart the computer and try again.")


def answers(port: int) -> bool:
    try:                                                     # never through a proxy: this is our own computer
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://localhost:{port}/_stcore/health", timeout=2) as r:
            return r.status == 200
    except OSError:
        return False


def start(open_browser: bool = True, check: bool = False) -> int:
    lock, state = Lock(STATE / "dashboard.lock"), STATE / "dashboard.json"
    if not lock.acquire():
        for _ in range(60):
            port = read_json(state).get("port")
            if port and answers(port):
                say("The dashboard is already running. Opening it in the browser.")
                if open_browser:
                    webbrowser.open(f"http://localhost:{port}")
                return 0
            time.sleep(1)
        raise Problem("Another window of this tool is open but does not answer. Close it and try again.")
    try:
        state.unlink(missing_ok=True)                        # an old one names a port that is no longer ours
        prepare()
        port = free_port()
        say("Starting the dashboard ...")
        child = subprocess.Popen([str(PYTHON), "-m", "streamlit", "run", "app.py", "--server.port", str(port), "--server.address", "localhost",
                                  "--server.headless", "true"], cwd=ROOT, env={**os.environ, "PYTHONUTF8": "1"})
        try:
            for _ in range(120):
                if child.poll() is not None:
                    raise Problem("The dashboard stopped while starting. The lines above say why.")
                if answers(port):
                    break
                time.sleep(1)
            else:
                raise Problem("The dashboard did not answer within two minutes. Close this window and try again.")
            write_text(state, json.dumps({"port": port}))
            if check:
                say("Check passed: the dashboard answers.")
                return 0
            say(f"\nThe dashboard is open at http://localhost:{port}\nKeep this window open while you use it. To stop, close this window.\n")
            if open_browser:
                webbrowser.open(f"http://localhost:{port}")
            return child.wait()
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait(15)
    finally:
        lock.release()


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if sys.version_info < MIN_PYTHON:
        say(f"This tool needs Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer. You have {sys.version.split()[0]}. Install Python 3.13 from python.org.")
        return 1
    try:
        return start(open_browser="--no-browser" not in argv and "--check" not in argv, check="--check" in argv)
    except Problem as e:
        say(f"\nPROBLEM: {e}")
    except KeyboardInterrupt:
        return 0
    except OSError as e:
        say(f"\nPROBLEM: Windows reported an error: {e}\nClose other windows of this tool and try again.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
