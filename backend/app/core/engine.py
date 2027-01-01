"""Choose what runs the agents: the plain loop or LangGraph."""

import os

from app.core import graph, loop
from app.core.loop import Agent
from app.core.run import Run, TaskRun

ENGINE_CHOICE = "AGENT_ENGINE"
PLAIN = "loop"
ENGINES = {PLAIN: loop.run_agent, "langgraph": graph.run_agent}


def read_engine() -> str:
    """Return the name of the chosen engine, or the plain loop.

    Raises:
        ValueError: There is no engine of that name.
    """
    name = os.environ.get(ENGINE_CHOICE) or PLAIN
    if name not in ENGINES:
        raise ValueError(f"{ENGINE_CHOICE} must be one of {', '.join(ENGINES)}")
    return name


def run_agent(agent: Agent, task: str, run: Run | TaskRun) -> dict:
    """Let an agent work on the chosen engine until it gives an answer.

    Args:
        agent: Who works.
        task: The first user message.
        run: Where steps, evidence and tokens are recorded.

    Raises:
        AgentError: The agent gave no usable answer, even when told to finish.
        ModelError: The model server failed.
    """
    return ENGINES[read_engine()](agent, task, run)
