"""Send chat requests with tools to an OpenAI-style model server."""

import json
import time
from dataclasses import dataclass

import httpx

from capstone.settings import ModelSettings

TIMEOUT_SECONDS = 60
MAX_ATTEMPTS = 6
FIRST_WAIT_SECONDS = 2
MAX_OUTPUT_TOKENS = 1_500
MAX_ERROR_LENGTH = 300
RETRY_STATUS_CODES = (408, 429, 500, 502, 503, 504)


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
    text: str
    tool_calls: tuple[ToolCall, ...]
    message: dict
    input_tokens: int
    output_tokens: int


def parse_arguments(text: str) -> dict | None:
    try:
        arguments = json.loads(text or "{}")
    except json.JSONDecodeError:
        return None
    return arguments if isinstance(arguments, dict) else None


def parse_reply(body: dict) -> ModelReply:
    message = body["choices"][0]["message"]
    usage = body["usage"]
    tool_calls = tuple(
        ToolCall(
            call_id=call["id"],
            name=call["function"]["name"],
            arguments=parse_arguments(call["function"]["arguments"]),
        )
        for call in message.get("tool_calls") or ()
    )
    return ModelReply(
        text=message.get("content") or "",
        tool_calls=tool_calls,
        message=message,
        input_tokens=usage["prompt_tokens"],
        output_tokens=usage["completion_tokens"],
    )


class ModelClient:
    """Keep one connection and retry only when the server is at fault."""

    def __init__(
        self,
        settings: ModelSettings,
        transport: httpx.BaseTransport | None = None,
        first_wait: float = FIRST_WAIT_SECONDS,
    ) -> None:
        self.model_name = settings.name
        self.first_wait = first_wait
        self.http = httpx.Client(
            base_url=settings.base_url,
            headers={"Authorization": f"Bearer {settings.api_key}"},
            timeout=TIMEOUT_SECONDS,
            transport=transport,
        )

    def chat(
        self, messages: list[dict], tools: list[dict] | None = None
    ) -> ModelReply:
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
        problem = ""
        for attempt in range(MAX_ATTEMPTS):
            if attempt:
                time.sleep(self.first_wait * 2 ** (attempt - 1))
            try:
                reply = self.http.post("/chat/completions", json=request)
            except httpx.TransportError as error:
                problem = type(error).__name__
                continue
            if reply.is_success:
                return reply.json()
            problem = f"HTTP {reply.status_code}"
            problem += f": {reply.text[:MAX_ERROR_LENGTH]}"
            if reply.status_code not in RETRY_STATUS_CODES:
                break
        raise ModelError(problem)
