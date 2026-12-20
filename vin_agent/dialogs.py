"""Small, known screen states the program handles itself, so Gemini never has to.

1. The catalog language dialog.

Each catalog opens with a small language dialog: a "[flag] English" button and an "OK" button.
When Gemini clicked that OK, its safety check sometimes stopped and asked a person to confirm,
because from a screenshot it cannot tell a language picker from a consent dialog.

This module recognises that one dialog, pixel for pixel, with English already selected. The
agent then presses OK itself before the screenshot goes to Gemini, so Gemini never proposes
that click and there is nothing for its safety check to stop. The check is not skipped: every
action Gemini does propose still goes through it, and a person still answers when it asks.

Anything else does not match and is left to Gemini as before: a different dialog, this dialog
showing another language, or a screen of a different size or scale.

3. ETKA's "fits this VIN" rows. ETKA greys out parts that do not fit the decoded VIN and puts a
yellow bar beside the rows that do. Gemini misreads pale grey as black, so the program finds the
yellow bars (plain pixels) and outlines those rows in red on the screenshot it sends, with a note.

2. The remote keyboard layout. The label next to the VinSearch logo (top right) shows the remote
desktop's keyboard layout, EN or RU, and a click on it switches between the two. On RU a typed
VIN comes out in Cyrillic (abc -> ФИС). Before the agent types, the program reads that label
and, if it says RU, clicks it once and checks that it then says EN.
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from pathlib import Path

from typing import TYPE_CHECKING

from PIL import Image, ImageChops, ImageStat

if TYPE_CHECKING:
    from .browser import HorizonBrowser, Screen

log = logging.getLogger(__name__)

ASSETS_DIR = Path(__file__).resolve().parent / "assets"

INK_ANCHORS = 9          # dark or strongly coloured template pixels used for the quick search
PAPER_ANCHORS = 3        # white template pixels, so dark screen areas are ruled out quickly
ANCHOR_TOLERANCE = 60    # per colour channel (0-255), for the quick search
MAX_MEAN_DIFFERENCE = 10.0  # average per channel (0-255) over the whole template ...
STRONG_DIFFERENCE = 96      # ... and a pixel this far off in any channel counts as different;
MAX_STRONG_PIXELS = 40      # a different flag or language name gives far more than this
MAX_CANDIDATES = 200
# After OK the remote desktop can take a few seconds to close the dialog; meanwhile it still shows
# it (OK button pressed). Where it was, a dialog that is still open differs from the template by
# at most this much, while any screen behind a closed dialog differs far more (mean 11+, 500+ px).
STILL_OPEN_MAX_MEAN = 7.0
STILL_OPEN_MAX_STRONG = 250
CLOSE_CHECKS_S = (1.0, 1.0, 1.5)


@dataclass(frozen=True)
class KnownDialog:
    name: str
    template: Path
    click: tuple[int, int]  # where to click, in pixels inside the template


ENGLISH_LANGUAGE_DIALOG = KnownDialog(
    name="catalog language dialog with English selected",
    template=ASSETS_DIR / "language_dialog_english.png",
    click=(199, 24),  # centre of the OK button
)


class TemplateFinder:
    """Finds a near-exact copy of a small image anywhere in a screenshot (Pillow only).

    A quick pass keeps only the positions where a dozen chosen template pixels have the right
    colour; each survivor is then compared with the whole template.
    """

    def __init__(self, template: Image.Image):
        self.template = template.convert("RGB")
        self.anchors = _pick_anchors(self.template)

    def find(self, screen: Image.Image) -> tuple[int, int] | None:
        """Top-left corner of the best match, or None."""
        screen = screen.convert("RGB")
        w, h = self.template.size
        span_w, span_h = screen.width - w + 1, screen.height - h + 1
        if span_w <= 0 or span_h <= 0:
            return None
        within = [255 if v <= ANCHOR_TOLERANCE else 0 for v in range(256)]
        mask = None
        for ax, ay, colour in self.anchors:
            region = screen.crop((ax, ay, ax + span_w, ay + span_h))
            r, g, b = ImageChops.difference(region, Image.new("RGB", region.size, colour)).split()
            hit = ImageChops.lighter(ImageChops.lighter(r, g), b).point(within)
            mask = hit if mask is None else ImageChops.darker(mask, hit)  # logical AND
            if mask.getbbox() is None:
                return None

        box = mask.getbbox()
        left, top = box[0], box[1]
        part = mask.crop(box)
        candidates = [(left + i % part.width, top + i // part.width)
                      for i, v in enumerate(part.tobytes()) if v]  # mode "L": one byte per pixel
        best: tuple[float, int, int] | None = None
        for x, y in candidates[:MAX_CANDIDATES]:
            crop = screen.crop((x, y, x + w, y + h))
            score = mean_difference(crop, self.template)
            if (score <= MAX_MEAN_DIFFERENCE and strong_differences(crop, self.template) <= MAX_STRONG_PIXELS
                    and (best is None or score < best[0])):
                best = (score, x, y)
        return (best[1], best[2]) if best else None


def mean_difference(a: Image.Image, b: Image.Image) -> float:
    """Average absolute difference per colour channel, 0 (same) to 255."""
    means = ImageStat.Stat(ImageChops.difference(a, b)).mean
    return sum(means) / len(means)


def strong_differences(a: Image.Image, b: Image.Image, level: int = STRONG_DIFFERENCE) -> int:
    """How many pixels differ by more than `level` in at least one colour channel."""
    r, g, b_ = ImageChops.difference(a, b).split()
    worst = ImageChops.lighter(ImageChops.lighter(r, g), b_)
    return sum(worst.histogram()[level + 1:])


def _pick_anchors(template: Image.Image) -> list[tuple[int, int, tuple[int, int, int]]]:
    px = template.load()
    w, h = template.size

    def is_paper(x: int, y: int) -> bool:
        return min(px[x, y]) > 245

    ink, paper = [], []
    for x in range(w):
        for y in range(h):
            c = px[x, y]
            if max(c) < 110 or max(c) - min(c) > 90:
                ink.append((x, y, c))
            elif 2 <= x < w - 2 and 2 <= y < h - 2 and all(
                    is_paper(x + dx, y + dy) for dx in range(-2, 3) for dy in range(-2, 3)):
                paper.append((x, y, c))
    if len(ink) < INK_ANCHORS or len(paper) < PAPER_ANCHORS:
        raise ValueError("template has too little detail to be found reliably")

    def spread(points: list, count: int) -> list:
        return [points[int(i * (len(points) - 1) / (count - 1))] for i in range(count)]

    return spread(ink, INK_ANCHORS) + spread(paper, PAPER_ANCHORS)


_finders: dict[Path, TemplateFinder] = {}


def _finder(template: Path) -> TemplateFinder:
    finder = _finders.get(template)
    if finder is None:
        finder = _finders[template] = TemplateFinder(Image.open(template))
    return finder


def _open(png: bytes) -> Image.Image | None:
    try:
        screen = Image.open(io.BytesIO(png))
        screen.load()
        return screen.convert("RGB")
    except Exception:
        return None


def find_click_point(png: bytes, dialog: KnownDialog = ENGLISH_LANGUAGE_DIALOG) -> tuple[int, int] | None:
    """Where to click to answer `dialog` in this screenshot, or None if it is not on screen.

    The screenshot must be in CSS pixels (the agent's screenshots are), so the point can be
    clicked as it is. A screenshot that cannot be read counts as "not on screen".
    """
    screen = _open(png)
    if screen is None:
        return None
    corner = _finder(dialog.template).find(screen)
    if corner is None:
        return None
    return corner[0] + dialog.click[0], corner[1] + dialog.click[1]


def answer_known_dialogs(browser: "HorizonBrowser", screen: "Screen",
                         attempts: int = 2) -> tuple["Screen", str | None]:
    """If `screen` shows the English language dialog, press its OK.

    Returns the screen to show Gemini (a fresh one after OK) and a note for Gemini, or the
    same screen and None. Tries at most `attempts` times; if the dialog is still there after
    that, Gemini sees it and handles it as before.
    """
    note = None
    for _ in range(attempts):
        point = find_click_point(screen.png)
        if point is None:
            break
        log.info("The %s is on screen: pressing OK at %s (no Gemini step needed).",
                 ENGLISH_LANGUAGE_DIALOG.name, point)
        screen = browser.click(*point)
        note = ("The catalog's language dialog (English already selected) was confirmed with OK "
                "automatically. Carry on from the screen shown. If that dialog still appears, it is "
                "closing: call wait for 2 seconds, do not click it.")
        # Wait until it is really gone, so neither Gemini nor a second press sees a closing dialog.
        for pause in CLOSE_CHECKS_S:
            if not dialog_still_open(screen.png, ENGLISH_LANGUAGE_DIALOG, point):
                break
            log.info("The language dialog is still closing; waiting %.1f s.", pause)
            screen = browser.wait(pause)
    return screen, note


def dialog_still_open(png: bytes, dialog: KnownDialog, point: tuple[int, int]) -> bool:
    """True if the dialog whose OK was pressed at `point` is still shown there (even with
    its OK button pressed), or shown anywhere unchanged."""
    if find_click_point(png, dialog) is not None:
        return True
    screen = _open(png)
    if screen is None:
        return False
    template = _finder(dialog.template).template
    x0, y0 = point[0] - dialog.click[0], point[1] - dialog.click[1]
    if x0 < 0 or y0 < 0 or x0 + template.width > screen.width or y0 + template.height > screen.height:
        return False
    crop = screen.crop((x0, y0, x0 + template.width, y0 + template.height))
    return (mean_difference(crop, template) <= STILL_OPEN_MAX_MEAN
            and strong_differences(crop, template) <= STILL_OPEN_MAX_STRONG)


# --- 2. remote keyboard layout ----------------------------------------------------------

VINSEARCH_LOGO = ASSETS_DIR / "vinsearch_logo.png"
KEYBOARD_LABELS = {"EN": ASSETS_DIR / "keyboard_label_en.png", "RU": ASSETS_DIR / "keyboard_label_ru.png"}
LABEL_OFFSET = (218, 20)       # the label's top-left, from the logo picture's top-left (pixels)
LABEL_MAX_DIFFERENCE = 3.0     # the label must match one state this closely ...
LABEL_MIN_GAP = 5.0            # ... and be clearly further from the other (they differ by ~12)
_labels: dict[str, Image.Image] = {}


def keyboard_layout(png: bytes) -> tuple[str, tuple[int, int]] | None:
    """The layout shown next to the VinSearch logo ("EN" or "RU") and where to click to switch.

    None if the logo is not found or the label is not clearly one of the two.
    """
    screen = _open(png)
    if screen is None:
        return None
    corner = _finder(VINSEARCH_LOGO).find(screen)
    if corner is None:
        return None
    if not _labels:
        _labels.update({k: Image.open(v).convert("RGB") for k, v in KEYBOARD_LABELS.items()})
    w, h = _labels["EN"].size
    x, y = corner[0] + LABEL_OFFSET[0], corner[1] + LABEL_OFFSET[1]
    label = screen.crop((x, y, x + w, y + h))
    scores = sorted((mean_difference(label, image), name) for name, image in _labels.items())
    (best, name), (second, _) = scores[0], scores[1]
    if best > LABEL_MAX_DIFFERENCE or second - best < LABEL_MIN_GAP:
        return None
    return name, (x + w // 2, y + h // 2)


def ensure_english_keyboard(browser: "HorizonBrowser") -> str | None:
    """If the remote keyboard is on RU, switch it to EN. Returns a note for Gemini, or None.

    The click on the label takes the keyboard focus away from the catalog: the caller must click
    back into the field before typing.
    """
    state = keyboard_layout(browser.screen(settle=False).png)
    if state is None or state[0] == "EN":
        return None
    log.info("The remote keyboard is on RU: clicking the EN/RU label at %s to switch to EN.", state[1])
    after = keyboard_layout(browser.click(*state[1]).png)
    if after is None or after[0] != "EN":
        log.warning("The keyboard label did not change to EN after the click (%s).", after)
        return None
    return "The remote keyboard was on RU (Cyrillic); it was switched to EN before typing."


# --- 3. ETKA rows that fit the VIN ---------------------------------------------------------

ETKA_BAR_MIN_HEIGHT = 12          # a row's bar is ~36 px tall; ignore specks
ETKA_LIST_TOP, ETKA_LIST_BOTTOM = 270, 850


def _is_etka_yellow(px: tuple[int, int, int]) -> bool:
    r, g, b = px[:3]
    return r >= 190 and 140 <= g <= 200 and b <= 60


def etka_fitting_rows(png: bytes) -> tuple[int, int, list[tuple[int, int]]] | None:
    """Where ETKA's yellow "fits this VIN" bars are: (bar x, list right edge, [(top, bottom), ...]).

    None if there is no such bar (not an ETKA parts list, or no VIN decoded). A bar is a narrow
    vertical yellow strip (wide yellow areas such as a highlighted car picture do not count).
    """
    screen = _open(png)
    if screen is None:
        return None
    w, h = screen.size
    top, bottom = ETKA_LIST_TOP, min(ETKA_LIST_BOTTOM, h - 1)
    if bottom <= top:
        return None
    px = screen.load()
    best_x, best_count = None, 0
    for x in range(3, min(w - 10, 1700)):
        count = 0
        for y in range(top, bottom, 3):
            if _is_etka_yellow(px[x, y]) and not _is_etka_yellow(px[x - 3, y]) and not _is_etka_yellow(px[x + 9, y]):
                count += 1
        if count > best_count:
            best_x, best_count = x, count
    if best_x is None or best_count * 3 < ETKA_BAR_MIN_HEIGHT:
        return None
    bands, start = [], None
    for y in range(top, bottom + 1):
        yellow = y < bottom and _is_etka_yellow(px[best_x, y])
        if yellow and start is None:
            start = y
        elif not yellow and start is not None:
            if y - start >= ETKA_BAR_MIN_HEIGHT:
                bands.append((start, y - 1))
            start = None
    if not bands:
        return None
    right = min(w - 1, best_x + 800)
    return best_x, right, bands


def mark_etka_fitting_rows(png: bytes) -> tuple[bytes, str | None]:
    """Outline ETKA's fitting rows in red on a copy of the screenshot, and say where they are."""
    found = etka_fitting_rows(png)
    if found is None:
        return png, None
    from PIL import ImageDraw
    bar_x, right, bands = found
    screen = _open(png)
    draw = ImageDraw.Draw(screen)
    for y0, y1 in bands:
        draw.rectangle((bar_x - 2, y0 - 2, right, y1 + 2), outline=(255, 0, 0), width=3)
    out = io.BytesIO()
    screen.save(out, format="PNG")
    h = screen.height
    where = ", ".join(f"{round(y0 * 1000 / h)}-{round(y1 * 1000 / h)}" for y0, y1 in bands)
    note = ("Program check of the ETKA list: the rows outlined in RED have ETKA's yellow 'fits this VIN' "
            f"bar (y {where} on the 0-1000 grid): ETKA matched them to this VIN's equipment. When a part has "
            "several variant rows, report the variant in a red-outlined row; its pale grey siblings do NOT fit "
            "this car, however well their description matches. Scroll if the part's rows are not on screen.")
    return out.getvalue(), note
