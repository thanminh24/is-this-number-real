"""A specialist works for the lead, with tools that only it has."""

from dataclasses import dataclass

from app.core.briefing import SHARED_RULES
from app.core.loop import Agent, AgentError, run_agent
from app.core.reports import findings_tool
from app.core.run import Run
from app.core.tools import Tool, ToolError

SPECIALIST_STOPS_AT = 0.7
SPECIALIST = """\
{role}

You work for a lead who sees only your report, not your tool results. Do the
task you are given and nothing else. Then call report_findings with short,
exact facts: numbers, dates and names. Say what you could not find out.
"""


@dataclass(frozen=True)
class Specialist:
    """One member of the team, and the tools only that member has."""

    name: str
    job: str
    role: str
    tools: tuple[Tool, ...]


def ask_tool(person: Specialist, background: str, run: Run) -> Tool:
    instructions = "\n\n".join(
        (SPECIALIST.format(role=person.role) + SHARED_RULES, background)
    )
    agent = Agent(
        person.name,
        instructions,
        person.tools,
        findings_tool(run),
        SPECIALIST_STOPS_AT,
    )

    def ask(arguments: dict) -> str:
        try:
            return write_findings(run_agent(agent, arguments["task"], run))
        except AgentError as error:
            raise ToolError(str(error)) from None

    task = {"type": "string", "description": "The full task, in plain words"}
    return Tool(f"ask_{person.name}", person.job, {"task": task}, ask)


def write_findings(report: dict) -> str:
    lines = [
        f"- {finding['text']} ({', '.join(finding['evidence'])})"
        for finding in report["findings"]
    ]
    return "\n".join([*lines, f"Not found: {report['not_found']}"])
