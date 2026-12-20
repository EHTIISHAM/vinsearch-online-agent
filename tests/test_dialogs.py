"""The language-dialog detector, on synthetic screens built from the real template."""

import io
import random
from pathlib import Path

from PIL import Image, ImageDraw

from vin_agent.dialogs import ENGLISH_LANGUAGE_DIALOG, find_click_point

TEMPLATE = Image.open(ENGLISH_LANGUAGE_DIALOG.template).convert("RGB")
OK_X, OK_Y = ENGLISH_LANGUAGE_DIALOG.click


def screen_with(dialog: Image.Image | None, at=(707, 452), size=(1920, 945), colour=(255, 255, 255)) -> bytes:
    canvas = Image.new("RGB", size, colour)
    if dialog is not None:
        canvas.paste(dialog, at)
    out = io.BytesIO()
    canvas.save(out, format="PNG")
    return out.getvalue()


def test_found_where_vinsearch_shows_it():
    # Same place as in the live screenshot: OK button centre at (906, 476).
    assert find_click_point(screen_with(TEMPLATE)) == (906, 476)


def test_found_anywhere_on_screen():
    assert find_click_point(screen_with(TEMPLATE, at=(120, 600))) == (120 + OK_X, 600 + OK_Y)
    assert find_click_point(screen_with(TEMPLATE, at=(0, 0), size=(800, 500))) == (OK_X, OK_Y)


def test_found_through_slight_image_noise():
    rng = random.Random(1)
    noisy = TEMPLATE.copy()
    px = noisy.load()
    for x in range(noisy.width):
        for y in range(noisy.height):
            px[x, y] = tuple(max(0, min(255, c + rng.randint(-6, 6))) for c in px[x, y])
    assert find_click_point(screen_with(noisy)) == (906, 476)


def test_not_answered_when_another_language_is_shown():
    other = TEMPLATE.copy()
    draw = ImageDraw.Draw(other)
    draw.rectangle((55, 14, 120, 34), fill=(255, 255, 255))   # wipe "English"
    draw.text((60, 16), "Deutsch", fill=(40, 40, 40))
    assert find_click_point(screen_with(other)) is None


def test_not_answered_with_a_different_flag():
    other = TEMPLATE.copy()
    draw = ImageDraw.Draw(other)
    draw.rectangle((24, 16, 49, 31), fill=(255, 255, 255))     # top half white ...
    draw.rectangle((24, 24, 49, 31), fill=(220, 20, 60))       # ... bottom half red
    assert find_click_point(screen_with(other)) is None


def test_other_screens_are_left_alone():
    assert find_click_point(screen_with(None)) is None
    assert find_click_point(screen_with(None, colour=(30, 30, 30))) is None
    assert find_click_point(screen_with(TEMPLATE.crop((0, 0, 160, 48)))) is None  # no OK button
    assert find_click_point(b"\x89PNG not really") is None
    assert find_click_point(screen_with(None, size=(100, 30))) is None            # smaller than the dialog


def test_agent_presses_ok_before_gemini_sees_the_dialog(tmp_path):
    from test_agent import FakeBrowser, call, make_agent, reply
    from vin_agent.browser import Screen

    dialog = Screen(png=screen_with(TEMPLATE), url="https://login.vinsearch.online/portal/webclient/#/desktop")

    class DialogBrowser(FakeBrowser):
        """The tile click opens the catalog, which shows the language dialog first."""
        def click(self, x, y, button="left", click_count=1):
            self.actions.append(("click", x, y, click_count))
            return dialog if len(self.actions) == 1 else self.screen()

    agent, _, client = make_agent(tmp_path, [
        reply(call("click", x=415, y=616)),
        reply(call("report_part_result", part_name="stop trasero derecho", status="found",
                   code="123", reason="ok")),
    ])
    browser = agent._browser = DialogBrowser()
    agent.run()

    assert browser.actions[1] == ("click", 906, 476, 1)       # OK pressed by the program
    response = client.models.requests[1][-1].parts[0].function_response
    assert "language dialog" in response.response["note"]
    assert response.parts[0].inline_data.data != dialog.png  # Gemini got the screen after OK


def test_agent_leaves_the_dialog_to_gemini_when_switched_off(tmp_path):
    from test_agent import make_agent
    from vin_agent.browser import Screen

    agent, browser, _ = make_agent(tmp_path, [])
    agent._answer_dialogs = False
    dialog = Screen(png=screen_with(TEMPLATE), url="x")
    screen, note = agent._known_dialogs(dialog)
    assert screen is dialog and note is None and browser.actions == []


# --- keyboard layout label next to the VinSearch logo ------------------------------------

from vin_agent.dialogs import KEYBOARD_LABELS, VINSEARCH_LOGO, keyboard_layout  # noqa: E402

LOGO = Image.open(VINSEARCH_LOGO).convert("RGB")
LABEL = {k: Image.open(v).convert("RGB") for k, v in KEYBOARD_LABELS.items()}


def panel_screen(layout: str | None, logo_at=(1655, 16), label=None) -> bytes:
    canvas = Image.new("RGB", (1920, 945), (255, 255, 255))
    canvas.paste(LOGO, logo_at)
    if layout:
        canvas.paste(label or LABEL[layout], (logo_at[0] + 218, logo_at[1] + 20))
    out = io.BytesIO()
    canvas.save(out, format="PNG")
    return out.getvalue()


def test_keyboard_layout_is_read_from_the_label():
    assert keyboard_layout(panel_screen("EN")) == ("EN", (1885, 44))
    assert keyboard_layout(panel_screen("RU")) == ("RU", (1885, 44))
    assert keyboard_layout(panel_screen("RU", logo_at=(1400, 300))) == ("RU", (1400 + 230, 300 + 28))


def test_keyboard_layout_unknown_is_left_alone():
    assert keyboard_layout(panel_screen(None)) is None                 # no label: blank
    assert keyboard_layout(screen_with(None)) is None                  # no VinSearch panel
    half = Image.blend(LABEL["EN"], LABEL["RU"], 0.5)                  # neither clearly
    assert keyboard_layout(panel_screen("EN", label=half)) is None
    assert keyboard_layout(b"not a png") is None


class KeyboardBrowser:
    """Shows RU until the label is clicked, then EN."""
    def __init__(self):
        self.actions, self.layout = [], "RU"

    def screen_size(self):
        return 1920, 945

    def screen(self, settle=True):
        from vin_agent.browser import Screen
        return Screen(png=panel_screen(self.layout), url="https://login.vinsearch.online/x")

    def click(self, x, y, button="left", click_count=1):
        self.actions.append(("click", x, y))
        if (x, y) == (1885, 44):
            self.layout = "EN"
        return self.screen()

    def clear_field(self, x, y):
        self.actions.append(("clear", x, y))
        return self.screen()

    def type_text(self, text, press_enter=False):
        self.actions.append(("type", text, self.layout))
        return self.screen()


def test_agent_switches_to_english_before_clearing_the_vin_box(tmp_path):
    from test_agent import call, make_agent, reply

    agent, _, client = make_agent(tmp_path, [
        reply(call("clear_field", x=100, y=200)),
        reply(call("type", text="JN1JBAT32Z0210793")),
        reply(call("report_part_result", part_name="stop trasero derecho", status="found",
                   code="1", reason="ok")),
    ])
    browser = agent._browser = KeyboardBrowser()
    agent.run()

    assert browser.actions == [("click", 1885, 44), ("clear", 192, 189),
                               ("type", "JN1JBAT32Z0210793", "EN")]
    note = client.models.requests[1][-1].parts[0].function_response.response["note"]
    assert "switched to EN" in note


def test_agent_clicks_back_into_the_field_after_switching(tmp_path):
    from test_agent import call, make_agent, reply

    agent, _, _ = make_agent(tmp_path, [
        reply(call("click", x=100, y=200)),
        reply(call("type", text="ABC")),
        reply(call("report_part_result", part_name="stop trasero derecho", status="found",
                   code="1", reason="ok")),
    ])
    browser = agent._browser = KeyboardBrowser()
    agent.run()

    assert browser.actions == [("click", 192, 189), ("click", 1885, 44), ("click", 192, 189),
                               ("type", "ABC", "EN")]


def pressed_dialog() -> Image.Image:
    """The dialog while it closes: OK button drawn pressed (darker face, text 1 px lower)."""
    im = TEMPLATE.copy()
    button = im.crop((160, 10, 234, 40))
    button = Image.eval(button, lambda v: max(0, v - 25))
    im.paste(button, (160, 11))
    return im


def test_waits_while_the_dialog_is_still_closing():
    from vin_agent.browser import Screen
    from vin_agent.dialogs import answer_known_dialogs, dialog_still_open

    closing = Screen(png=screen_with(pressed_dialog()), url="x")
    closed = Screen(png=screen_with(None), url="x")
    assert find_click_point(closing.png) is None                    # no longer the exact dialog ...
    assert dialog_still_open(closing.png, ENGLISH_LANGUAGE_DIALOG, (906, 476))   # ... but still open
    assert not dialog_still_open(closed.png, ENGLISH_LANGUAGE_DIALOG, (906, 476))

    class SlowBrowser:
        def __init__(self):
            self.actions = []
            self.frames = [closing, closed]
        def click(self, x, y, button="left", click_count=1):
            self.actions.append(("click", x, y))
            return self.frames.pop(0)
        def wait(self, seconds):
            self.actions.append(("wait", seconds))
            return self.frames.pop(0)

    browser = SlowBrowser()
    screen, note = answer_known_dialogs(browser, Screen(png=screen_with(TEMPLATE), url="x"))
    assert browser.actions == [("click", 906, 476), ("wait", 1.0)]  # one press, then waited
    assert screen is closed and note


def test_closed_screens_from_real_runs_do_not_count_as_still_open():
    from vin_agent.dialogs import dialog_still_open
    shots = sorted(Path(__file__).resolve().parent.parent.glob("output/*/screenshots/*.png"))[:60]
    for shot in shots:
        assert not dialog_still_open(shot.read_bytes(), ENGLISH_LANGUAGE_DIALOG, (906, 476)), shot


ETKA_SHOTS = Path(__file__).resolve().parent.parent / "output"


def test_etka_fitting_rows_on_real_screens():
    import pytest
    from vin_agent.dialogs import etka_fitting_rows, mark_etka_fitting_rows
    gol = ETKA_SHOTS / "2026-12-12_174151" / "screenshots" / "case05_part1.png"
    a6 = ETKA_SHOTS / "2026-12-12_173018" / "screenshots" / "case01_part1.png"
    if not (gol.exists() and a6.exists()):
        pytest.skip("real ETKA screenshots not on this machine")
    bar_x, right, bands = etka_fitting_rows(gol.read_bytes())
    assert 820 <= bar_x <= 840 and len(bands) == 3
    assert bands[0][0] <= 363 <= bands[0][1]          # 7U7 457 382 BD, the fitting tail light
    assert not any(y0 <= 323 <= y1 for y0, y1 in bands)  # 7U7 457 382 BB, grey
    png, note = mark_etka_fitting_rows(gol.read_bytes())
    assert png != gol.read_bytes() and "RED" in note
    assert etka_fitting_rows(a6.read_bytes()) is None   # only olive bars: nothing to mark
    assert mark_etka_fitting_rows(b"not a png") == (b"not a png", None)
