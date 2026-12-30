"""A stand-in for the model server that replays fixed tool calls."""

import json

from capstone.model_client import ModelReply, ToolCall

TOKENS_PER_REPLY = 100


def reply_with(*calls: tuple[str, dict], text: str = "") -> ModelReply:
    tool_calls = tuple(
        ToolCall(f"call-{number}", name, arguments)
        for number, (name, arguments) in enumerate(calls)
    )
    raw = [
        {"function": {"name": name, "arguments": json.dumps(arguments)}}
        for name, arguments in calls
    ]
    return ModelReply(text, tool_calls, {"tool_calls": raw}, 90, 10)


class ScriptedModel:
    model_name = "scripted"

    def __init__(self, *replies: ModelReply) -> None:
        self.replies = list(replies)
        self.requests: list[tuple[list[dict], list[str]]] = []

    def chat(self, messages: list[dict], tools: list[dict]) -> ModelReply:
        names = [tool["function"]["name"] for tool in tools]
        self.requests.append((list(messages), names))
        return self.replies.pop(0)
