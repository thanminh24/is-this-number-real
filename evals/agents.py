"""The agent systems that are compared, by name."""

from collections.abc import Callable
from dataclasses import dataclass

from capstone.agents import single
from capstone.agents.briefing import Sources
from capstone.agents.run import Run

Answerer = Callable[[str, Sources, Run], dict]


@dataclass(frozen=True)
class AgentSystem:
    explain_change: Answerer
    answer_question: Answerer


AGENT_SYSTEMS = {
    "single": AgentSystem(single.explain_change, single.answer_question),
}
