"""The agent loop: ask the model, run its tools, repeat until it finishes."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from app.core.orders import cut_cells
from app.core.run import Run, TaskRun
from app.core.tools import Tool, ToolError
from app.core.model_client import ModelReply, ToolCall

MAX_STEPS = 24
FINAL_TRIES = 3
MOST_FAILED_STEPS = 4
CALLS_AT_ONCE = 4
ERROR = "Error: "
USE_A_TOOL = "Call a tool. When you have the answer, call {finish}."
FINISH_NOW = (
    "The limit is reached. Call {finish} now, using only what you have."
)
CUT_SHORT = "cut_short"
REPEATED = (
    "You keep making the same call. Call {finish} now, using only what you"
    " have. Say what you could not find out."
)


class AgentError(RuntimeError):
    """The agent stopped without a usable answer."""


@dataclass(frozen=True)
class Agent:
    """Instructions, tools, and the one tool that ends the work.

    Attributes:
        name: The name shown in the steps.
        instructions: The system message.
        tools: What it may call before it finishes.
        finish: The tool whose accepted arguments are the answer.
        stops_at: The share of the token limit at which it must finish.
        most_repeats: How often it may make the same call before it must
            finish, or None for no limit. Its answer then says cut_short.
    """

    name: str
    instructions: str
    tools: tuple[Tool, ...]
    finish: Tool
    stops_at: float = 0.85
    most_repeats: int | None = None


def run_agent(agent: Agent, task: str, run: Run | TaskRun) -> dict:
    """Let an agent work until it gives an accepted answer.

    Args:
        agent: Who works.
        task: The first user message.
        run: Where steps, evidence and tokens are recorded.

    Returns:
        The arguments of the first accepted finish call.

    Raises:
        AgentError: The agent gave no usable answer, even when told to finish.
        ModelError: The model server failed.
    """
    messages = [
        {"role": "system", "content": agent.instructions},
        {"role": "user", "content": task},
    ]
    failed_steps = 0
    for _ in range(MAX_STEPS):
        if run.share_used >= agent.stops_at:
            break
        if failed_steps == MOST_FAILED_STEPS:
            break
        answer = take_step(agent, messages, run, agent.tools)
        if answer is not None:
            return answer
        failed_steps = failed_steps + 1 if is_failed(messages) else 0
        if agent.most_repeats and count_repeats(messages) >= agent.most_repeats:
            return finish(agent, messages, run, REPEATED) | {CUT_SHORT: True}
    return finish(agent, messages, run, FINISH_NOW)


def finish(
    agent: Agent, messages: list[dict], run: Run | TaskRun, reason: str
) -> dict:
    """Ask for the answer, with no other tool left.

    Raises:
        AgentError: The agent gave no usable answer.
    """
    messages.append(user_message(reason, agent))
    for _ in range(FINAL_TRIES):
        answer = take_step(agent, messages, run, ())
        if answer is not None:
            return answer
    raise AgentError(f"{agent.name} gave no usable answer")


def count_repeats(messages: list[dict]) -> int:
    """Return how often a call of the last step was made in the whole work."""
    steps = [
        [
            (call["function"]["name"], call["function"]["arguments"])
            for call in message.get("tool_calls", ())
        ]
        for message in messages
        if message["role"] == "assistant"
    ]
    made = Counter(call for step in steps for call in step)
    return max((made[call] for call in steps[-1]), default=0)


def is_failed(messages: list[dict]) -> bool:
    """Say whether every call of the last step went wrong."""
    last_call = max(
        place
        for place, message in enumerate(messages)
        if message["role"] == "assistant"
    )
    results = messages[last_call + 1 :]
    return all(
        result["role"] == "user" or result["content"].startswith(ERROR)
        for result in results
    )


def take_step(
    agent: Agent,
    messages: list[dict],
    run: Run | TaskRun,
    tools: tuple[Tool, ...],
) -> dict | None:
    """Ask the model once and run every call it requests.

    Args:
        agent: Who works.
        messages: The conversation. The reply and the results are added to it.
        run: Where steps, evidence and tokens are recorded.
        tools: The tools offered now, besides the one that finishes.

    Returns:
        The answer when the finish call was accepted, or None.
    """
    reply = ask_once(agent, messages, run, tools)
    messages.append(clean_message(reply))
    results, answer = answer_calls(agent, reply, run, tools)
    messages.extend(results)
    return answer


def ask_once(
    agent: Agent,
    messages: list[dict],
    run: Run | TaskRun,
    tools: tuple[Tool, ...],
) -> ModelReply:
    """Ask the model, and offer these tools and the one that finishes."""
    schemas = [tool.schema for tool in (*tools, agent.finish)]
    return run.ask_model(agent.name, messages, schemas)


def answer_calls(
    agent: Agent, reply: ModelReply, run: Run | TaskRun, tools: tuple[Tool, ...]
) -> tuple[list[dict], dict | None]:
    """Run every call of a reply, several at the same time.

    Args:
        agent: Who called.
        reply: What the model sent.
        run: Where steps and evidence are recorded.
        tools: The tools that were offered, besides the one that finishes.

    Returns:
        The messages for the model, and the answer if one was accepted.
    """
    if not reply.tool_calls:
        return [user_message(USE_A_TOOL, agent)], None
    offered = {tool.name: tool for tool in (*tools, agent.finish)}

    def do_call(call: ToolCall) -> tuple[str, dict | None]:
        return run_call(agent, call, offered.get(call.name), run)

    with ThreadPoolExecutor(CALLS_AT_ONCE) as pool:
        results = list(pool.map(do_call, reply.tool_calls))
    messages = []
    answer = None
    for call, (text, given) in zip(reply.tool_calls, results, strict=True):
        messages.append(
            {"role": "tool", "tool_call_id": call.call_id, "content": text}
        )
        if call.name == agent.finish.name and answer is None:
            answer = given
    return messages, answer


def run_call(
    agent: Agent, call: ToolCall, tool: Tool | None, run: Run | TaskRun
) -> tuple[str, dict | None]:
    """Run one call and record what happened.

    Args:
        agent: Who called.
        call: What the model sent.
        tool: The tool of that name, or None when it is not offered.
        run: Where the step and the evidence are recorded.

    Returns:
        The text for the model, and the arguments if the call worked.
    """
    shared = {"call_id": call.call_id, "tool": call.name}
    run.record(agent.name, "called", **shared, arguments=call.arguments)
    try:
        if tool is None:
            raise ToolError(f"There is no tool {call.name} now.")
        arguments = tool.read(call.arguments)
        text = cut_cells(tool.run(arguments))
    except ToolError as error:
        text = f"{ERROR}{cut_cells(str(error))}"
        run.record(agent.name, "failed", **shared, text=text)
        return text, None
    number = None
    if tool.is_source:
        number = run.keep(agent.name, call.name, arguments, text)
        text = f"Evidence {number}\n{text}"
    run.record(agent.name, "got", **shared, evidence=number, text=text)
    return text, arguments


def user_message(text: str, agent: Agent) -> dict:
    """Write a message to the agent that names its finish tool."""
    return {"role": "user", "content": text.format(finish=agent.finish.name)}


def clean_message(reply: ModelReply) -> dict:
    """Send back only standard fields, and never broken JSON."""
    message = {"role": "assistant", "content": reply.text}
    if not reply.tool_calls:
        return message
    pairs = zip(reply.tool_calls, reply.message["tool_calls"], strict=True)
    message["tool_calls"] = [clean_call(call, raw) for call, raw in pairs]
    return message


def clean_call(call: ToolCall, raw: dict) -> dict:
    """Repeat a call in standard form, without broken arguments."""
    text = raw["function"]["arguments"] if call.arguments else "{}"
    return {
        "id": call.call_id,
        "type": "function",
        "function": {"name": call.name, "arguments": text},
    }
