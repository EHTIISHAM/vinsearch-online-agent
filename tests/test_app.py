"""The pieces the desktop app adds: Stop/Look now, saving settings, the board link."""

import threading
import time

import pytest
from dotenv import dotenv_values

import run_demo
from vin_agent import control
from vin_agent.asana import AsanaError, project_gid_from
from vin_agent.config import load_settings, save_env


@pytest.fixture(autouse=True)
def fresh_control():
    control.reset()
    yield
    control.reset()


def test_sleep_ends_early_on_stop_with_stop_requested():
    threading.Timer(0.2, control.request_stop).start()
    started = time.monotonic()
    with pytest.raises(control.StopRequested):
        control.sleep(30)
    assert time.monotonic() - started < 2


def test_stop_requested_is_handled_like_ctrl_c():
    assert issubclass(control.StopRequested, KeyboardInterrupt)


def test_look_now_ends_a_wakeable_wait_only():
    threading.Timer(0.2, control.wake).start()
    started = time.monotonic()
    control.sleep(30, wakeable=True)
    assert time.monotonic() - started < 2
    control.wake()  # pressed while the agent was working: the next wait still runs in full
    started = time.monotonic()
    control.sleep(0.6, wakeable=True)
    assert time.monotonic() - started >= 0.5


def test_watch_loop_ends_when_stop_is_pressed(monkeypatch, capsys):
    calls = []

    def unreachable(settings):
        calls.append(1)
        raise AsanaError("no network")

    monkeypatch.setattr(run_demo, "asana_setup", unreachable)
    finished = []
    worker = threading.Thread(target=lambda: finished.append(run_demo.cmd_watch(load_settings(), 60)))
    worker.start()
    time.sleep(0.3)
    assert control.status().startswith("Asana not reachable · next look at")
    control.request_stop()
    worker.join(timeout=3)
    assert finished == [0] and calls == [1]
    assert "Stopped." in capsys.readouterr().out


def test_save_env_replaces_values_and_keeps_everything_else(tmp_path):
    env = tmp_path / ".env"
    env.write_text("# Gemini key\nGEMINI_API_KEY=old\nOTHER=keep me\n# ASANA_TOKEN=commented\n"
                   "ASANA_TOKEN=\nGEMINI_API_KEY=duplicate\n", encoding="utf-8")
    save_env({"GEMINI_API_KEY": "new-key", "ASANA_TOKEN": "2/123:abc", "ASANA_COLUMN_PARTIAL": "+- / Encontrados",
              "ASANA_COLUMN_TODO": "Pendientes #1", "ASANA_COLUMN_FOUND": "it's \"done\""}, env)
    text = env.read_text(encoding="utf-8")
    assert text.startswith("# Gemini key\nGEMINI_API_KEY=new-key\nOTHER=keep me\n# ASANA_TOKEN=commented\n")
    assert not env.read_bytes().startswith(b"\xef\xbb\xbf")
    assert dotenv_values(env) == {
        "GEMINI_API_KEY": "new-key", "OTHER": "keep me", "ASANA_TOKEN": "2/123:abc",
        "ASANA_COLUMN_PARTIAL": "+- / Encontrados", "ASANA_COLUMN_TODO": "Pendientes #1",
        "ASANA_COLUMN_FOUND": "it's \"done\""}


def test_save_env_creates_the_file(tmp_path):
    env = tmp_path / "new" / ".env"
    save_env({"WATCH_MINUTES": "5"}, env)
    assert dotenv_values(env) == {"WATCH_MINUTES": "5"}


@pytest.mark.parametrize("pasted, gid", [
    ("https://app.asana.com/1/1200000000000101/project/1200000000000102/board/1200000000000103",
     "1200000000000102"),
    ("https://app.asana.com/0/1200000000000102/board", "1200000000000102"),
    ("https://app.asana.com/0/1200000000000102/1200000000000105", "1200000000000102"),
    (" 1200000000000102 ", "1200000000000102"),
    ("Varios q3", None),
    ("", None),
])
def test_project_gid_from_a_link_or_number(pasted, gid):
    assert project_gid_from(pasted) == gid
