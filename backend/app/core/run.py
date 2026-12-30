"""One run: what it used, what it found and every step it took."""

import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass

from app.core.model_client import ModelClient, ModelReply

DEFAULT_TOKEN_LIMIT = 400_000
Listener = Callable[[dict], None]


@dataclass(frozen=True)
class Evidence:
    """The saved result of one real tool call."""

    number: str
    agent: str
    tool: str
    request: dict
    result: str


def ignore(event: dict) -> None:
    """Listen to nothing."""


class Run:
    """Count tokens and save evidence and steps, for one or many agents.

    Several agents may use one run at the same time.

    Attributes:
        client: The model that answers.
        token_limit: The most tokens all agents together may use.
        listener: Told about each step as it happens.
        evidence: Every tool result, by its number.
        events: Every step, in order.
    """

    def __init__(
        self,
        client: ModelClient,
        token_limit: int = DEFAULT_TOKEN_LIMIT,
        listener: Listener = ignore,
    ) -> None:
        """Start the clock with nothing used."""
        self.client = client
        self.token_limit = token_limit
        self.listener = listener
        self.input_tokens = 0
        self.output_tokens = 0
        self.evidence: dict[str, Evidence] = {}
        self.events: list[dict] = []
        self._started = time.monotonic()
        self._lock = threading.Lock()

    @property
    def share_used(self) -> float:
        """The part of the token limit that is gone, from 0 up."""
        return (self.input_tokens + self.output_tokens) / self.token_limit

    def ask_model(
        self, agent: str, messages: list[dict], tools: list[dict]
    ) -> ModelReply:
        """Ask the model once, and count the tokens.

        Args:
            agent: The name of the agent that asks.
            messages: Its conversation so far.
            tools: The descriptions of the tools it may call.

        Raises:
            ModelError: The model server failed.
        """
        reply = self.client.chat(messages, tools)
        with self._lock:
            self.input_tokens += reply.input_tokens
            self.output_tokens += reply.output_tokens
        if reply.text.strip():
            self.record(agent, "said", text=reply.text.strip())
        return reply

    def keep(self, agent: str, tool: str, request: dict, result: str) -> str:
        """Save a tool result and return its evidence number."""
        with self._lock:
            number = f"E{len(self.evidence) + 1}"
            self.evidence[number] = Evidence(
                number, agent, tool, request, result
            )
        return number

    def record(self, agent: str, kind: str, **details: object) -> None:
        """Save one step and tell the listener.

        Args:
            agent: The name of the agent that took the step.
            kind: "said", "called", "got" or "failed".
            **details: What belongs to this kind of step.
        """
        with self._lock:
            seconds = round(time.monotonic() - self._started, 1)
            event = {"seconds": seconds, "agent": agent, "kind": kind}
            event |= details
            self.events.append(event)
        self.listener(event)

    def summary(self) -> dict:
        """Return everything needed to replay the run without a model."""
        return {
            "model": self.client.model_name,
            "seconds": round(time.monotonic() - self._started, 1),
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "token_limit": self.token_limit,
            "events": self.events,
            "evidence": [asdict(item) for item in self.evidence.values()],
        }


class TaskRun:
    """One specialist's part of a run. It holds only its own evidence."""

    def __init__(self, run: Run) -> None:
        """Share the clock and the tokens of the whole run."""
        self.run = run
        self.evidence: dict[str, Evidence] = {}
        self.ask_model = run.ask_model
        self.record = run.record

    @property
    def share_used(self) -> float:
        """The part of the shared token limit that is gone."""
        return self.run.share_used

    def keep(self, agent: str, tool: str, request: dict, result: str) -> str:
        """Save a tool result in the whole run and in this part of it."""
        number = self.run.keep(agent, tool, request, result)
        self.evidence[number] = self.run.evidence[number]
        return number
