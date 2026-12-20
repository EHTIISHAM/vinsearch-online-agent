"""The agent's own Chrome window: open it, see whether VinSearch is open in it, close it.

It is a separate Chrome with its own profile folder (so the shop's normal Chrome is never
touched), listening for the agent on a local port (127.0.0.1 only). The same as start_chrome.bat.
"""

from __future__ import annotations

import json
import os
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

CHROME_FLAGS = (
    "--no-first-run", "--no-default-browser-check", "--start-maximized",
    # Keep drawing the page while the window is covered by other windows.
    "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
    "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion",
)


class ChromeError(RuntimeError):
    pass


def find_chrome() -> Path | None:
    for base in (os.environ.get("LOCALAPPDATA"), os.environ.get("ProgramFiles"),
                 os.environ.get("ProgramFiles(x86)")):
        if base:
            exe = Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe"
            if exe.is_file():
                return exe
    return None


def _port(cdp_url: str) -> int:
    return urlparse(cdp_url).port or 9222


def _get_json(url: str, timeout: float = 1.5):
    with urllib.request.urlopen(url, timeout=timeout) as reply:
        return json.loads(reply.read().decode("utf-8"))


def chrome_state(cdp_url: str, epc_url_hint: str) -> str:
    """"closed" (not running), "open" (running, no VinSearch tab) or "ready" (VinSearch tab open)."""
    try:
        targets = _get_json(cdp_url.rstrip("/") + "/json/list")
    except (OSError, ValueError):
        return "closed"
    for target in targets:
        if target.get("type") == "page" and epc_url_hint in (target.get("url") or "").lower():
            return "ready"
    return "open"


def open_chrome(cdp_url: str, profile_dir: Path, start_url: str) -> None:
    chrome = find_chrome()
    if chrome is None:
        raise ChromeError("Google Chrome was not found on this computer. Install Chrome first.")
    profile_dir.mkdir(parents=True, exist_ok=True)
    args = [str(chrome), f"--remote-debugging-port={_port(cdp_url)}", f"--user-data-dir={profile_dir}",
            *CHROME_FLAGS, start_url]
    flags = 0
    if os.name == "nt":
        # Its own process, so closing the app leaves Chrome (and the VinSearch login) open.
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        subprocess.Popen(args, creationflags=flags | getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0),
                         close_fds=True)
    except OSError:  # the app runs in a job that does not allow breaking away: start it inside
        subprocess.Popen(args, creationflags=flags, close_fds=True)


def close_chrome(cdp_url: str, timeout: float = 5) -> None:
    """Ask the agent's Chrome to close, as if its window's X was clicked."""
    from websockets.sync.client import connect

    try:
        socket_url = _get_json(cdp_url.rstrip("/") + "/json/version")["webSocketDebuggerUrl"]
    except (OSError, ValueError, KeyError) as e:
        raise ChromeError(f"The agent's Chrome is not open ({e.__class__.__name__}).") from e
    with connect(socket_url, open_timeout=timeout, max_size=None) as ws:
        ws.send(json.dumps({"id": 1, "method": "Browser.close"}))
        try:
            ws.recv(timeout=timeout)
        except Exception:  # Chrome may close the connection before it answers
            pass
