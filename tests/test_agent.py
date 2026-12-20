"""The agent loop with a fake model and a fake browser: no API key or Chrome needed."""

from types import SimpleNamespace

from google.genai import types

from vin_agent.agent import CaseAgent, _match_part
from vin_agent.browser import Screen
from vin_agent.cards import Part


class FakeBrowser:
    def __init__(self):
        self.actions = []

    def screen_size(self):
        return 1000, 800

    def screen(self, settle=True):
        return Screen(png=b"\x89PNG fake", url="https://login.vinsearch.online/portal/webclient/#/desktop")

    def click(self, x, y, button="left", click_count=1):
        self.actions.append(("click", x, y, click_count))
        return self.screen()

    def press(self, keys):
        self.actions.append(("press", keys))
        return self.screen()

    def clear_field(self, x, y):
        self.actions.append(("clear", x, y))
        return self.screen()

    def wait(self, seconds):
        self.actions.append(("wait", seconds))
        return self.screen()


def call(name, **args):
    return types.Part(function_call=types.FunctionCall(name=name, args=args))


def reply(*parts):
    return SimpleNamespace(
        candidates=[types.Candidate(content=types.Content(role="model", parts=list(parts)),
                                    finish_reason=types.FinishReason.STOP)],
        usage_metadata=None, prompt_feedback=None)


class FakeModels:
    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []

    def generate_content(self, model, contents, config):
        self.requests.append(list(contents))
        return self.replies.pop(0)


def make_agent(tmp_path, replies, parts=("STOP TRASERO DERECHO",)):
    browser = FakeBrowser()
    client = SimpleNamespace(models=FakeModels(replies))
    agent = CaseAgent(client=client, model="gemini-3.6-flash", browser=browser,
                      system_prompt="rules", task_prompt="task",
                      parts=[Part(p) for p in parts], evidence_dir=tmp_path, case_id=3,
                      max_steps=10, ask_user=lambda prompt: False)
    return agent, browser, client


def test_clicks_blocks_f5_and_stops_after_report(tmp_path):
    agent, browser, client = make_agent(tmp_path, [
        reply(call("click", x=500, y=250)),
        reply(call("press_key", key="F5")),
        reply(call("report_part_result", part_name="stop trasero derecho", status="doubt",
                   code="02062-3K133", alternatives=["020623K272"], reason="two rows fit")),
    ])
    outcome = agent.run()

    assert outcome.stop_reason == "done"
    assert browser.actions == [("click", 500, 200, 1)]      # 0-1000 grid → pixels; F5 never sent
    assert outcome.reports[1]["status"] == "DOUBT"
    assert (tmp_path / "case03_part1.png").exists()
    # The refusal was sent back to the model.
    last_user_turn = client.models.requests[2][-1]
    assert "F-keys are blocked" in last_user_turn.parts[0].function_response.response["error"]


def test_nudges_when_model_stops_early(tmp_path):
    agent, _, client = make_agent(tmp_path, [
        reply(types.Part(text="I am done.")),
        reply(call("report_part_result", part_name="STOP TRASERO DERECHO", status="NOT_FOUND",
                   reason="no rear lamp group")),
    ])
    outcome = agent.run()
    assert outcome.stop_reason == "done"
    nudge = client.models.requests[1][-1].parts[0].text
    assert "no result yet" in nudge


def test_navigation_is_refused(tmp_path):
    agent, browser, client = make_agent(tmp_path, [
        reply(call("navigate", url="https://example.com")),
        reply(call("report_part_result", part_name="STOP TRASERO DERECHO", status="NOT_FOUND",
                   reason="x")),
    ])
    agent.run()
    response = client.models.requests[1][-1].parts[0].function_response.response
    assert "not allowed" in response["error"]
    assert browser.actions == []


def test_lost_screen_stops_the_agent(tmp_path):
    import pytest

    from vin_agent.browser import ScreenUnavailableError

    agent, browser, _ = make_agent(tmp_path, [reply(call("click", x=500, y=250))])

    def broken_click(*args, **kwargs):
        raise ScreenUnavailableError("window minimized")

    browser.click = broken_click
    with pytest.raises(ScreenUnavailableError):
        agent.run()


def test_match_part_names():
    parts = [Part("FAROL LH"), Part("FAROL RH")]
    assert _match_part("farol  rh", parts) == 2
    assert _match_part("FAROL R.H.", parts) == 2
    assert _match_part("something else entirely", parts) is None


def test_step_budget_asks_for_a_report_and_the_agent_reports(tmp_path):
    clicks = [reply(call("click", x=500, y=250)) for _ in range(4)]
    agent, browser, client = make_agent(tmp_path, clicks + [
        reply(call("report_part_result", part_name="stop trasero derecho", status="doubt",
                   code="111", alternatives=["222"], reason="best seen")),
    ])
    agent._wrap_up_after = 3
    outcome = agent.run()

    assert outcome.stop_reason == "done" and outcome.reports[1]["code"] == "111"
    notes = [c.parts[0].function_response.response.get("note", "")
             for c in client.models.requests[-1] if c.role == "user" and c.parts and c.parts[0].function_response]
    assert not any("STEP BUDGET" in n for n in notes[:2])     # steps 1-2: no budget note
    assert all("STEP BUDGET" in n for n in notes[2:4])        # from step 3 on: report now


def _image_turn():
    return types.Content(role="user", parts=[types.Part.from_bytes(data=b"png", mime_type="image/png")])


def _images(contents):
    return sum(1 for c in contents for p in c.parts
               if p.inline_data or (p.function_response and p.function_response.parts))


def test_old_screenshots_are_dropped_in_batches(tmp_path):
    agent, _, _ = make_agent(tmp_path, [])
    agent._contents = []
    counts = []
    for _ in range(10):
        before = [c.model_dump_json() for c in agent._contents]
        agent._contents.append(_image_turn())
        agent._contents.append(types.Content(role="model", parts=[types.Part(text="ok")]))
        agent._prune_screenshots()
        counts.append(_images(agent._contents))
        if counts[-1] != 3:  # between prunes the earlier turns stay exactly as they were (cacheable)
            assert [c.model_dump_json() for c in agent._contents[:len(before)]] == before
    assert counts == [1, 2, 3, 4, 5, 6, 3, 4, 5, 6]
