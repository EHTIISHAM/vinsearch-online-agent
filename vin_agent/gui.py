"""The VIN-AI desktop app: one window to run everything without a terminal.

  1. VinSearch window: opens the agent's own Chrome (where the person logs in to VinSearch).
  2. Asana agent: Start / Stop the loop that takes the cards waiting in Asana, finds the codes
     in VinSearch, writes them on each card and moves it (run_demo.py --asana --watch).
  Settings: the Gemini API key, the Asana token, the board and how often to look for cards.
  Activity: everything the agent writes, also saved in output/app.log.

Settings, results and the Chrome profile live in config.PROJECT_ROOT (%LOCALAPPDATA%\\VIN-AI in
the .exe). Only one copy of the app runs at a time: two agents must never share one VinSearch.
"""

from __future__ import annotations

import io
import logging
import os
import queue
import sys
import threading
import time
import traceback
import webbrowser
from pathlib import Path
from tkinter import messagebox

import tkinter as tk

from dotenv import dotenv_values

from . import chrome, control
from .asana import project_gid_from
from .config import CHROME_PROFILE_DIR, ENV_FILE, PROJECT_ROOT, Settings, load_settings, save_env

APP_NAME = "VIN-AI"
VERSION = "1.0"
# Credits at the bottom of the window. A blank value is left out.
CREDIT_NAME = ""
CREDIT_WHATSAPP = ""  # e.g. "+00 000 0000000"
CREDIT_EMAIL = ""
ICON_FILE = Path(__file__).resolve().parent / "assets" / "app.ico"
APP_LOG_MAX_BYTES = 5_000_000
LOG_MAX_LINES = 4000
STOP_WAIT_S = 120  # when closing during a card: how long to wait for the agent to stop

# Colours
BG = "#f1f3f4"
CARD = "#ffffff"
BORDER = "#dadce0"
TEXT = "#202124"
MUTED = "#5f6368"
GREY = "#9aa0a6"
AMBER = "#e37400"
GREEN = "#188038"
BLUE = "#1a73e8"
RED = "#c5221f"
FONT = "Segoe UI"


# --- output of the agent -> the window ---------------------------------------------------------

class _LogPipe(io.TextIOBase):
    """Stands in for stdout and stderr: what the agent prints goes to the window and to app.log."""

    def __init__(self, sink: queue.Queue, log_file: Path):
        self._sink = sink
        self._lock = threading.Lock()
        log_file.parent.mkdir(parents=True, exist_ok=True)
        if log_file.exists() and log_file.stat().st_size > APP_LOG_MAX_BYTES:
            log_file.replace(log_file.with_suffix(".old.log"))
        self._file = open(log_file, "a", encoding="utf-8")

    def writable(self) -> bool:
        return True

    def write(self, text: str) -> int:
        if text:
            self._sink.put(("log", text))
            with self._lock:
                try:
                    self._file.write(text)
                    self._file.flush()
                except (OSError, ValueError):
                    pass
        return len(text)

    def flush(self) -> None:
        pass


def _console_logging() -> None:
    """Log lines to the window only (a run sets up its own run.log; this closes it afterwards)."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(logging.INFO)
    from run_demo import _OwnLogsOnly
    handler.addFilter(_OwnLogsOnly())
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True,
                        format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")


# --- small widgets ---------------------------------------------------------------------------

class Button(tk.Label):
    """A flat coloured button (tk's own buttons cannot be coloured on Windows)."""

    def __init__(self, parent, text: str, command, color: str = BLUE, filled: bool = True, **kw):
        super().__init__(parent, text=text, font=(FONT, 10, "bold" if filled else "normal"),
                         padx=16, pady=6, **kw)
        self._command = command
        self._color, self._filled = color, filled
        self._enabled = True
        self._hovering = False
        self._look: dict = {}
        self._paint()
        self.bind("<Button-1>", self._click)
        self.bind("<Enter>", lambda _: self._hover(True))
        self.bind("<Leave>", lambda _: self._hover(False))

    def _paint(self) -> None:
        if not self._enabled:
            look = dict(bg="#e8eaed", fg=GREY, cursor="arrow", highlightthickness=0)
        elif self._filled:
            look = dict(bg=_darker(self._color) if self._hovering else self._color, fg="white",
                        cursor="hand2", highlightthickness=0)
        else:
            look = dict(bg="#f1f3f4" if self._hovering else CARD, fg=self._color, cursor="hand2",
                        highlightthickness=1, highlightbackground=BORDER, highlightcolor=BORDER)
        if look != self._look:  # the window refreshes often: only touch the widget on a change
            self.configure(**look)
            self._look = look

    def _hover(self, inside: bool) -> None:
        self._hovering = inside
        self._paint()

    def _click(self, _event) -> None:
        if self._enabled:
            self._command()

    def set(self, text: str | None = None, enabled: bool | None = None, color: str | None = None) -> None:
        if text is not None and text != self.cget("text"):
            self.configure(text=text)
        if color is not None:
            self._color = color
        if enabled is not None:
            self._enabled = enabled
        self._paint()


def _set_text(label: tk.Label, text: str) -> None:
    if label.cget("text") != text:
        label.configure(text=text)


def _darker(color: str, factor: float = 0.85) -> str:
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % (int(r * factor), int(g * factor), int(b * factor))


class StatusLine(tk.Frame):
    """A coloured dot and a line of text."""

    def __init__(self, parent):
        super().__init__(parent, bg=CARD)
        self._dot = tk.Canvas(self, width=14, height=14, bg=CARD, highlightthickness=0)
        self._dot.pack(side="left", padx=(0, 8))
        self._oval = self._dot.create_oval(2, 2, 12, 12, fill=GREY, outline="")
        self._text = tk.Label(self, bg=CARD, fg=TEXT, font=(FONT, 11), anchor="w", justify="left")
        self._text.pack(side="left", fill="x", expand=True)

    def set(self, color: str, text: str) -> None:
        self._dot.itemconfigure(self._oval, fill=color)
        if self._text.cget("text") != text:
            self._text.configure(text=text)


def _card(parent, number: str, title: str) -> tk.Frame:
    frame = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=BORDER, padx=18, pady=14)
    head = tk.Frame(frame, bg=CARD)
    head.pack(fill="x")
    tk.Label(head, text=number, bg=BLUE, fg="white", font=(FONT, 10, "bold"), width=2).pack(side="left")
    tk.Label(head, text=title, bg=CARD, fg=TEXT, font=(FONT, 13, "bold")).pack(side="left", padx=(10, 0))
    return frame


# --- the main window --------------------------------------------------------------------------

class App:
    def __init__(self, root: tk.Tk, check_on_start: bool = False):
        self.root = root
        self.events: queue.Queue = queue.Queue()
        self.settings: Settings = load_settings(override=True)
        self.agent_thread: threading.Thread | None = None
        self.task_thread: threading.Thread | None = None  # setup check, opening or closing Chrome
        self.chrome_state = "closed"
        self.stopping = False
        self.closing_since: float | None = None
        self._partial_line = ""

        root.title(f"{APP_NAME} · OEM code finder")
        root.configure(bg=BG)
        if ICON_FILE.exists():
            try:
                root.iconbitmap(default=str(ICON_FILE))
            except tk.TclError:
                pass
        scale = root.winfo_fpixels("1i") / 96
        root.geometry(f"{int(980 * scale)}x{int(700 * scale)}")
        root.minsize(int(820 * scale), int(560 * scale))
        self._build()

        sys.stdout = sys.stderr = _LogPipe(self.events, self.settings.output_dir / "app.log")
        _console_logging()
        print(f"--- {APP_NAME} {VERSION} started {time.strftime('%Y-%m-%d %H:%M')} · "
              f"settings and results in {PROJECT_ROOT}")

        threading.Thread(target=self._watch_chrome, daemon=True).start()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.after(100, self._pump)
        self._refresh()
        if not (self.settings.gemini_api_key and self.settings.asana_token and self.settings.asana_project_gid):
            print("Welcome! First open Settings: paste the Gemini API key, the Asana token and the "
                  "link of the Asana board.")
            root.after(400, self.open_settings)
        else:  # VIN-AI.exe --check: the full check; otherwise just the keys, so problems show at once
            root.after(1000, lambda: self.check_setup(look_at_chrome=check_on_start))

    # --- layout ---

    def _credits(self, parent: tk.Widget) -> tk.Frame:
        """'Developed by …', with the WhatsApp number and email as links."""
        box = tk.Frame(parent, bg=BG)
        parts: list[tuple[str, str]] = []
        if CREDIT_NAME:
            parts.append((f"Developed by {CREDIT_NAME}", ""))
        if CREDIT_WHATSAPP:
            parts.append((f"WhatsApp {CREDIT_WHATSAPP}",
                          "https://wa.me/" + "".join(ch for ch in CREDIT_WHATSAPP if ch.isdigit())))
        if CREDIT_EMAIL:
            parts.append((CREDIT_EMAIL, f"mailto:{CREDIT_EMAIL}"))
        for i, (text, url) in enumerate(parts):
            if i:
                tk.Label(box, text="·", bg=BG, fg=GREY, font=(FONT, 8)).pack(side="left", padx=4)
            label = tk.Label(box, text=text, bg=BG, fg=MUTED if url else GREY, font=(FONT, 8),
                             cursor="hand2" if url else "")
            label.pack(side="left")
            if url:
                label.bind("<Button-1>", lambda _e, u=url: webbrowser.open(u))
        return box

    def _build(self) -> None:
        root = self.root
        header = tk.Frame(root, bg=BG, padx=20, pady=14)
        header.pack(fill="x")
        titles = tk.Frame(header, bg=BG)
        titles.pack(side="left")
        tk.Label(titles, text=APP_NAME, bg=BG, fg=TEXT, font=(FONT, 20, "bold")).pack(anchor="w")
        tk.Label(titles, text="Finds the OEM codes in VinSearch for the cards in Asana", bg=BG, fg=MUTED,
                 font=(FONT, 10)).pack(anchor="w")
        Button(header, "⚙  Settings", self.open_settings, color=TEXT, filled=False).pack(side="right")

        cards = tk.Frame(root, bg=BG, padx=20)
        cards.pack(fill="x")
        cards.columnconfigure(0, weight=1, uniform="card")
        cards.columnconfigure(1, weight=1, uniform="card")

        one = _card(cards, "1", "VinSearch window")
        one.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.chrome_status = StatusLine(one)
        self.chrome_status.pack(fill="x", pady=(12, 6))
        self.chrome_hint = tk.Label(one, bg=CARD, fg=MUTED, font=(FONT, 9), justify="left", anchor="w")
        self.chrome_hint.pack(fill="x")
        row = tk.Frame(one, bg=CARD)
        row.pack(fill="x", pady=(12, 0))
        self.chrome_button = Button(row, "Open Chrome", self.toggle_chrome)
        self.chrome_button.pack(side="left")

        two = _card(cards, "2", "Asana agent")
        two.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        self.agent_status = StatusLine(two)
        self.agent_status.pack(fill="x", pady=(12, 6))
        self.agent_hint = tk.Label(two, bg=CARD, fg=MUTED, font=(FONT, 9), justify="left", anchor="w")
        self.agent_hint.pack(fill="x")
        row = tk.Frame(two, bg=CARD)
        row.pack(fill="x", pady=(12, 0))
        self.agent_button = Button(row, "Start", self.toggle_agent, color=GREEN)
        self.agent_button.pack(side="left")
        self.look_button = Button(row, "Look now", self.look_now, color=BLUE, filled=False)
        self.look_button.pack(side="left", padx=(10, 0))
        for hint in (self.chrome_hint, self.agent_hint):
            hint.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(200, e.width - 4)))

        footer = tk.Frame(root, bg=BG, padx=20)  # see _credits for the right-hand side
        footer.pack(side="bottom", fill="x", pady=(0, 8))
        self._credits(footer).pack(side="right")
        tk.Label(footer, bg=BG, fg=GREY, font=(FONT, 8), anchor="w",
                 text=f"{APP_NAME} {VERSION} · settings and results: {PROJECT_ROOT}").pack(
            side="left", fill="x", expand=True)
        activity = tk.Frame(root, bg=BG, padx=20, pady=14)
        activity.pack(fill="both", expand=True)
        bar = tk.Frame(activity, bg=BG)
        bar.pack(fill="x", pady=(0, 6))
        tk.Label(bar, text="Activity", bg=BG, fg=TEXT, font=(FONT, 12, "bold")).pack(side="left")
        Button(bar, "Open results folder", self.open_results, color=TEXT, filled=False).pack(side="right")
        self.check_button = Button(bar, "Check setup", self.check_setup, color=TEXT, filled=False)
        self.check_button.pack(side="right", padx=(0, 10))

        box = tk.Frame(activity, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
        box.pack(fill="both", expand=True)
        self.log = tk.Text(box, bg=CARD, fg=TEXT, font=("Consolas", 9), wrap="word", relief="flat",
                           padx=10, pady=8, state="disabled", cursor="arrow")
        scroll = tk.Scrollbar(box, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)
        self.log.tag_configure("error", foreground=RED)
        self.log.tag_configure("warn", foreground=AMBER)
        self.log.tag_configure("ok", foreground=GREEN)
        self.log.tag_configure("case", font=("Consolas", 9, "bold"), foreground=BLUE)
        self.log.tag_configure("muted", foreground=MUTED)


    # --- background events -> window ---

    def _pump(self) -> None:
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "log":
                    self._append(value)
                elif kind == "chrome":
                    self.chrome_state = value
                elif kind == "agent-done":
                    self.agent_thread = None
                    self.stopping = False
                    control.set_status("Stopped")
                    _console_logging()
                elif kind == "task-done":
                    self.task_thread = None
        except queue.Empty:
            pass
        self._refresh()
        if self.closing_since is not None:
            waited = time.monotonic() - self.closing_since
            if self.agent_thread is None or waited > STOP_WAIT_S:
                self.root.destroy()
                os._exit(0)  # do not wait for a stuck network call
        self.root.after(150, self._pump)

    def _append(self, text: str) -> None:
        text = self._partial_line + text
        lines = text.split("\n")
        self._partial_line = lines.pop()
        if not lines:
            return
        at_end = self.log.yview()[1] > 0.98
        self.log.configure(state="normal")
        for line in lines:
            self.log.insert("end", line + "\n", _tag(line))
        extra = int(self.log.index("end-1c").split(".")[0]) - LOG_MAX_LINES
        if extra > 0:
            self.log.delete("1.0", f"{extra + 1}.0")
        self.log.configure(state="disabled")
        if at_end:
            self.log.see("end")

    def _refresh(self) -> None:
        running = self.agent_thread is not None
        busy = self.task_thread is not None
        state = self.chrome_state
        if state == "ready":
            self.chrome_status.set(GREEN, "Open · VinSearch is open")
        elif state == "open":
            self.chrome_status.set(AMBER, "Open · VinSearch is not open in it")
        else:
            self.chrome_status.set(GREY, "Closed")
        _set_text(self.chrome_hint, (
            "The agent's own Chrome. Log in to VinSearch there and open the remote desktop with the "
            "brand tiles. Leave it open: other windows may cover it, but do not minimize it."))
        if state == "closed":
            self.chrome_button.set("Open Chrome", enabled=not busy, color=BLUE)
        else:
            self.chrome_button.set("Close Chrome", enabled=not (busy or running), color=MUTED)

        s = self.settings
        _set_text(self.agent_hint, (
            f"Takes the cards in “{s.asana_columns[0]}”, finds the codes in VinSearch, writes them on "
            f"each card and moves it. Looks for new cards every {s.watch_minutes:g} min."))
        if self.stopping:
            self.agent_status.set(AMBER, "Stopping after the current step…")
        elif running:
            text = control.status()
            if text.startswith("Working"):
                self.agent_status.set(BLUE, text)
            elif state != "ready":
                self.agent_status.set(AMBER, "Waiting for VinSearch: open Chrome and log in")
            elif text.startswith("Asana not reachable"):
                self.agent_status.set(AMBER, text)
            else:
                self.agent_status.set(GREEN, text)
        else:
            self.agent_status.set(GREY, "Stopped")
        self.agent_button.set("Stop" if running else "Start", enabled=not (self.stopping or (busy and not running)),
                              color=RED if running else GREEN)
        self.look_button.set(enabled=running and not self.stopping and not control.status().startswith("Working"))
        self.check_button.set(enabled=not (busy or running))

    def _watch_chrome(self) -> None:
        while True:
            self.events.put(("chrome", chrome.chrome_state(self.settings.cdp_url, self.settings.epc_url_hint)))
            time.sleep(2)

    def _in_background(self, name: str, work) -> None:
        def run():
            try:
                work()
            except Exception as e:
                print(f"[!!] {name} failed: {e}")
                traceback.print_exc()
            finally:
                self.events.put(("task-done", name))

        self.task_thread = threading.Thread(target=run, name=name, daemon=True)
        self.task_thread.start()
        self._refresh()

    # --- buttons ---

    def toggle_chrome(self) -> None:
        s = self.settings
        if self.chrome_state == "closed":
            def work():
                print("Opening the agent's Chrome…")
                chrome.open_chrome(s.cdp_url, CHROME_PROFILE_DIR, s.epc_start_url)
                for _ in range(20):  # wait for it to answer, so the buttons do not flicker
                    if chrome.chrome_state(s.cdp_url, s.epc_url_hint) != "closed":
                        print("Chrome is open. Log in to VinSearch there if it asks, and open the remote desktop.")
                        return
                    time.sleep(0.5)
                print("[!!] Chrome did not answer. If an old agent Chrome window is open, close it and try again.")
            self._in_background("Open Chrome", work)
        else:
            if not messagebox.askyesno(APP_NAME, "Close the agent's Chrome window?", parent=self.root):
                return

            def work():
                chrome.close_chrome(s.cdp_url)
                print("The agent's Chrome was closed.")
            self._in_background("Close Chrome", work)

    def toggle_agent(self) -> None:
        if self.agent_thread is not None:
            self.stopping = True
            control.request_stop()
            print("Stop pressed: the agent stops after its current step. "
                  "A card it was working on stays in the to-do column and is done next time.")
            self._refresh()
            return
        self.settings = load_settings(override=True)
        s = self.settings
        missing = [name for name, value in (("the Gemini API key", s.gemini_api_key),
                                            ("the Asana token", s.asana_token),
                                            ("the Asana board", s.asana_project_gid)) if not value]
        if missing:
            messagebox.showwarning(APP_NAME, "Please fill in " + ", ".join(missing) + " in Settings first.",
                                   parent=self.root)
            self.open_settings()
            return
        if self.chrome_state != "ready":
            messagebox.showwarning(APP_NAME, (
                "VinSearch is not open yet.\n\nPress “Open Chrome”, log in to VinSearch and open the "
                "remote desktop with the brand tiles. Then press Start."), parent=self.root)
            return
        control.reset()
        control.set_status("Starting")

        def run():
            import run_demo
            try:
                run_demo.cmd_watch(s, s.watch_minutes)
            except Exception as e:
                print(f"[!!] The agent stopped because of a program error: {e}")
                traceback.print_exc()
            finally:
                self.events.put(("agent-done", None))

        self.agent_thread = threading.Thread(target=run, name="Asana agent", daemon=True)
        self.agent_thread.start()
        self._refresh()

    def look_now(self) -> None:
        print("Looking at Asana now.")
        control.wake()

    def check_setup(self, look_at_chrome: bool = True) -> None:
        """Check Chrome, the Gemini key and Asana. look_at_chrome: also attach to the VinSearch tab
        the way the agent does (brings that window to the front)."""
        self.settings = load_settings(override=True)
        s = self.settings

        def work():
            import run_demo
            print("Checking the setup…")
            state = chrome.chrome_state(s.cdp_url, s.epc_url_hint)
            if state == "ready" and look_at_chrome:
                from .browser import BrowserSetupError, HorizonBrowser
                try:
                    with HorizonBrowser(s.cdp_url, s.epc_url_hint) as browser:
                        width, height = browser.screen_size()
                    print(f"[ok] The agent's Chrome is open with VinSearch, and the agent can see it "
                          f"({width}x{height}).")
                except BrowserSetupError as e:
                    print(f"[!!] {e}")
            else:
                print({"ready": "[ok] The agent's Chrome is open with VinSearch.",
                       "open": "[!!] The agent's Chrome is open, but VinSearch is not: open VinSearch in it.",
                       "closed": "[--] The agent's Chrome is not open yet: press Open Chrome."}[state])
            for _, line in (run_demo.check_gemini(s), run_demo.check_asana(s)):
                print(line)
            print("Check finished.")
        self._in_background("Check setup", work)

    def open_results(self) -> None:
        folder = self.settings.output_dir
        folder.mkdir(parents=True, exist_ok=True)
        os.startfile(folder)  # noqa: S606 (Windows only, opens Explorer)

    def open_settings(self) -> None:
        if getattr(self, "_settings_window", None) and self._settings_window.winfo_exists():
            self._settings_window.lift()
            return
        self._settings_window = SettingsWindow(self.root, self.settings, self.on_settings_saved,
                                               agent_running=self.agent_thread is not None)

    def on_settings_saved(self) -> None:
        self.settings = load_settings(override=True)
        print("Settings saved." + (" They apply the next time you press Start." if self.agent_thread else ""))
        self._refresh()
        if self.agent_thread is None and self.task_thread is None:
            self.check_setup(look_at_chrome=False)

    def on_close(self) -> None:
        if self.closing_since is not None:
            return
        if self.agent_thread is not None:
            working = control.status().startswith("Working")
            question = ("The agent is working on a card. Stop it and close VIN-AI?\n\n"
                        "That card stays in the to-do column and is done next time." if working else
                        "The Asana agent is running. Stop it and close VIN-AI?")
            if not messagebox.askyesno(APP_NAME, question, parent=self.root):
                return
            self.stopping = True
            control.request_stop()
            self.closing_since = time.monotonic()
            self.root.title(f"{APP_NAME} · closing…")
            return
        self.root.destroy()
        os._exit(0)


def _tag(line: str) -> str | tuple:
    if "[!!]" in line or " ERROR " in line or line.startswith(("Traceback", "  File ")):
        return "error"
    if " WARNING " in line or "not reachable" in line:
        return "warn"
    if "=== Case" in line:
        return "case"
    if "[ok]" in line or "-> FOUND" in line or "codes written" in line:
        return "ok"
    if line.startswith(("---", "[--]")) or "no new cards" in line:
        return "muted"
    return ()


# --- settings ----------------------------------------------------------------------------------

FIELDS = (
    # key, label, secret, hint
    ("GEMINI_API_KEY", "Gemini API key", True, "From aistudio.google.com/apikey"),
    ("ASANA_TOKEN", "Asana token", True,
     "Asana › profile picture › Settings › Apps › Manage developer apps › + Create new token"),
    ("ASANA_PROJECT_GID", "Asana board", False, "Paste the board's link from the browser (or its number)"),
    ("WATCH_MINUTES", "Look for new cards every", False, "minutes"),
)
ADVANCED = (
    ("VIN_AGENT_MODEL", "Gemini model", False, ""),
    ("ASANA_COLUMN_TODO", "Column: to do", False, ""),
    ("ASANA_COLUMN_FOUND", "Column: all found", False, ""),
    ("ASANA_COLUMN_PARTIAL", "Column: partly found / doubt", False, ""),
    ("ASANA_COLUMN_NOT_FOUND", "Column: nothing found", False, ""),
)


class SettingsWindow(tk.Toplevel):
    def __init__(self, parent: tk.Tk, settings: Settings, on_saved, agent_running: bool):
        super().__init__(parent, bg=CARD, padx=24, pady=20)
        self.title(f"{APP_NAME} · Settings")
        self.transient(parent)
        self.resizable(False, False)
        self._on_saved = on_saved
        stored = {k: v or "" for k, v in dotenv_values(ENV_FILE).items()} if ENV_FILE.exists() else {}
        current = {
            "GEMINI_API_KEY": stored.get("GEMINI_API_KEY", ""),
            "ASANA_TOKEN": stored.get("ASANA_TOKEN", ""),
            "ASANA_PROJECT_GID": stored.get("ASANA_PROJECT_GID", ""),
            "WATCH_MINUTES": f"{settings.watch_minutes:g}",
            "VIN_AGENT_MODEL": settings.model,
            "ASANA_COLUMN_TODO": settings.asana_columns[0],
            "ASANA_COLUMN_FOUND": settings.asana_columns[1],
            "ASANA_COLUMN_PARTIAL": settings.asana_columns[2],
            "ASANA_COLUMN_NOT_FOUND": settings.asana_columns[3],
        }
        self.vars: dict[str, tk.StringVar] = {}

        tk.Label(self, text="Settings", bg=CARD, fg=TEXT, font=(FONT, 15, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 12))
        row = 1
        for key, label, secret, hint in FIELDS:
            row = self._field(row, key, label, secret, hint, current[key])

        self.advanced = tk.Frame(self, bg=CARD)
        toggle = tk.Label(self, text="Advanced ▸", bg=CARD, fg=BLUE, font=(FONT, 9, "underline"), cursor="hand2")
        toggle.grid(row=row, column=0, sticky="w", pady=(10, 0))
        toggle.bind("<Button-1>", lambda _: self._toggle_advanced(toggle))
        self._advanced_row = row + 1
        for i, (key, label, secret, hint) in enumerate(ADVANCED):
            self._field(i, key, label, secret, hint, current[key], parent=self.advanced)

        note = "The agent is running: changes apply the next time you press Start." if agent_running else \
               "Saved on this computer only, in " + str(ENV_FILE)
        self.note = tk.Label(self, text=note, bg=CARD, fg=AMBER if agent_running else GREY, font=(FONT, 8),
                             wraplength=520, justify="left")
        self.note.grid(row=row + 2, column=0, columnspan=3, sticky="w", pady=(14, 0))
        buttons = tk.Frame(self, bg=CARD)
        buttons.grid(row=row + 3, column=0, columnspan=3, sticky="e", pady=(14, 0))
        Button(buttons, "Cancel", self.destroy, color=TEXT, filled=False).pack(side="right")
        Button(buttons, "Save", self.save).pack(side="right", padx=(0, 10))
        self.bind("<Escape>", lambda _: self.destroy())
        self.bind("<Return>", lambda _: self.save())

        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + 60
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.grab_set()
        self.focus_force()

    def _field(self, row: int, key: str, label: str, secret: bool, hint: str, value: str,
               parent: tk.Misc | None = None) -> int:
        parent = parent or self
        var = self.vars[key] = tk.StringVar(value=value)
        tk.Label(parent, text=label, bg=CARD, fg=TEXT, font=(FONT, 10)).grid(
            row=row, column=0, sticky="w", padx=(0, 14), pady=(6, 0))
        if key == "WATCH_MINUTES":
            box = tk.Frame(parent, bg=CARD)
            box.grid(row=row, column=1, sticky="w", pady=(6, 0))
            tk.Entry(box, textvariable=var, width=6, font=(FONT, 10), relief="solid", bd=1).pack(
                side="left", ipady=3)
            tk.Label(box, text=hint, bg=CARD, fg=MUTED, font=(FONT, 10)).pack(side="left", padx=(8, 0))
            return row + 1
        entry = tk.Entry(parent, textvariable=var, width=46, font=(FONT, 10), relief="solid", bd=1,
                         show="•" if secret else "")
        entry.grid(row=row, column=1, sticky="w", pady=(6, 0), ipady=3)
        if secret:
            shown = tk.BooleanVar(value=False)
            tk.Checkbutton(parent, text="show", variable=shown, bg=CARD, font=(FONT, 9), activebackground=CARD,
                           command=lambda: entry.configure(show="" if shown.get() else "•")).grid(
                row=row, column=2, sticky="w", padx=(8, 0), pady=(6, 0))
        if hint:
            link = "aistudio.google.com" in hint
            note = tk.Label(parent, text=hint, bg=CARD, fg=BLUE if link else MUTED, font=(FONT, 8),
                            cursor="hand2" if link else "")
            note.grid(row=row + 1, column=1, columnspan=2, sticky="w")
            if link:
                note.bind("<Button-1>", lambda _: webbrowser.open("https://aistudio.google.com/apikey"))
            return row + 2
        return row + 1

    def _toggle_advanced(self, toggle: tk.Label) -> None:
        if self.advanced.winfo_ismapped():
            self.advanced.grid_remove()
            toggle.configure(text="Advanced ▸")
        else:
            self.advanced.grid(row=self._advanced_row, column=0, columnspan=3, sticky="w", pady=(4, 0))
            toggle.configure(text="Advanced ▾")

    def save(self) -> None:
        values = {key: var.get().strip() for key, var in self.vars.items()}
        board = values["ASANA_PROJECT_GID"]
        if board:
            gid = project_gid_from(board)
            if gid is None:
                messagebox.showerror(APP_NAME, "The Asana board should be the board's link (with /project/ "
                                     "and a long number in it) or that number.", parent=self)
                return
            values["ASANA_PROJECT_GID"] = gid
        try:
            minutes = float(values["WATCH_MINUTES"].replace(",", "."))
            if not 1 <= minutes <= 240:
                raise ValueError
            values["WATCH_MINUTES"] = f"{minutes:g}"
        except ValueError:
            messagebox.showerror(APP_NAME, "“Look for new cards every” should be a number of minutes "
                                 "between 1 and 240.", parent=self)
            return
        for key, _, _, _ in ADVANCED:
            if not values[key]:
                messagebox.showerror(APP_NAME, "The advanced settings cannot be empty.", parent=self)
                return
        save_env(values)
        self.destroy()
        self._on_saved()


# --- start ------------------------------------------------------------------------------------

def _single_instance():
    """A named lock; None if another VIN-AI window already holds it."""
    if sys.platform != "win32":
        return True
    import ctypes
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel32.CreateMutexW(None, False, "Local\\VIN-AI-agent-app")
    if not handle or kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        return None
    return handle


def main() -> None:
    if sys.platform == "win32":
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # sharp text on high-resolution screens
        except (AttributeError, OSError):
            pass
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("VIN-AI.Agent")
        except (AttributeError, OSError):
            pass
    lock = _single_instance()
    root = tk.Tk()
    if lock is None:
        root.withdraw()
        messagebox.showinfo(APP_NAME, "VIN-AI is already open. Look for it in the taskbar.")
        root.destroy()
        return
    App(root, check_on_start="--check" in sys.argv)  # VIN-AI.exe --check: run Check setup at once
    root.mainloop()


if __name__ == "__main__":
    main()
