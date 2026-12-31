"""One agent with every tool. This is the baseline."""

from app.agents import researcher
from app.core.briefing import RULES_FILE, SHARED_RULES, describe_company
from app.core.loop import Agent, run_agent
from app.core.reports import answer_tool, explanation_tool, reply_tool
from app.core.run import Run
from app.core.sources import Sources, measure_tool, source_tools

NAME = "analyst"
EXPLAIN = """\
You find out why a company number changed, for a manager.

Work in this order:
1. Call measure_change. When the change is inside the usual range, the verdict
   is normal: submit the report.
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
REPLY = """\
You answer a manager's question about their company's data, in a chat.

- Use as few queries as you can. Add up in SQL. One query that groups by day,
  week or shop is better than many small ones.
- Ask for every query you already know you need in the same step.
- Documents may explain what you see. Search them once when that helps.
- A result shows at most 50 rows. When the answer is a list, such as which
  rules or which shops, let one query return every item once, in one cell:
  string_agg(DISTINCT name, ', '). Then write the whole list in the text.
- When the question is loose, choose the most useful reading and say which.
- For an overview, give the period, the size, the total, the biggest parts, and
  anything unusual.
- When the data cannot answer it, say so and say what is missing.
- The person gets this one message and nothing later. When you could not work
  the answer out, say so in the first sentence, then give what you did find.
  Never write what you still have to do.
- Then call submit_reply.
"""


def explain_change(question: str, sources: Sources, run: Run) -> dict:
    """Find out why a number changed, alone.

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
    instructions = "\n\n".join(
        (
            f"{EXPLAIN}\n{SHARED_RULES}",
            RULES_FILE.read_text(),
            describe_company(sources.company, sources.analyst),
        )
    )
    tools = (*measure_tool(sources), *source_tools(sources))
    agent = Agent(NAME, instructions, tools, explanation_tool(run))
    return run_agent(agent, question, run)


def answer_question(question: str, sources: Sources, run: Run) -> dict:
    """Answer a question with one exact value, alone.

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
    instructions = f"{ANSWER}\n{SHARED_RULES}\n\n{company}"
    agent = Agent(NAME, instructions, source_tools(sources), answer_tool(run))
    return run_agent(agent, question, run)


def reply(question: str, sources: Sources, run: Run) -> dict:
    """Answer any question about the data that is not about a cause.

    Args:
        question: What the person wants to know.
        sources: What the agents may read.
        run: Where steps, evidence and tokens are recorded.

    Returns:
        The text, its claims, and the result to draw as a chart.

    Raises:
        AgentError: The agent gave no usable answer.
        ModelError: The model server failed.
    """
    company = describe_company(sources.company, sources.analyst)
    return write_reply(question, company, sources, run)


def reply_by_rules(question: str, sources: Sources, run: Run) -> dict:
    """Answer a question that depends on the company's written rules.

    The researcher reads the documents before the analyst starts. Arguments,
    result and errors are the same as for reply.
    """
    company = describe_company(sources.company, sources.analyst)
    informed = researcher.gather_rules(question, company, sources, run)
    return write_reply(question, informed, sources, run)


def write_reply(
    question: str, background: str, sources: Sources, run: Run
) -> dict:
    """Let the analyst answer in the chat, with what it was told before."""
    instructions = f"{REPLY}\n{SHARED_RULES}\n\n{background}"
    agent = Agent(NAME, instructions, source_tools(sources), reply_tool(run))
    return run_agent(agent, question, run)
