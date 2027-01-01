"""Check that LangGraph takes the same steps as the plain loop."""

import math

import pytest
from scripted_model import TOKENS_PER_REPLY, ScriptedModel, reply_with

from app.core.engine import ENGINE_CHOICE, ENGINES, read_engine, run_agent
from app.core.loop import MAX_STEPS, MOST_FAILED_STEPS, Agent, AgentError
from app.core.model_client import ModelError, ModelReply
from app.core.run import Run
from app.core.tools import Tool

ECHO = Tool("echo", "Repeat.", {"word": {}}, lambda given: given["word"], True)
DONE = Tool("done", "Finish.", {"answer": {}}, lambda given: "Accepted")
SAME = reply_with(("echo", {"word": "again"}))
FAILED = reply_with(("echo", {}))
TALK = reply_with(text="Let me think.")
END = reply_with(("done", {"answer": "42"}))
WORDS = [reply_with(("echo", {"word": str(n)})) for n in range(MAX_STEPS)]
SCRIPTS = {
    "straight to the answer": [END],
    "a tool, then the answer": [SAME, END],
    "two calls at once": [reply_with(("no_tool", {}), ("echo", {})), END],
    "talk without a call": [TALK, SAME, END],
    "failures in a row": [*[FAILED] * MOST_FAILED_STEPS, END],
    "failures with a success between": [FAILED, SAME, FAILED, WORDS[0], END],
    "going in circles": [SAME, SAME, SAME, END],
    "every step used": [*WORDS, END],
    "circles on the last step": [*WORDS[:-3], SAME, SAME, SAME, END],
    "a late answer": [*WORDS, TALK, TALK, END],
    "no answer at all": [*WORDS, TALK, TALK, TALK],
}


def play(
    name: str, script: list[ModelReply], token_limit: int
) -> tuple[object, list, list]:
    """Return the answer, what the model was sent, and every step."""
    model = ScriptedModel(*script)
    run = Run(model, token_limit)
    agent = Agent("tester", "Work.", (ECHO,), DONE, most_repeats=3)
    try:
        answer = ENGINES[name](agent, "Why?", run)
    except AgentError as error:
        answer = str(error)
    steps = [
        {key: event[key] for key in event if key != "seconds"}
        for event in run.events
    ]
    return answer, model.requests, steps


@pytest.mark.parametrize("script", SCRIPTS.values(), ids=SCRIPTS)
def test_both_engines_take_the_same_steps(script: list[ModelReply]) -> None:
    plain, other = (play(name, script, 1_000_000) for name in ENGINES)
    assert plain == other


@pytest.mark.parametrize("token_limit", [1, 110, 230, 350])
def test_both_engines_stop_at_the_same_share_of_tokens(
    token_limit: int,
) -> None:
    steps_before_the_limit = math.ceil(0.85 * token_limit / TOKENS_PER_REPLY)
    script = [*WORDS[:steps_before_the_limit], END]
    plain, other = (play(name, script, token_limit) for name in ENGINES)
    assert plain == other
    assert plain[1][-1][1] == ["done"]


@pytest.mark.usefixtures("engine")
def test_a_failed_model_server_is_reported_as_such() -> None:
    class BrokenModel:
        def chat(self, messages: list[dict], tools: list[dict]) -> None:
            raise ModelError("down")

    agent = Agent("tester", "Work.", (ECHO,), DONE)
    with pytest.raises(ModelError, match="down"):
        run_agent(agent, "Why?", Run(BrokenModel()))


def test_the_plain_loop_runs_unless_another_is_chosen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(ENGINE_CHOICE, raising=False)
    assert read_engine() == "loop"
    monkeypatch.setenv(ENGINE_CHOICE, "magic")
    with pytest.raises(ValueError, match="loop, langgraph"):
        read_engine()
