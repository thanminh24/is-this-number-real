"""A specialist works for the lead, with tools that only it has."""

from dataclasses import dataclass

from app.core.briefing import SHARED_RULES
from app.core.engine import run_agent
from app.core.loop import Agent, AgentError
from app.core.reports import findings_tool
from app.core.run import Run, TaskRun
from app.core.tools import Tool, ToolError

SPECIALIST_STOPS_AT = 0.7
MOST_TASKS = 4
SPECIALIST = """\
{role}

You work for a lead who sees only your report, not your tool results. Do the
task you are given and nothing else. Then call report_findings with short,
exact facts: numbers, dates and names. Say what you could not find out.

- To compare two weeks, put both and the difference in one query, and return
  only the ten largest differences.
- Give at most eight findings. Never copy a table into them.
- When you found nothing, give an empty list of findings and say why.
"""
ASKED_ENOUGH = (
    "You have asked this specialist {count} times. Finish with the findings you"
    " have. When they prove no cause, say so."
)
NOTHING_LEFT = (
    "There is no budget left for another task. Finish now with the findings"
    " you have. When they prove no cause, say so."
)


@dataclass(frozen=True)
class Specialist:
    """One member of the team, and the tools only that member has.

    Attributes:
        name: The name shown in the steps.
        job: What the lead reads when it chooses whom to ask.
        role: What the specialist reads about itself.
        tools: What only this specialist may use.
    """

    name: str
    job: str
    role: str
    tools: tuple[Tool, ...]


def ask_tool(person: Specialist, background: str, run: Run) -> Tool:
    """Build the tool with which the lead gives a task to a specialist.

    Args:
        person: The specialist.
        background: What every member is told about the company.
        run: The whole run, whose token limit everybody shares.
    """
    instructions = "\n\n".join(
        (SPECIALIST.format(role=person.role) + SHARED_RULES, background)
    )

    tasks: list[str] = []

    def ask(arguments: dict) -> str:
        """Start fresh for each task, so old evidence cannot be reused."""
        if run.share_used >= SPECIALIST_STOPS_AT:
            raise ToolError(NOTHING_LEFT)
        if len(tasks) == MOST_TASKS:
            raise ToolError(ASKED_ENOUGH.format(count=MOST_TASKS))
        tasks.append(arguments["task"])
        task_run = TaskRun(run)
        agent = Agent(
            person.name,
            instructions,
            person.tools,
            findings_tool(task_run),
            SPECIALIST_STOPS_AT,
        )
        try:
            report = run_agent(agent, arguments["task"], task_run)
        except AgentError as error:
            raise ToolError(str(error)) from None
        return write_findings(report)

    task = {"type": "string", "description": "The full task, in plain words"}
    return Tool(f"ask_{person.name}", person.job, {"task": task}, ask)


def write_findings(report: dict) -> str:
    """Write a report as short lines, each with its evidence."""
    lines = [
        f"- {finding['text']} ({', '.join(finding['evidence'])})"
        for finding in report["findings"]
    ]
    return "\n".join([*lines, f"Not found: {report['not_found']}"])
