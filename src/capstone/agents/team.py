"""A lead agent and three specialists, each with its own access."""

from dataclasses import dataclass

from capstone.agents.briefing import (
    RULES_FILE,
    SHARED_RULES,
    describe_company,
)
from capstone.agents.loop import Agent, AgentError, run_agent
from capstone.agents.reports import (
    answer_tool,
    explanation_tool,
    findings_tool,
)
from capstone.agents.run import Run
from capstone.agents.sources import (
    Sources,
    load_tool,
    query_tool,
    reading_tools,
)
from capstone.agents.tools import Tool, ToolError

SPECIALIST_STOPS_AT = 0.7
SPECIALIST = """\
{role}

You work for a lead who sees only your report, not your tool results. Do the
task you are given and nothing else. Then call report_findings with short,
exact facts: numbers, dates and names. Say what you could not find out.
"""
LEAD_EXPLAINS = """\
You lead a team that finds out why a company number changed, for a manager.

You cannot read data yourself. Give each specialist a clear, complete task with
the exact dates and the part of the company, because they see nothing else. Ask
several at the same time when their tasks do not depend on each other. Ask again
when a finding is missing or two findings do not fit together. Then call
submit_report.
"""
LEAD_ANSWERS = """\
You lead a team that answers a question with one exact value.

You cannot read data yourself. Give each specialist a clear, complete task,
because they see nothing else. Ask the researcher first when a term needs a
definition, and pass the definition on. Then call submit_answer.
"""
LEAD_RULES = """\
- Use only facts from the specialists. Never guess a number.
- Name the evidence numbers they give, such as E3, in your claims."""


@dataclass(frozen=True)
class Specialist:
    """One member of the team, and the tools only that member has."""

    name: str
    job: str
    role: str
    tools: tuple[Tool, ...]


def hire(sources: Sources) -> tuple[Specialist, ...]:
    """Leave out a specialist who would have nothing to read."""
    analyst = Specialist(
        "data_analyst",
        "Measures numbers in the company's tables with SQL.",
        "You are a data analyst. You measure numbers with SQL.",
        (query_tool(sources),),
    )
    checker = Specialist(
        "data_checker",
        "Checks whether the data can be trusted: load records, row counts,"
        " repeated or missing rows.",
        "You are a data checker. You find out whether rows are missing,"
        " repeated or wrong, by comparing the tables with the load records"
        " and with ordinary weeks. Say how much of the change a fault"
        " explains.",
        load_tool(sources),
    )
    researcher = Specialist(
        "researcher",
        "Searches and reads the company's documents.",
        "You are a researcher. You search and read company documents. Report"
        " what they say, their dates, and which part of the company they are"
        " about.",
        reading_tools(sources),
    )
    return tuple(
        person for person in (analyst, checker, researcher) if person.tools
    )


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


def build_lead(
    orders: str, background: str, sources: Sources, finish: Tool, run: Run
) -> Agent:
    """Give the lead only the specialists as tools, never the data."""
    team = tuple(ask_tool(person, background, run) for person in hire(sources))
    instructions = f"{orders}\n{LEAD_RULES}\n\n{background}"
    return Agent("lead", instructions, team, finish)


def explain_change(question: str, sources: Sources, run: Run) -> dict:
    company = describe_company(sources.company, sources.analyst)
    background = f"{RULES_FILE.read_text()}\n\n{company}"
    finish = explanation_tool(run)
    lead = build_lead(LEAD_EXPLAINS, background, sources, finish, run)
    return run_agent(lead, question, run)


def answer_question(question: str, sources: Sources, run: Run) -> dict:
    background = describe_company(sources.company, sources.analyst)
    finish = answer_tool(run)
    lead = build_lead(LEAD_ANSWERS, background, sources, finish, run)
    return run_agent(lead, question, run)
