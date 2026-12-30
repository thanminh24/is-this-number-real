"""The agent systems that are compared, by name."""

from collections.abc import Callable
from dataclasses import dataclass

from capstone.agents import single, team
from capstone.agents.run import Run
from capstone.agents.sources import Sources

Answerer = Callable[[str, Sources, Run], dict]


@dataclass(frozen=True)
class AgentSystem:
    explain_change: Answerer
    answer_question: Answerer


AGENT_SYSTEMS = {
    "single": AgentSystem(single.explain_change, single.answer_question),
    "team": AgentSystem(team.explain_change, team.answer_question),
}
