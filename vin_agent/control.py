"""Lets the desktop app stop the agent and show what it is doing (the command line uses Ctrl+C).

The agent checks for Stop at the start of every step and in its waits, so a stop takes effect
within one step (a few seconds). A card stopped half-way is not written to Asana: it stays in
the to-do column and runs again next time. Writes to Asana are never interrupted.
"""

from __future__ import annotations

import threading
import time


class StopRequested(KeyboardInterrupt):
    """The Stop button was pressed. A KeyboardInterrupt, so it is handled like Ctrl+C everywhere."""


_stop = threading.Event()
_wake = threading.Event()
_status = "Stopped"


def reset() -> None:
    """Before a new start: forget an earlier Stop or Look now."""
    _stop.clear()
    _wake.clear()


def request_stop() -> None:
    _stop.set()


def stop_requested() -> bool:
    return _stop.is_set()


def check_stop() -> None:
    """Raise StopRequested if Stop was pressed."""
    if _stop.is_set():
        raise StopRequested()


def wake() -> None:
    """End the wait for the next look at Asana now (the Look now button)."""
    _wake.set()


def sleep(seconds: float, wakeable: bool = False) -> None:
    """time.sleep that ends early: with StopRequested on Stop, or (if wakeable) on Look now."""
    deadline = time.monotonic() + seconds
    if wakeable:
        _wake.clear()
    while True:
        check_stop()
        if wakeable and _wake.is_set():
            _wake.clear()
            return
        left = deadline - time.monotonic()
        if left <= 0:
            return
        _stop.wait(min(left, 0.25))


def set_status(text: str) -> None:
    global _status
    _status = text


def status() -> str:
    return _status
