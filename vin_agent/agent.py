"""Block 2: the Gemini computer-use loop that looks up one card in VinSearch.

Adapted from google/computer-use-preview (agent.py, Apache-2.0). Changes:
- Browser navigation actions are switched off; key presses go through a guard.
- Extra functions: report_part_result, clear_field, zoom_in, request_relogin.
- Stops when every part on the card has a reported result, or at a step limit.
- Answers the catalog language dialog itself (dialogs.py) before Gemini sees the screen.
- Switches the remote keyboard from RU to EN (dialogs.py) before clearing or typing into a field.
"""

from __future__ import annotations

import difflib
import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from google import genai
from google.genai import types

from . import control
from .browser import FatalBrowserError, HorizonBrowser, Screen, check_keys
from .cards import Part
from .dialogs import answer_known_dialogs, ensure_english_keyboard, mark_etka_fitting_rows

log = logging.getLogger(__name__)

LEGACY_MODELS = {"gemini-2.5-computer-use-preview-10-2025", "gemini-3-flash-preview", "gemini-3.1-pro-preview"}
EXCLUDED_ACTIONS = ["navigate", "go_back", "go_forward", "middle_click"]
EXCLUDED_LEGACY_ACTIONS = ["navigate", "go_back", "go_forward", "search"]
# Old screenshots are dropped in batches: when more than SCREENSHOT_TURNS_MAX turns hold one,
# all but the newest SCREENSHOT_TURNS_KEPT lose theirs. Between prunes the conversation only
# grows at the end, so Gemini's cache can reuse everything before the newest turn (cached input
# costs a tenth). Dropping one per step changed an old turn every step and broke that reuse.
SCREENSHOT_TURNS_KEPT = 3
SCREENSHOT_TURNS_MAX = 6
MAX_NUDGES = 2
RETRY_DELAYS_S = (3, 6, 12, 25, 45, 60)
REPORT_STATUSES = ("FOUND", "DOUBT", "NOT_FOUND", "VIN_INVALID", "CATALOG_UNAVAILABLE")

_S = types.Schema
_T = types.Type

CUSTOM_FUNCTIONS = [
    types.FunctionDeclaration(
        name="report_part_result",
        description=("Record the result for ONE part of the card. Call it while the parts table "
                     "showing the code is on screen: the screen is saved as proof."),
        parameters=_S(type=_T.OBJECT, properties={
            "part_name": _S(type=_T.STRING, description="The part's text exactly as written on the card."),
            "status": _S(type=_T.STRING, description="One of: " + ", ".join(REPORT_STATUSES) + "."),
            "code": _S(type=_T.STRING, description="The best code, as shown in the catalog. Empty if none."),
            "alternatives": _S(type=_T.ARRAY, items=_S(type=_T.STRING),
                               description="Other codes that also fit (for DOUBT). Empty otherwise."),
            "catalog_path": _S(type=_T.STRING, description="The clicks that led to the table."),
            "reason": _S(type=_T.STRING, description="Why this row; what else was close."),
        }, required=["part_name", "status", "reason"]),
    ),
    types.FunctionDeclaration(
        name="clear_field",
        description=("Click into a text field and delete its contents (End + Backspace). Use it "
                     "before typing a VIN. x, y use the same 0-1000 grid as your clicks."),
        parameters=_S(type=_T.OBJECT, properties={
            "x": _S(type=_T.INTEGER), "y": _S(type=_T.INTEGER),
        }, required=["x", "y"]),
    ),
    types.FunctionDeclaration(
        name="zoom_in",
        description=("Get an enlarged, sharp image of part of the screen, to read small text such "
                     "as a typed VIN or part numbers. The box uses the same 0-1000 grid as clicks: "
                     "x, y = top-left corner; width, height = size."),
        parameters=_S(type=_T.OBJECT, properties={
            "x": _S(type=_T.INTEGER), "y": _S(type=_T.INTEGER),
            "width": _S(type=_T.INTEGER), "height": _S(type=_T.INTEGER),
        }, required=["x", "y", "width", "height"]),
    ),
    types.FunctionDeclaration(
        name="request_relogin",
        description=("Ask the user to log out of VinSearch and log back in. Only for the message "
                     "'RESTART THE CATALOGUE - Your session has ended', or a catalog login page that "
                     "came back after you reopened the tile twice. A catalog login page seen for the "
                     "first time is NOT a reason: close that window and click the tile again, it signs "
                     "in by itself. Waits for the user. You never log in yourself."),
        parameters=_S(type=_T.OBJECT, properties={
            "reason": _S(type=_T.STRING, description="What you saw on screen."),
        }, required=["reason"]),
    ),
]


@dataclass
class AgentOutcome:
    reports: dict[int, dict] = field(default_factory=dict)   # part index (1-based) -> report args
    screenshots: dict[int, str] = field(default_factory=dict)  # part index -> saved file
    steps: int = 0
    stop_reason: str = ""
    input_tokens: int = 0
    cached_tokens: int = 0   # part of input_tokens served from Gemini's cache (billed at ~10%)
    output_tokens: int = 0


def _ask_user(prompt: str) -> bool:
    """Ask the person at the computer: a Yes/No window on Windows, else the console.

    A window works however the demo was started (terminal, shortcut, background) and is
    hard to miss. Returns False if nobody can answer.
    """
    if sys.platform == "win32":
        try:
            import ctypes
            # MB_YESNO | MB_ICONQUESTION | MB_SYSTEMMODAL | MB_SETFOREGROUND | MB_TOPMOST
            flags = 0x4 | 0x20 | 0x1000 | 0x10000 | 0x40000
            answer = ctypes.windll.user32.MessageBoxW(None, prompt, "VIN agent needs you", flags)
            if answer == 0:  # the window could not be shown
                raise OSError(ctypes.get_last_error() or "MessageBoxW returned 0")
            log.info("Asked the user: %s -> %s (code %d)", prompt.strip().splitlines()[0],
                     "yes" if answer == 6 else "no", answer)
            return answer == 6  # IDYES
        except Exception as e:  # no desktop: fall back to the console
            log.warning("Could not show a Yes/No window (%s); asking on the console.", e)
    try:
        if not sys.stdin or not sys.stdin.isatty():
            return False
        answer = input(prompt + " [y/N] ").strip().lower()
    except EOFError:
        return False
    return answer in ("y", "yes", "s", "si", "sí")


def _match_part(name: str, parts: list[Part]) -> int | None:
    """Map the model's part_name to the card's part (1-based index)."""
    def norm(s: str) -> str:
        return " ".join(s.casefold().split())

    names = [norm(p.name) for p in parts]
    wanted = norm(name)
    if wanted in names:
        return names.index(wanted) + 1
    if len(parts) == 1:
        return 1
    close = difflib.get_close_matches(wanted, names, n=1, cutoff=0.6)
    return names.index(close[0]) + 1 if close else None


class CaseAgent:
    def __init__(
        self,
        client: genai.Client,
        model: str,
        browser: HorizonBrowser,
        system_prompt: str,
        task_prompt: str,
        parts: list[Part],
        evidence_dir: Path,
        case_id: int,
        max_steps: int,
        thinking_level: str = "LOW",
        ask_user: Callable[[str], bool] = _ask_user,
        answer_dialogs: bool = True,
        fix_keyboard: bool = True,
        wrap_up_after: int | None = None,
        mark_etka_rows: bool = False,
    ):
        self._client = client
        self._model = model
        self._browser = browser
        self._parts = parts
        self._evidence_dir = evidence_dir
        self._case_id = case_id
        self._max_steps = max_steps
        self._mark_etka_rows = mark_etka_rows
        # After this many steps the agent is told to report what it has: a card can never run on
        # for ever (e.g. going round the same menus), and still ends with an answer.
        self._wrap_up_after = wrap_up_after if wrap_up_after and wrap_up_after < max_steps else None
        self._ask_user = ask_user
        self._answer_dialogs = answer_dialogs
        self._fix_keyboard = fix_keyboard
        self._last_point: tuple[int, int] | None = None  # last place clicked: the field being typed into
        self._legacy = model in LEGACY_MODELS
        self._outcome = AgentOutcome()

        first_screen, _ = self._known_dialogs(browser.screen(settle=False))
        self._contents: list[types.Content] = [
            types.Content(role="user", parts=[
                types.Part(text=task_prompt),
                types.Part.from_bytes(data=first_screen.png, mime_type="image/png"),
            ])
        ]
        self._config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=[
                types.Tool(computer_use=types.ComputerUse(
                    environment=types.Environment.ENVIRONMENT_BROWSER,
                    excluded_predefined_functions=EXCLUDED_LEGACY_ACTIONS if self._legacy else EXCLUDED_ACTIONS,
                )),
                types.Tool(function_declarations=CUSTOM_FUNCTIONS),
            ],
            thinking_config=types.ThinkingConfig(
                include_thoughts=True,
                thinking_level=types.ThinkingLevel(thinking_level),
            ),
            # We run the function calls ourselves; the library's automatic mode is not used.
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

    # --- main loop -------------------------------------------------------------

    def run(self) -> AgentOutcome:
        nudges = 0
        out = self._outcome
        while out.steps < self._max_steps:
            control.check_stop()  # the app's Stop button: the card is left as it is, for next time
            out.steps += 1
            try:
                response = self._generate()
            except Exception as e:  # API down, quota, bad model name …
                out.stop_reason = f"Gemini API error: {e}"
                log.error(out.stop_reason)
                return out

            if not response.candidates:
                out.stop_reason = f"Gemini returned no answer ({response.prompt_feedback})"
                log.error(out.stop_reason)
                return out
            candidate = response.candidates[0]
            calls = [p.function_call for p in (candidate.content.parts if candidate.content else []) or []
                     if p.function_call]
            if not calls and candidate.finish_reason == types.FinishReason.MALFORMED_FUNCTION_CALL:
                log.warning("Malformed function call; asking again.")
                continue
            if candidate.content:
                self._contents.append(candidate.content)
            self._log_thoughts(candidate)

            if not calls:
                missing = self._missing_parts()
                if not missing:
                    out.stop_reason = "done"
                    return out
                if nudges >= MAX_NUDGES:
                    out.stop_reason = "agent stopped without reporting every part"
                    return out
                nudges += 1
                self._contents.append(types.Content(role="user", parts=[types.Part(text=(
                    "These parts have no result yet: " + "; ".join(f'"{p}"' for p in missing) +
                    ". Continue the lookup, or call report_part_result for each one "
                    "(NOT_FOUND with a reason if it cannot be found)."))]))
                continue

            responses = []
            for call in calls:
                fr = self._handle_call(call)
                if fr is None:  # the user refused a safety confirmation
                    out.stop_reason = "stopped: the user refused an action flagged by Gemini's safety check"
                    return out
                responses.append(fr)
            if self._wrap_up_after and out.steps >= self._wrap_up_after and self._missing_parts():
                left = self._max_steps - out.steps
                log.warning("Step budget: %d steps used, %d left; asking the agent to report now.",
                            out.steps, left)
                last = responses[-1].response
                last["note"] = " ".join(n for n in (last.get("note"), (
                    f"STEP BUDGET: you have used {out.steps} steps and only {left} are left. Stop "
                    "exploring and do not navigate back. Call report_part_result now for every part "
                    "without a result: the best code you have seen (DOUBT with the other candidates as "
                    "alternatives if unsure or if its table is not on screen), or NOT_FOUND with a "
                    "short reason.")) if n)
            self._contents.append(types.Content(
                role="user", parts=[types.Part(function_response=fr) for fr in responses]))
            self._prune_screenshots()

            if not self._missing_parts():
                out.stop_reason = "done"
                return out

        out.stop_reason = f"step limit reached ({self._max_steps})"
        return out

    def _generate(self) -> types.GenerateContentResponse:
        # Gemini sometimes answers 503 "high demand" for a while: wait it out (~2.5 min in total).
        for delay in (*RETRY_DELAYS_S, None):
            try:
                response = self._client.models.generate_content(
                    model=self._model, contents=self._contents, config=self._config)
                usage = response.usage_metadata
                if usage:
                    self._outcome.input_tokens += usage.prompt_token_count or 0
                    self._outcome.cached_tokens += getattr(usage, "cached_content_token_count", 0) or 0
                    self._outcome.output_tokens += ((usage.candidates_token_count or 0)
                                                    + (getattr(usage, "thoughts_token_count", 0) or 0))
                return response
            except Exception as e:
                if delay is None or _is_daily_quota(e):
                    raise
                log.warning("Gemini call failed; retrying in %d s: %s", delay, str(e)[:600])
                control.sleep(delay)
        raise RuntimeError("unreachable")

    # --- function calls ----------------------------------------------------------

    def _handle_call(self, call: types.FunctionCall) -> types.FunctionResponse | None:
        args = dict(call.args or {})
        safety = args.pop("safety_decision", None)
        extra: dict = {}
        log.info("step %d: %s %s", self._outcome.steps, call.name, _short(args))

        if safety and safety.get("decision") == "require_confirmation":
            explanation = safety.get("explanation", "")
            log.warning("Gemini's safety check wants confirmation: %s", explanation)
            what = args.get("intent") or f"{call.name} {_short(args)}"
            if not self._ask_user(
                f"Case {self._case_id}: Gemini's safety check wants a person to confirm the next action.\n\n"
                f"Action: {what}\n\nWhy it asks: {explanation}\n\n"
                "Look at the VinSearch window. Allow this action?"
            ):
                return None
            extra["safety_acknowledgement"] = "true"

        try:
            result = self._dispatch(call.name, args)
        except FatalBrowserError:
            raise  # cannot see or use the tab any more: never keep acting blind
        except Exception as e:
            log.exception("Action %s failed", call.name)
            result = ({"error": f"{e.__class__.__name__}: {e}"}, self._browser.screen(settle=False))

        payload, image = result if isinstance(result, tuple) else (result, None)
        if isinstance(image, Screen):
            image, note = self._known_dialogs(image)
            if note:
                payload["note"] = " ".join(n for n in (payload.get("note"), note) if n)
            payload = {"url": image.url, **payload}
            image = image.png
            if self._mark_etka_rows:
                image, rows_note = self._etka_rows(image)
                if rows_note:
                    payload["note"] = " ".join(n for n in (payload.get("note"), rows_note) if n)
        payload.update(extra)
        kwargs = {"name": call.name, "response": payload}
        if call.id:
            kwargs["id"] = call.id
        if image:
            kwargs["parts"] = [types.FunctionResponsePart(
                inline_data=types.FunctionResponseBlob(mime_type="image/png", data=image))]
        return types.FunctionResponse(**kwargs)

    def _etka_rows(self, png: bytes) -> tuple[bytes, str | None]:
        try:
            return mark_etka_fitting_rows(png)
        except Exception as e:  # never let this helper break a lookup
            log.warning("Could not check ETKA rows: %s", e)
            return png, None

    def _known_dialogs(self, screen: Screen) -> tuple[Screen, str | None]:
        """Press OK on the English language dialog if it is on screen (see dialogs.py)."""
        if not self._answer_dialogs:
            return screen, None
        try:
            return answer_known_dialogs(self._browser, screen)
        except FatalBrowserError:
            raise
        except Exception as e:  # never let this helper break a lookup: Gemini handles the dialog
            log.warning("Could not answer the language dialog automatically: %s", e)
            return self._browser.screen(settle=False), None

    def _english_keyboard(self) -> str | None:
        """Switch the remote keyboard from RU to EN if needed (see dialogs.py); a note or None."""
        if not self._fix_keyboard:
            return None
        try:
            return ensure_english_keyboard(self._browser)
        except FatalBrowserError:
            raise
        except Exception as e:  # never let this helper break a lookup
            log.warning("Could not check the keyboard layout: %s", e)
            return None

    def _px(self, x: float, y: float) -> tuple[int, int]:
        width, height = self._browser.screen_size()
        return int(x / 1000 * width), int(y / 1000 * height)

    def _dispatch(self, name: str, a: dict):
        b = self._browser
        # Custom functions.
        if name == "report_part_result":
            return self._report(a)
        if name == "clear_field":
            note = self._english_keyboard()
            self._last_point = self._px(a["x"], a["y"])
            return _noted(note), b.clear_field(*self._last_point)
        if name == "zoom_in":
            x, y = self._px(a["x"], a["y"])
            w, h = self._px(a["width"], a["height"])
            return {"zoomed": True}, b.zoom(x, y, w, h)
        if name == "request_relogin":
            return self._relogin(a.get("reason", ""))

        # Predefined computer-use actions (current names first, then legacy ones).
        if name in ("click", "click_at"):
            self._last_point = self._px(a["x"], a["y"])
            return {}, b.click(*self._last_point)
        if name == "double_click":
            return {}, b.click(*self._px(a["x"], a["y"]), click_count=2)
        if name == "triple_click":
            return {}, b.click(*self._px(a["x"], a["y"]), click_count=3)
        if name == "right_click":
            return {}, b.click(*self._px(a["x"], a["y"]), button="right")
        if name in ("move", "hover_at"):
            return {}, b.move(*self._px(a["x"], a["y"]))
        if name == "mouse_down":
            return {}, b.mouse_down(*self._px(a["x"], a["y"]))
        if name == "mouse_up":
            return {}, b.mouse_up(*self._px(a["x"], a["y"]))
        if name == "drag_and_drop":
            # Older models send x/y + destination_x/y; newer ones start_x/y + end_x/y.
            x, y = self._px(a.get("start_x", a.get("x")), a.get("start_y", a.get("y")))
            to_x, to_y = self._px(a.get("end_x", a.get("destination_x")),
                                  a.get("end_y", a.get("destination_y")))
            return {}, b.drag_and_drop(x, y, to_x, to_y)
        if name == "type":
            note = self._english_keyboard()
            if note and self._last_point:
                b.click(*self._last_point)  # the switch took the focus: back into the field
            return _noted(note), b.type_text(a["text"], bool(a.get("press_enter", False)))
        if name == "type_text_at":
            note = self._english_keyboard()
            x, y = self._last_point = self._px(a["x"], a["y"])
            if a.get("clear_before_typing", True):
                b.clear_field(x, y)
            else:
                b.click(x, y)
            return _noted(note), b.type_text(a["text"], bool(a.get("press_enter", False)))
        if name in ("scroll", "scroll_at"):
            return {}, self._scroll(a)
        if name == "scroll_document":
            return {}, self._scroll({"x": 500, "y": 500, "direction": a["direction"], "magnitude": 800})
        if name in ("press_key", "hotkey", "key_combination"):
            keys = a.get("keys", a.get("key", ""))
            return self._press(keys)
        if name in ("key_down", "key_up"):
            keys, blocked = check_keys([a["key"]])
            if keys == ["Shift"]:  # holding Shift (e.g. Shift+click) is harmless
                blocked = None
            if blocked:
                return {"error": blocked}, b.screen(settle=False)
            return {}, (b.key_down if name == "key_down" else b.key_up)(keys[0])
        if name == "wait":
            return {}, b.wait(float(a.get("seconds", 2)))
        if name == "wait_5_seconds":
            return {}, b.wait(5)
        if name in ("take_screenshot", "open_web_browser"):
            return {}, b.screen(settle=False)
        if name in ("navigate", "go_back", "go_forward", "search", "middle_click"):
            return {"error": "Browser navigation is not allowed: everything happens inside the remote desktop."}, b.screen(settle=False)
        return {"error": f"Unknown action {name}."}, b.screen(settle=False)

    def _scroll(self, a: dict) -> Screen:
        x, y = self._px(a.get("x", 500), a.get("y", 500))
        direction = a.get("direction", "down")
        if "magnitude_in_pixels" in a:
            amount = int(a["magnitude_in_pixels"])
        else:
            width, height = self._browser.screen_size()
            size = height if direction in ("up", "down") else width
            amount = int(a.get("magnitude", 800) / 1000 * size)
        dx = {"left": -amount, "right": amount}.get(direction, 0)
        dy = {"up": -amount, "down": amount}.get(direction, 0)
        return self._browser.scroll(x, y, dx, dy)

    def _press(self, keys) -> tuple[dict, Screen]:
        normalized, blocked = check_keys(keys)
        if blocked:
            log.warning("Blocked key press %s: %s", keys, blocked)
            return {"error": blocked}, self._browser.screen(settle=False)
        return {}, self._browser.press(normalized)

    def _report(self, a: dict) -> dict:
        status = str(a.get("status", "")).strip().upper()
        if status not in REPORT_STATUSES:
            return {"error": f"status must be one of {', '.join(REPORT_STATUSES)}"}
        index = _match_part(str(a.get("part_name", "")), self._parts)
        if index is None:
            return {"error": "part_name does not match the card. Use one of: " +
                    "; ".join(f'"{p.name}"' for p in self._parts)}
        a["status"] = status
        self._outcome.reports[index] = a
        shot = self._evidence_dir / f"case{self._case_id:02d}_part{index}.png"
        shot.parent.mkdir(parents=True, exist_ok=True)
        shot.write_bytes(self._browser.screen(settle=False).png)
        self._outcome.screenshots[index] = shot.name
        log.info("Reported part %d: %s %s", index, status, a.get("code", ""))
        return {"recorded": True, "parts_still_missing": self._missing_parts()}

    def _relogin(self, reason: str) -> tuple[dict, Screen]:
        log.warning("Agent asks for a VinSearch re-login: %s", reason)
        ok = self._ask_user(
            f"Case {self._case_id}: the catalog says the session ended ({reason}).\n\n"
            "Log out of VinSearch and log back in, open the remote desktop again, "
            "then answer Yes to let the agent retry. No = skip this catalog."
        )
        status = ("user_logged_in_again: close the catalog window, click the brand tile again and retry"
                  if ok else "not_possible: report CATALOG_UNAVAILABLE")
        return {"status": status}, self._browser.screen()

    # --- helpers -----------------------------------------------------------------

    def _missing_parts(self) -> list[str]:
        return [p.name for i, p in enumerate(self._parts, 1) if i not in self._outcome.reports]

    def _log_thoughts(self, candidate: types.Candidate) -> None:
        for part in (candidate.content.parts if candidate.content else []) or []:
            if part.text:
                kind = "thought" if part.thought else "says"
                log.debug("model %s: %s", kind, part.text.strip())

    def _prune_screenshots(self) -> None:
        """Drop old screenshots in batches, to limit cost and context (see SCREENSHOT_TURNS_MAX)."""
        with_images = [
            content for content in self._contents
            if content.role == "user" and content.parts and any(
                (p.function_response and p.function_response.parts) or p.inline_data
                for p in content.parts)]
        if len(with_images) <= SCREENSHOT_TURNS_MAX:
            return
        for content in with_images[:-SCREENSHOT_TURNS_KEPT]:
            for i, p in enumerate(content.parts):
                if p.function_response and p.function_response.parts:
                    p.function_response.parts = None
                elif p.inline_data:
                    content.parts[i] = types.Part(text="[older screenshot removed]")


def _is_daily_quota(error: Exception) -> bool:
    """A used-up daily or free-tier quota: retrying within minutes cannot help."""
    text = str(error)
    return "RESOURCE_EXHAUSTED" in text and ("PerDay" in text or "free_tier" in text)


def _noted(note: str | None) -> dict:
    return {"note": note} if note else {}


def _short(args: dict, limit: int = 160) -> str:
    text = ", ".join(f"{k}={v!r}" for k, v in args.items())
    return text if len(text) <= limit else text[:limit] + "…"
