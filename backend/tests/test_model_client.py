import json
from pathlib import Path

import httpx
import pytest

from app.core import model_client
from app.core.model_client import (
    ModelClient,
    ModelError,
    Pace,
    parse_arguments,
    parse_reply,
)
from app.settings import (
    NVIDIA_MODEL,
    KEY_NAME,
    SECOND_KEY_NAME,
    NVIDIA_URL,
    ModelSettings,
    load_model_settings,
)

SETTINGS = ModelSettings("https://model.test/v1", "test-model", ("test-key",))
GOOD_BODY = {
    "choices": [
        {
            "message": {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call-1",
                        "type": "function",
                        "function": {
                            "name": "run_sql",
                            "arguments": '{"query": "SELECT 1"}',
                        },
                    }
                ],
            }
        }
    ],
    "usage": {"prompt_tokens": 12, "completion_tokens": 5},
}
RUN_SQL_TOOL = {
    "type": "function",
    "function": {
        "name": "run_sql",
        "description": (
            "Run a read-only SQL query on the table "
            "payments(merchant text, amount_eur numeric, year int)."
        ),
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
}


def client_with(replies: list[httpx.Response]) -> ModelClient:
    waiting = iter(replies)
    transport = httpx.MockTransport(lambda request: next(waiting))
    return ModelClient(SETTINGS, transport=transport, first_wait=0)


def test_reads_tool_calls_and_token_counts() -> None:
    client = client_with([httpx.Response(200, json=GOOD_BODY)])
    reply = client.chat([{"role": "user", "content": "hi"}])
    assert reply.tool_calls[0].arguments == {"query": "SELECT 1"}
    assert (reply.input_tokens, reply.output_tokens) == (12, 5)
    assert reply.text == ""


@pytest.fixture(autouse=True)
def no_pause(
    monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> None:
    if "live" not in request.keywords:
        monkeypatch.setattr(model_client, "REQUESTS_PER_MINUTE", 60_000)


def test_pace_spreads_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    pauses: list[float] = []
    monkeypatch.setattr(model_client.time, "monotonic", lambda: 100.0)
    monkeypatch.setattr(model_client.time, "sleep", pauses.append)
    pace = Pace(per_minute=30)
    for _ in range(3):
        pace.wait()
    assert pauses == [0, 2, 4]


def test_retries_when_the_server_is_busy() -> None:
    replies = [httpx.Response(429), httpx.Response(200, json=GOOD_BODY)]
    reply = client_with(replies).chat([])
    assert reply.tool_calls


def test_a_refused_request_is_tried_again_with_the_other_key() -> None:
    used: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        used.append(request.headers["Authorization"])
        is_first = len(used) == 1
        return httpx.Response(429 if is_first else 200, json=GOOD_BODY)

    settings = ModelSettings("https://model.test/v1", "m", ("one", "two"))
    transport = httpx.MockTransport(answer)
    ModelClient(settings, transport=transport, first_wait=0).chat([])
    assert used == ["Bearer one", "Bearer two"]


def test_stops_at_once_when_the_request_is_refused() -> None:
    replies = [httpx.Response(401), httpx.Response(200, json=GOOD_BODY)]
    with pytest.raises(ModelError, match="401"):
        client_with(replies).chat([])


@pytest.mark.parametrize("text", ["{broken", "[1, 2]"])
def test_bad_arguments_become_none(text: str) -> None:
    assert parse_arguments(text) is None


def test_settings_hide_the_key() -> None:
    assert "test-key" not in repr(SETTINGS)


def test_only_an_nvidia_key_is_accepted(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv(KEY_NAME, raising=False)
    monkeypatch.delenv(SECOND_KEY_NAME, raising=False)
    key_file = tmp_path / "settings"
    key_file.write_text("MODEL_API_KEY=other-service-key\n")
    with pytest.raises(RuntimeError, match=KEY_NAME):
        load_model_settings(key_file)
    key_file.write_text(f'{KEY_NAME}="nvapi-test"\n')
    settings = load_model_settings(key_file)
    assert settings.api_keys == ("nvapi-test",)
    assert settings.base_url == NVIDIA_URL


@pytest.mark.live
@pytest.mark.parametrize(
    "question",
    [
        "What is the total amount per merchant in 2023?",
        "Which merchant had the highest average payment in 2023?",
        "How many payments were above 100 euros?",
        "What share of payments is from 2022?",
        "List all merchants.",
    ],
)
def test_live_model_asks_for_a_query(question: str) -> None:
    client = ModelClient(load_model_settings())
    messages = [
        {"role": "system", "content": "Use the tool to get facts."},
        {"role": "user", "content": question},
    ]
    reply = client.chat(messages, [RUN_SQL_TOOL])
    print(json.dumps([call.arguments for call in reply.tool_calls]))
    assert reply.tool_calls[0].name == "run_sql"
    assert "payments" in reply.tool_calls[0].arguments["query"].lower()


def test_the_model_can_be_chosen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("NVIDIA_MODEL", raising=False)
    key_file = tmp_path / "keys"
    key_file.write_text("NVIDIA_API_KEY=nvapi-test")
    assert load_model_settings(key_file).name == NVIDIA_MODEL
    monkeypatch.setenv("NVIDIA_MODEL", "nvidia/other")
    assert load_model_settings(key_file).name == "nvidia/other"


def test_a_call_that_was_cut_is_not_read_as_an_empty_one() -> None:
    choice = GOOD_BODY["choices"][0] | {"finish_reason": "length"}
    reply = parse_reply(GOOD_BODY | {"choices": [choice]})
    assert reply.tool_calls[0].arguments is None
