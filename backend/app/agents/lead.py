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
from app.core.sources import Sources, measure_tool, reading_tools
from app.core.specialist import Specialist, ask_tool
from app.core.tools import Tool, ToolError

TEAM = (data_analyst, data_checker, researcher)
LEAD_EXPLAINS = """\
You lead a team that finds out why a company number changed, for a manager.

Work in this order:
1. Call measure_change yourself. When the change is inside the usual range, the
   verdict is normal: submit the report now.
2. Otherwise ask all your specialists in one step, each once:
   - the data checker: are rows missing, repeated or wrong in the two weeks?
     Name each unusual day of the measurement, and ask for its load record.
     When a fault on such a day is proven and explains the change, the verdict
     is data.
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
You lead a team that answers a question with one exact value. You cannot read
data yourself, and a specialist sees nothing but the task you write and the
background below, which ends with the rules from the documents.

Work in this order:
1. Give the data analyst the whole calculation as one task: the question word
   for word, with how to round it. Never split it into steps, never turn its
   words into filters yourself, and never add a rule or a formula of your own.
2. Ask once more only when the finding does not answer the question. Say what
   is missing.
3. Call submit_answer with exactly the value that was reported.
"""
FIND_RULES = """\
Somebody else will answer the question below from the tables. Find the rules,
formulas and definitions in the documents that they need for it. Report each
one completely, with every number, unit and exception. The documents hold no
rows of the tables, so do not look for names or values from the question.

Question: {question}"""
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
    """Give the lead the specialists as tools, never the tables.

    Args:
        orders: How to work on this kind of question.
        background: What every member is told about the company.
        sources: What the specialists may read.
        finish: The tool that ends the work.
        run: Where steps, evidence and tokens are recorded.
    """
    team = tuple(
        ask_tool(person, background, run) for person in hire_team(sources)
    )
    instructions = f"{orders}\n{LEAD_RULES}\n\n{background}"
    return Agent("lead", instructions, team, finish)


def gather_rules(
    question: str, background: str, sources: Sources, run: Run
) -> str:
    """Have the researcher find the rules that a question depends on.

    This happens in code, before the lead starts. A lead that decides for
    itself sometimes skips it, or loses a formula when it retells the rules.

    Returns:
        The background with the rules added, word for word. The background
        alone when there are no documents or nothing was found.
    """
    if not reading_tools(sources):
        return background
    ask = ask_tool(researcher.hire(sources), background, run)
    try:
        rules = ask.run({"task": FIND_RULES.format(question=question)})
    except ToolError:
        return background
    return f"{background}\n\nRules from the documents:\n{rules}"


def explain_change(question: str, sources: Sources, run: Run) -> dict:
    """Find out why a number changed, as a team.

    Args:
        question: What the person wants to know.
        sources: What the agents may read.
        run: Where steps, evidence and tokens are recorded.

    Returns:
        The claims, the verdict, the cause, a summary and a next step.

    Raises:
        AgentError: The agent gave no usable answer.
        ModelError: The model server failed.
    """
    company = describe_company(sources.company, sources.analyst)
    background = f"{RULES_FILE.read_text()}\n\n{company}"
    finish = explanation_tool(run)
    lead = build_lead(LEAD_EXPLAINS, background, sources, finish, run)
    lead = replace(lead, tools=(*measure_tool(sources), *lead.tools))
    return run_agent(lead, question, run)


def answer_question(question: str, sources: Sources, run: Run) -> dict:
    """Answer a question with one exact value, as a team.

    Args:
        question: What the person wants to know.
        sources: What the agents may read.
        run: Where steps, evidence and tokens are recorded.

    Returns:
        The answer and the claims behind it.

    Raises:
        AgentError: The agent gave no usable answer.
        ModelError: The model server failed.
    """
    company = describe_company(sources.company, sources.analyst)
    background = gather_rules(question, company, sources, run)
    finish = answer_tool(run)
    lead = build_lead(LEAD_ANSWERS, background, sources, finish, run)
    return run_agent(lead, question, run)
