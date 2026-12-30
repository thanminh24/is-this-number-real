"""The agent loop: ask the model, run its tools, repeat until it finishes."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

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


class AgentError(RuntimeError):
    """The agent stopped without a usable answer."""


@dataclass(frozen=True)
class Agent:
    """Instructions, tools, and the one tool that ends the work."""

    name: str
    instructions: str
    tools: tuple[Tool, ...]
    finish: Tool
    stops_at: float = 0.85


def run_agent(agent: Agent, task: str, run: Run | TaskRun) -> dict:
    """Return the arguments of the first accepted finish call."""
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
    messages.append(user_message(FINISH_NOW, agent))
    for _ in range(FINAL_TRIES):
        answer = take_step(agent, messages, run, ())
        if answer is not None:
            return answer
    raise AgentError(f"{agent.name} gave no usable answer")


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
    """Ask once and run every requested call. Return the final answer."""
    offered = {tool.name: tool for tool in (*tools, agent.finish)}
    schemas = [tool.schema for tool in offered.values()]
    reply = run.ask_model(agent.name, messages, schemas)
    messages.append(clean_message(reply))
    if not reply.tool_calls:
        messages.append(user_message(USE_A_TOOL, agent))
        return None

    def do_call(call: ToolCall) -> tuple[str, dict | None]:
        return run_call(agent, call, offered.get(call.name), run)

    with ThreadPoolExecutor(CALLS_AT_ONCE) as pool:
        results = list(pool.map(do_call, reply.tool_calls))
    answer = None
    for call, (text, given) in zip(reply.tool_calls, results, strict=True):
        messages.append(
            {"role": "tool", "tool_call_id": call.call_id, "content": text}
        )
        if call.name == agent.finish.name and answer is None:
            answer = given
    return answer


def run_call(
    agent: Agent, call: ToolCall, tool: Tool | None, run: Run | TaskRun
) -> tuple[str, dict | None]:
    """Return the text for the model, and the arguments if the call worked."""
    shared = {"call_id": call.call_id, "tool": call.name}
    run.record(agent.name, "called", **shared, arguments=call.arguments)
    try:
        if tool is None:
            raise ToolError(f"There is no tool {call.name} now.")
        arguments = tool.read(call.arguments)
        text = tool.run(arguments)
    except ToolError as error:
        text = f"{ERROR}{error}"
        run.record(agent.name, "failed", **shared, text=text)
        return text, None
    number = None
    if tool.is_source:
        number = run.keep(agent.name, call.name, arguments, text)
        text = f"Evidence {number}\n{text}"
    run.record(agent.name, "got", **shared, evidence=number, text=text)
    return text, arguments


def user_message(text: str, agent: Agent) -> dict:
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
    text = raw["function"]["arguments"] if call.arguments else "{}"
    return {
        "id": call.call_id,
        "type": "function",
        "function": {"name": call.name, "arguments": text},
    }
