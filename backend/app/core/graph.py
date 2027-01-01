"""The agent loop as a LangGraph graph, with the same steps and limits.

    START -> model -> tools -> END      the answer was accepted
               ^        |
               +--------+               the next step
               ^        |
               +- close +               a limit is reached: answer now

The model and the tools are asked through the functions of the plain loop, so
both ways differ only in who decides what comes next.
"""

import operator
from dataclasses import dataclass
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from app.core.loop import (
    CUT_SHORT,
    FINAL_TRIES,
    FINISH_NOW,
    MAX_STEPS,
    MOST_FAILED_STEPS,
    REPEATED,
    Agent,
    AgentError,
    answer_calls,
    ask_once,
    clean_message,
    count_repeats,
    is_failed,
    user_message,
)
from app.core.model_client import ModelReply
from app.core.run import Run, TaskRun

NODES_PER_STEP = 2
MOST_NODES = NODES_PER_STEP * (MAX_STEPS + FINAL_TRIES) + 2


@dataclass(frozen=True)
class Work:
    """What stays the same during the work: who works, and where it counts."""

    agent: Agent
    run: Run | TaskRun


class State(TypedDict):
    """What changes from step to step.

    Attributes:
        messages: The conversation. What a node returns is added to it.
        reply: The last reply of the model.
        steps: The steps taken with every tool on offer.
        failed_steps: The steps in a row in which every call went wrong.
        closing: Why only the finish tool is left, or an empty text.
        final_tries: The steps taken with only the finish tool.
        answer: The accepted answer, or None.
    """

    messages: Annotated[list[dict], operator.add]
    reply: ModelReply | None
    steps: Annotated[int, operator.add]
    failed_steps: int
    closing: str
    final_tries: Annotated[int, operator.add]
    answer: dict | None


def ask_model(state: State, runtime: Runtime[Work]) -> dict:
    """Ask for the next calls."""
    agent, run = runtime.context.agent, runtime.context.run
    tools = () if state["closing"] else agent.tools
    reply = ask_once(agent, state["messages"], run, tools)
    return {"messages": [clean_message(reply)], "reply": reply}


def use_tools(state: State, runtime: Runtime[Work]) -> dict:
    """Run the calls of the last reply, and count the step."""
    agent, run = runtime.context.agent, runtime.context.run
    tools = () if state["closing"] else agent.tools
    results, answer = answer_calls(agent, state["reply"], run, tools)
    failed = is_failed(state["messages"] + results)
    counter = "final_tries" if state["closing"] else "steps"
    return {
        "messages": results,
        "answer": answer,
        "failed_steps": state["failed_steps"] + 1 if failed else 0,
        counter: 1,
    }


def close(state: State, runtime: Runtime[Work]) -> dict:
    """Tell the agent to answer now, and why."""
    agent = runtime.context.agent
    reason = REPEATED if is_going_in_circles(state, agent) else FINISH_NOW
    return {"messages": [user_message(reason, agent)], "closing": reason}


def choose_next(state: State, runtime: Runtime[Work]) -> str:
    """Name the node that comes next."""
    agent, run = runtime.context.agent, runtime.context.run
    if state["answer"] is not None:
        return END
    if state["closing"]:
        return END if state["final_tries"] == FINAL_TRIES else "model"
    must_finish = (
        is_going_in_circles(state, agent)
        or run.share_used >= agent.stops_at
        or state["failed_steps"] == MOST_FAILED_STEPS
        or state["steps"] == MAX_STEPS
    )
    return "close" if must_finish else "model"


def is_going_in_circles(state: State, agent: Agent) -> bool:
    """Say whether the last step repeated a call too often."""
    if not agent.most_repeats or not state["steps"]:
        return False
    return count_repeats(state["messages"]) >= agent.most_repeats


def build_graph() -> StateGraph:
    """Connect the nodes. One graph serves every agent."""
    graph = StateGraph(State, context_schema=Work)
    graph.add_node("model", ask_model)
    graph.add_node("tools", use_tools)
    graph.add_node("close", close)
    graph.add_conditional_edges(START, choose_next, ["model", "close"])
    graph.add_edge("model", "tools")
    graph.add_conditional_edges("tools", choose_next, ["model", "close", END])
    graph.add_edge("close", "model")
    return graph


GRAPH = build_graph().compile()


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
    start = {
        "messages": [
            {"role": "system", "content": agent.instructions},
            {"role": "user", "content": task},
        ],
        "reply": None,
        "steps": 0,
        "failed_steps": 0,
        "closing": "",
        "final_tries": 0,
        "answer": None,
    }
    limit = {"recursion_limit": MOST_NODES}
    end = GRAPH.invoke(start, limit, context=Work(agent, run))
    if end["answer"] is None:
        raise AgentError(f"{agent.name} gave no usable answer")
    if end["closing"] == REPEATED:
        return end["answer"] | {CUT_SHORT: True}
    return end["answer"]
