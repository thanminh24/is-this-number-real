"""One conversation: earlier turns, and who answers the next message."""

import json
from pathlib import Path

from app.agents import front_desk, lead, single
from app.core.run import Run
from app.core.sources import Sources

EXPLAINERS = {"single": single.explain_change, "team": lead.explain_change}
REMEMBERED_TURNS = 4
QUERY_TOOLS = ("query_data", "check_loads")
NO_QUERIES = "There is no earlier answer with a query in this chat."
QUERIES = "These are the queries behind the last answer from the data."


def read_turns(chats: Path, thread: str) -> list[dict]:
    """Return the saved turns of one chat, oldest first."""
    saved = {
        path.stem: json.loads(path.read_text())
        for path in sorted(chats.glob("*.json"))
    }
    return [
        turn
        for name, turn in saved.items()
        if turn.get("thread", name) == thread
    ]


def write_conversation(turns: list[dict]) -> str:
    """Write the last turns as text for the front desk."""
    lines = []
    for turn in turns[-REMEMBERED_TURNS:]:
        report = turn["report"]
        said = report.get("text") or report.get("summary", "")
        lines.append(f"Person: {turn['question']}\nAnswer: {said}")
    return "\n".join(lines)


def find_queries(turn: dict) -> list[dict]:
    """Prefer the queries that the claims of the answer name."""
    queries = [
        {"number": item["number"], "text": item["request"].get("query", "")}
        for item in turn["trace"]["evidence"]
        if item["tool"] in QUERY_TOOLS
    ]
    claims = turn["report"].get("claims") or []
    cited = {number for claim in claims for number in claim["evidence"]}
    return [item for item in queries if item["number"] in cited] or queries


def show_queries(turns: list[dict]) -> dict:
    """Return the queries of the latest turn that has any."""
    for turn in reversed(turns):
        if queries := find_queries(turn):
            return {"text": QUERIES, "claims": [], "queries": queries}
    return {"text": NO_QUERIES, "claims": []}


def answer_message(
    message: str, system: str, turns: list[dict], sources: Sources, run: Run
) -> dict:
    """Answer one message. Only a why question gets a verdict.

    Args:
        message: What the person wrote.
        system: Who explains a change: "single" or "team".
        turns: The earlier turns of this chat, oldest first.
        sources: What the agents may read.
        run: Where steps and tokens are recorded.

    Returns:
        A report with a verdict, or a reply with only a text.

    Raises:
        AgentError: An agent gave no usable answer.
        ModelError: The model server failed.
    """
    conversation = write_conversation(turns)
    sorted_message = front_desk.sort_message(
        message, conversation, sources, run
    )
    question, kind = sorted_message["question"], sorted_message["kind"]
    if kind == front_desk.TALK:
        return {"text": sorted_message["reply"], "claims": []}
    if kind == front_desk.QUERY:
        return show_queries(turns)
    if kind == front_desk.DATA:
        return single.reply(question, sources, run)
    if kind == front_desk.RULES:
        return single.reply_by_rules(question, sources, run)
    return EXPLAINERS[system](question, sources, run)
