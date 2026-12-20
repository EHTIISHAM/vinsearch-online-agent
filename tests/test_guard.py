import pytest

from vin_agent.browser import check_keys


@pytest.mark.parametrize("keys", [["F5"], ["f5"], "F5", ["control", "r"], "control+r", ["Ctrl", "a"],
                                  ["alt", "left"], ["alt", "F4"], ["command", "w"], ["Meta"],
                                  ["shift", "control", "t"]])
def test_browser_shortcuts_are_blocked(keys):
    _, blocked = check_keys(keys)
    assert blocked


@pytest.mark.parametrize("keys, expected", [
    (["Enter"], ["Enter"]),
    (["return"], ["Enter"]),
    (["backspace"], ["Backspace"]),
    (["end"], ["End"]),
    (["Tab"], ["Tab"]),
    (["shift", "tab"], ["Shift", "Tab"]),
    (["a"], ["a"]),
    ("escape", ["Escape"]),
    ("+", ["+"]),
])
def test_plain_keys_are_allowed(keys, expected):
    normalized, blocked = check_keys(keys)
    assert blocked is None
    assert normalized == expected


def test_modifiers_released_before_typing_and_clicking():
    from vin_agent.browser import HorizonBrowser, Screen

    events = []

    class Keyboard:
        def up(self, key): events.append(("up", key))
        def type(self, text, delay=0): events.append(("type", text))
        def press(self, key, delay=0): events.append(("press", key))

    class Mouse:
        def click(self, x, y, **kw): events.append(("click", x, y))

    browser = HorizonBrowser("http://x", "vinsearch")
    browser._page = type("Page", (), {"keyboard": Keyboard(), "mouse": Mouse()})()
    browser.screen = lambda settle=True: Screen(b"", "")

    browser.type_text("abc")
    assert events[:5] == [("up", "Alt"), ("up", "Control"), ("up", "Meta"), ("up", "Shift"), ("type", "abc")]
    events.clear()
    browser.click(5, 6)
    assert events[-1] == ("click", 5, 6) and ("up", "Alt") in events
