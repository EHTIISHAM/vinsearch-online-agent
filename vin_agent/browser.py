"""The browser side: the VinSearch tab in the user's own Chrome.

Adapted from google/computer-use-preview (computers/playwright, Apache-2.0),
changed for VinSearch's VMware Horizon client:
- Attaches to a Chrome the user started and logged into (no credentials here),
  instead of launching a fresh browser.
- Never navigates the tab, and closes pop-up tabs instead of following them:
  leaving the page would end the Horizon session.
- Refuses F-keys and Ctrl/Alt/Win shortcuts (F5 reloads the whole Horizon page).
- Clears fields with End + Backspace (Ctrl+A does not work through Horizon) and
  types slowly (fast typing arrived out of order).
"""

from __future__ import annotations

import io
import logging
import sys
import time
from dataclasses import dataclass
from typing import Literal

from PIL import Image
from playwright.sync_api import Page, sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

log = logging.getLogger(__name__)

KEY_MAP = {
    "backspace": "Backspace", "tab": "Tab", "return": "Enter", "enter": "Enter",
    "shift": "Shift", "control": "Control", "ctrl": "Control", "controlormeta": "Control",
    "alt": "Alt", "option": "Alt", "meta": "Meta", "command": "Meta", "cmd": "Meta",
    "win": "Meta", "windows": "Meta", "super": "Meta",
    "escape": "Escape", "esc": "Escape", "space": "Space",
    "pageup": "PageUp", "pagedown": "PageDown", "end": "End", "home": "Home",
    "left": "ArrowLeft", "up": "ArrowUp", "right": "ArrowRight", "down": "ArrowDown",
    "arrowleft": "ArrowLeft", "arrowup": "ArrowUp", "arrowright": "ArrowRight", "arrowdown": "ArrowDown",
    "insert": "Insert", "delete": "Delete", "del": "Delete",
}
SAFE_KEYS = {
    "Enter", "Tab", "Escape", "Backspace", "Delete", "Space", "Home", "End",
    "PageUp", "PageDown", "ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown",
}
BLOCKED_MODIFIERS = {"Control", "Alt", "Meta"}
MODIFIER_KEYS = ("Alt", "Control", "Meta", "Shift")


def normalize_key(key: str) -> str:
    key = key.strip()
    lowered = key.lower()
    if lowered in KEY_MAP:
        return KEY_MAP[lowered]
    if len(lowered) >= 2 and lowered[0] == "f" and lowered[1:].isdigit():
        return "F" + lowered[1:]
    return key


def check_keys(keys: list[str] | str) -> tuple[list[str], str | None]:
    """Normalize a key press and say why it is refused (None = allowed)."""
    if isinstance(keys, str):
        keys = keys.split("+") if len(keys) > 1 else [keys]
    normalized = [normalize_key(k) for k in keys if k.strip()]
    if not normalized:
        return normalized, "No key given."
    if any(k.startswith("F") and k[1:].isdigit() for k in normalized):
        return normalized, ("F-keys are blocked: F5 reloads the whole Horizon page, "
                            "not the catalog. Use the catalog's own buttons instead.")
    if any(k in BLOCKED_MODIFIERS for k in normalized):
        return normalized, ("Ctrl/Alt/Win shortcuts are blocked: they act on the browser, "
                            "and Ctrl shortcuts do not work through Horizon. To clear a field "
                            "use clear_field.")

    def plain(k: str) -> bool:
        return k in SAFE_KEYS or len(k) == 1

    if len(normalized) == 1 and plain(normalized[0]):
        return normalized, None
    if len(normalized) == 2 and normalized[0] == "Shift" and plain(normalized[1]):
        return normalized, None
    return normalized, f"Key combination {'+'.join(normalized)} is not allowed."


@dataclass
class Screen:
    png: bytes
    url: str


class BrowserSetupError(RuntimeError):
    pass


class FatalBrowserError(RuntimeError):
    """The agent can no longer see or use the VinSearch tab: stop the run."""


class LeftEpcError(FatalBrowserError):
    """The tab is no longer on the EPC page: the Horizon session is gone."""


class ScreenUnavailableError(FatalBrowserError):
    """Chrome stopped drawing the page (usually: its window was minimized)."""


SCREENSHOT_TIMEOUT_MS = 10_000


def _restore_like_taskbar(title: str) -> bool:
    """Restore a minimized Chrome window the way a taskbar click does (Windows only).

    Windows puts it back in its previous state (maximized), so the page keeps its size and
    Horizon does not resize the remote desktop. Returns False if it could not be done.
    """
    if sys.platform != "win32" or not title:
        return False
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    found: list[int] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _):
        length = user32.GetWindowTextLengthW(hwnd)
        text = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, text, length + 1)
        cls = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, cls, 64)
        if cls.value == "Chrome_WidgetWin_1" and text.value.startswith(title) and user32.IsIconic(hwnd):
            found.append(hwnd)
        return True

    user32.EnumWindows(visit, 0)
    if len(found) != 1:  # none, or not sure which one
        return False
    user32.ShowWindow(found[0], 9)  # SW_RESTORE
    return True


class HorizonBrowser:
    def __init__(self, cdp_url: str, epc_url_hint: str, type_delay_ms: int = 120,
                 settle_seconds: float = 1.0):
        self._cdp_url = cdp_url
        self._hint = epc_url_hint
        self._type_delay_ms = type_delay_ms
        self._settle = settle_seconds
        self._pw = None
        self._page: Page | None = None
        self._cdp = None

    # --- setup -------------------------------------------------------------

    def __enter__(self) -> "HorizonBrowser":
        self._pw = sync_playwright().start()
        try:
            browser = self._pw.chromium.connect_over_cdp(self._cdp_url)
        except Exception as e:
            self._pw.stop()
            raise BrowserSetupError(
                f"Could not reach Chrome at {self._cdp_url}. Open it with the app's Open Chrome button "
                f"(or start_chrome.bat) and leave it open. ({e.__class__.__name__})"
            ) from e
        pages = [p for ctx in browser.contexts for p in ctx.pages]
        epc_pages = [p for p in pages if self._hint in p.url.lower()]
        if not epc_pages:
            self._pw.stop()
            raise BrowserSetupError(
                "No VinSearch tab found in the agent's Chrome. Open VinSearch there, "
                "log in, and open the remote desktop (the brand launcher) first."
            )
        self._page = epc_pages[0]
        # Make the page behave as if its window were active even while the user works in other
        # windows: Horizon drops keystrokes when the page does not have focus.
        self._cdp = self._page.context.new_cdp_session(self._page)
        self._cdp.send("Emulation.setFocusEmulationEnabled", {"enabled": True})
        self.restore_window()
        self._page.bring_to_front()
        self._page.on("popup", self._close_popup)
        log.info("Attached to %s", self._page.url)
        return self

    def __exit__(self, *exc) -> None:
        # Only disconnect. Never close the user's browser or the Horizon tab.
        try:
            if self._cdp:
                self._cdp.detach()
        except Exception:
            pass
        if self._pw:
            self._pw.stop()

    def _close_popup(self, popup: Page) -> None:
        log.warning("The EPC opened a new tab (%s); closing it and staying on the EPC.", popup.url)
        try:
            popup.close()
        finally:
            self._page.bring_to_front()

    # --- state ---------------------------------------------------------------

    @property
    def page(self) -> Page:
        assert self._page is not None, "use HorizonBrowser inside a with-block"
        return self._page

    def screen_size(self) -> tuple[int, int]:
        size = self.page.viewport_size
        if size:
            return size["width"], size["height"]
        width, height = self.page.evaluate("[window.innerWidth, window.innerHeight]")
        return int(width), int(height)

    def ensure_on_epc(self) -> None:
        if self._hint not in self.page.url.lower():
            raise LeftEpcError(f"The tab left VinSearch (now at {self.page.url}). Stopping.")

    def screen(self, settle: bool = True) -> Screen:
        if settle:
            time.sleep(self._settle)
        self.ensure_on_epc()
        try:
            png = self.page.screenshot(type="png", scale="css", timeout=SCREENSHOT_TIMEOUT_MS)
        except PlaywrightTimeoutError:
            # A minimized window is not drawn, so the screenshot never comes. Restore and retry once.
            log.warning("Screenshot timed out; restoring the Chrome window and retrying.")
            self.restore_window()
            try:
                png = self.page.screenshot(type="png", scale="css", timeout=SCREENSHOT_TIMEOUT_MS)
            except PlaywrightTimeoutError as e:
                raise ScreenUnavailableError(
                    "Chrome is not drawing the VinSearch page, so the agent cannot see it. "
                    "Make sure the agent's Chrome window is not minimized, then run again."
                ) from e
        return Screen(png=png, url=self.page.url)

    def restore_window(self) -> None:
        """Un-minimize the agent's Chrome window, and only that.

        Any other size change makes Horizon resize the remote desktop, so a window that is not
        minimized is left exactly as it is. A minimized one is restored like a taskbar click
        (back to maximized, same size); if that is not possible, via normal then maximized.
        """
        try:
            window_id = self._cdp.send("Browser.getWindowForTarget")["windowId"]
            bounds = self._cdp.send("Browser.getWindowBounds", {"windowId": window_id})["bounds"]
            if bounds.get("windowState") != "minimized":
                return
            log.warning("The agent's Chrome window is minimized; restoring it.")
            if not _restore_like_taskbar(self.page.title()):
                # Chrome refuses minimized -> maximized in one step.
                self._cdp.send("Browser.setWindowBounds",
                               {"windowId": window_id, "bounds": {"windowState": "normal"}})
                time.sleep(1)
                self._cdp.send("Browser.setWindowBounds",
                               {"windowId": window_id, "bounds": {"windowState": "maximized"}})
            time.sleep(3)
        except Exception as e:  # best effort; the screenshot retry decides
            log.warning("Could not restore the Chrome window: %s", e)

    def zoom(self, x: int, y: int, width: int, height: int, min_width: int = 1200) -> bytes:
        """A sharp, enlarged crop of part of the screen (pixel coordinates).

        Takes a whole-page screenshot and crops it here. A clipped screenshot makes Chrome resize
        the page for a moment; when that went wrong (window minimized) the page stayed 900x100
        and Horizon shrank the remote desktop to match.
        """
        screen_w, screen_h = self.screen_size()
        x, y = max(0, x), max(0, y)
        width = max(20, min(width, screen_w - x))
        height = max(20, min(height, screen_h - y))
        self.ensure_on_epc()
        try:
            png = self.page.screenshot(type="png", scale="device", timeout=SCREENSHOT_TIMEOUT_MS)
        except PlaywrightTimeoutError as e:
            raise ScreenUnavailableError(
                "Chrome is not drawing the VinSearch page (zoom failed). "
                "Make sure the agent's Chrome window is not minimized, then run again.") from e
        full = Image.open(io.BytesIO(png))
        ratio = full.width / screen_w  # device pixels per CSS pixel
        image = full.crop((int(x * ratio), int(y * ratio),
                           int((x + width) * ratio), int((y + height) * ratio)))
        if image.width < min_width:
            factor = min_width / image.width
            image = image.resize((int(image.width * factor), int(image.height * factor)),
                                 Image.Resampling.LANCZOS)
        out = io.BytesIO()
        image.save(out, format="PNG")
        return out.getvalue()

    # --- actions (pixel coordinates) ---------------------------------------

    def release_modifiers(self) -> None:
        """Send key-up for Alt, Ctrl, Win and Shift.

        If someone presses Alt+Tab or Ctrl while this window is active and then switches away,
        Horizon sees the key go down but never come up. Normally the page's blur event makes it
        release all keys, but focus emulation (needed so typing works in a covered window) hides
        that event. A modifier then stays held on the remote desktop and every typed letter
        becomes a shortcut, so nothing reaches the field. A key-up for a key that is not held
        does nothing.
        """
        for key in MODIFIER_KEYS:
            self.page.keyboard.up(key)

    def click(self, x: int, y: int, button: Literal["left", "right"] = "left",
              click_count: int = 1) -> Screen:
        self.release_modifiers()
        self.page.mouse.click(x, y, button=button, click_count=click_count)
        return self.screen()

    def move(self, x: int, y: int) -> Screen:
        self.page.mouse.move(x, y)
        return self.screen()

    def mouse_down(self, x: int, y: int) -> Screen:
        self.page.mouse.move(x, y)
        self.page.mouse.down()
        return self.screen()

    def mouse_up(self, x: int, y: int) -> Screen:
        self.page.mouse.move(x, y)
        self.page.mouse.up()
        return self.screen()

    def drag_and_drop(self, x: int, y: int, to_x: int, to_y: int) -> Screen:
        self.page.mouse.move(x, y)
        self.page.mouse.down()
        self.page.mouse.move(to_x, to_y, steps=15)
        self.page.mouse.up()
        return self.screen()

    def scroll(self, x: int, y: int, dx: int, dy: int) -> Screen:
        self.page.mouse.move(x, y)
        self.page.mouse.wheel(dx, dy)
        return self.screen()

    def type_text(self, text: str, press_enter: bool = False) -> Screen:
        self.release_modifiers()
        self.page.keyboard.type(text, delay=self._type_delay_ms)
        if press_enter:
            time.sleep(0.3)
            self.page.keyboard.press("Enter")
        return self.screen()

    def clear_field(self, x: int, y: int, backspaces: int = 40) -> Screen:
        self.release_modifiers()
        self.page.mouse.click(x, y)
        time.sleep(0.3)
        self.page.keyboard.press("End")
        for _ in range(backspaces):
            self.page.keyboard.press("Backspace", delay=20)
        return self.screen()

    def press(self, keys: list[str]) -> Screen:
        """Press an already-checked key or Shift combination."""
        self.release_modifiers()
        if len(keys) == 2:
            self.page.keyboard.down(keys[0])
            self.page.keyboard.press(keys[1])
            self.page.keyboard.up(keys[0])
        else:
            self.page.keyboard.press(keys[0])
        return self.screen()

    def key_down(self, key: str) -> Screen:
        self.page.keyboard.down(key)
        return self.screen(settle=False)

    def key_up(self, key: str) -> Screen:
        self.page.keyboard.up(key)
        return self.screen(settle=False)

    def wait(self, seconds: float) -> Screen:
        time.sleep(max(0.0, min(seconds, 30.0)))
        return self.screen(settle=False)
