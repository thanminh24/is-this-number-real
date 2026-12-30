"""One agent with every tool. This is the baseline."""

from capstone.agents.briefing import (
    RULES_FILE,
    SHARED_RULES,
    describe_company,
)
from capstone.agents.loop import Agent, run_agent
from capstone.agents.reports import answer_tool, explanation_tool
from capstone.agents.run import Run
from capstone.agents.sources import Sources, source_tools

NAME = "analyst"
EXPLAIN = """\
You find out why a company number changed, for a manager.

Work in this order:
1. Measure the change and the usual range of earlier weekly changes.
2. Check whether the data can be trusted: load records, row counts, repeats.
3. Find which part of the company the change comes from.
4. Look for documents that explain it, and read them.
5. Call submit_report.
"""
ANSWER = """\
You answer a question about a company's data with one exact value.

Read the documents that define the terms before you calculate. Then call
submit_answer.
"""


def explain_change(question: str, sources: Sources, run: Run) -> dict:
    instructions = "\n\n".join(
        (
            f"{EXPLAIN}\n{SHARED_RULES}",
            RULES_FILE.read_text(),
            describe_company(sources.company, sources.analyst),
        )
    )
    tools = source_tools(sources)
    agent = Agent(NAME, instructions, tools, explanation_tool(run))
    return run_agent(agent, question, run)


def answer_question(question: str, sources: Sources, run: Run) -> dict:
    company = describe_company(sources.company, sources.analyst)
    instructions = f"{ANSWER}\n{SHARED_RULES}\n\n{company}"
    agent = Agent(NAME, instructions, source_tools(sources), answer_tool(run))
    return run_agent(agent, question, run)
