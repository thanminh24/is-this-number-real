"""The lead agent of the team.

The lead measures the change itself, then works only from the findings of its
specialists. It cannot read the tables or the documents.
"""

from dataclasses import replace

from app.agents import data_analyst, data_checker, researcher
from app.core.briefing import RULES_FILE, describe_company
from app.core.loop import Agent, run_agent
from app.core.reports import answer_tool, explanation_tool
from app.core.run import Run
from app.core.sources import Sources, measure_tool
from app.core.specialist import Specialist, ask_tool
from app.core.tools import Tool

TEAM = (data_analyst, data_checker, researcher)
LEAD_EXPLAINS = """\
You lead a team that finds out why a company number changed, for a manager.

Work in this order:
1. Call measure_change yourself. When the change is inside the usual range, the
   verdict is normal: submit the report now.
2. Otherwise ask all your specialists in one step, each once:
   - the data checker: are rows missing, repeated or wrong in the two weeks?
   - the researcher: do documents report an event in or just before that week,
     about this part of the company, its stores, suppliers or products?
   - the data analyst: did prices, the number of orders, or one single part
     cause it? Pass on the parts that moved most.
3. Ask one more question only when two findings do not fit together.
4. Call submit_report.

Give each task the exact dates and the part of the company, because a specialist
sees nothing else. Never ask for the same thing twice.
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


def hire_team(sources: Sources) -> tuple[Specialist, ...]:
    """Leave out a specialist who would have nothing to read."""
    everyone = [member.hire(sources) for member in TEAM]
    return tuple(person for person in everyone if person.tools)


def build_lead(
    orders: str, background: str, sources: Sources, finish: Tool, run: Run
) -> Agent:
    """Give the lead the specialists as tools, never the tables."""
    team = tuple(
        ask_tool(person, background, run) for person in hire_team(sources)
    )
    instructions = f"{orders}\n{LEAD_RULES}\n\n{background}"
    return Agent("lead", instructions, team, finish)


def explain_change(question: str, sources: Sources, run: Run) -> dict:
    company = describe_company(sources.company, sources.analyst)
    background = f"{RULES_FILE.read_text()}\n\n{company}"
    finish = explanation_tool(run)
    lead = build_lead(LEAD_EXPLAINS, background, sources, finish, run)
    lead = replace(lead, tools=(*measure_tool(sources), *lead.tools))
    return run_agent(lead, question, run)


def answer_question(question: str, sources: Sources, run: Run) -> dict:
    background = describe_company(sources.company, sources.analyst)
    finish = answer_tool(run)
    lead = build_lead(LEAD_ANSWERS, background, sources, finish, run)
    return run_agent(lead, question, run)
