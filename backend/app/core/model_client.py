"""Send chat requests with tools to an OpenAI-style model server."""

import itertools
import json
import threading
import time
from dataclasses import dataclass

import httpx

from app.settings import ModelSettings

TIMEOUT_SECONDS = 60
MAX_ATTEMPTS = 30
FIRST_WAIT_SECONDS = 2
LONGEST_WAIT_SECONDS = 20
REQUESTS_PER_MINUTE = 20
SECONDS_PER_MINUTE = 60
MAX_OUTPUT_TOKENS = 1_500
MAX_ERROR_LENGTH = 300
NO_REPLY = 0
CUT = "length"
RETRY_STATUS_CODES = (NO_REPLY, 408, 429, 500, 502, 503, 504)


class ModelError(RuntimeError):
    """The model server gave no usable reply."""


@dataclass(frozen=True)
class ToolCall:
    """One requested call. Arguments are None when they are not valid JSON."""

    call_id: str
    name: str
    arguments: dict | None


@dataclass(frozen=True)
class ModelReply:
    """One reply of the model.

    Attributes:
        text: What it said beside its calls. Often empty.
        tool_calls: The calls it asks for.
        message: The reply exactly as the server sent it.
        input_tokens: Tokens it read.
        output_tokens: Tokens it wrote.
    """

    text: str
    tool_calls: tuple[ToolCall, ...]
    message: dict
    input_tokens: int
    output_tokens: int


def parse_arguments(text: str) -> dict | None:
    """Read the arguments of a call, or None when they are broken."""
    try:
        arguments = json.loads(text or "{}")
    except json.JSONDecodeError:
        return None
    return arguments if isinstance(arguments, dict) else None


def parse_reply(body: dict) -> ModelReply:
    """Read the reply of the server.

    A reply that hit the length limit has a broken last call, so the arguments
    of that call become None.
    """
    choice = body["choices"][0]
    message = choice["message"]
    usage = body["usage"]
    raw_calls = message.get("tool_calls") or []
    is_cut = choice.get("finish_reason") == CUT
    tool_calls = tuple(
        ToolCall(
            call_id=call["id"],
            name=call["function"]["name"],
            arguments=None
            if is_cut and call is raw_calls[-1]
            else parse_arguments(call["function"]["arguments"]),
        )
        for call in raw_calls
    )
    return ModelReply(
        text=message.get("content") or "",
        tool_calls=tool_calls,
        message=message,
        input_tokens=usage["prompt_tokens"],
        output_tokens=usage["completion_tokens"],
    )


class Pace:
    """Spread requests evenly, because the free service refuses bursts."""

    def __init__(self, per_minute: float) -> None:
        """Allow this many requests in a minute."""
        self._gap = SECONDS_PER_MINUTE / per_minute
        self._next_start = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        """Sleep until the next request may start."""
        with self._lock:
            now = time.monotonic()
            start = max(now, self._next_start)
            self._next_start = start + self._gap
        time.sleep(start - now)


class ModelClient:
    """Take turns with the keys, and retry when the server is at fault."""

    def __init__(
        self,
        settings: ModelSettings,
        transport: httpx.BaseTransport | None = None,
        first_wait: float = FIRST_WAIT_SECONDS,
    ) -> None:
        """Prepare the connection. Nothing is sent yet.

        Args:
            settings: The address, the model and the keys.
            transport: Replaces the network in tests.
            first_wait: Seconds before the first retry. Each next wait doubles.
        """
        self.model_name = settings.name
        self.pace = Pace(REQUESTS_PER_MINUTE * len(settings.api_keys))
        self.first_wait = first_wait
        self.keys = itertools.cycle(settings.api_keys)
        self.http = httpx.Client(
            base_url=settings.base_url,
            timeout=TIMEOUT_SECONDS,
            transport=transport,
        )

    def chat(
        self, messages: list[dict], tools: list[dict] | None = None
    ) -> ModelReply:
        """Send a conversation and return the reply.

        Args:
            messages: The conversation so far.
            tools: The descriptions of the tools the model may call.

        Raises:
            ModelError: The server kept failing, or refused the request.
        """
        request = {
            "model": self.model_name,
            "messages": messages,
            "temperature": 0,
            "max_tokens": MAX_OUTPUT_TOKENS,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        if tools:
            request["tools"] = tools
        return parse_reply(self._post(request))

    def _post(self, request: dict) -> dict:
        """Send a request until it works.

        Be patient: a busy free service can refuse for minutes.

        Raises:
            ModelError: Every try failed, or trying again cannot help.
        """
        wait = self.first_wait
        for _ in range(MAX_ATTEMPTS):
            self.pace.wait()
            body, problem, code = self._send(request)
            if body is not None:
                return body
            if code not in RETRY_STATUS_CODES:
                break
            time.sleep(wait)
            wait = min(wait * 2, LONGEST_WAIT_SECONDS)
        raise ModelError(problem)

    def _send(self, request: dict) -> tuple[dict | None, str, int]:
        """Return the reply, or the problem and its status code."""
        headers = {"Authorization": f"Bearer {next(self.keys)}"}
        try:
            reply = self.http.post(
                "/chat/completions", json=request, headers=headers
            )
        except httpx.TransportError as error:
            return None, type(error).__name__, NO_REPLY
        if reply.is_success:
            return reply.json(), "", reply.status_code
        problem = f"HTTP {reply.status_code}: {reply.text[:MAX_ERROR_LENGTH]}"
        return None, problem, reply.status_code
