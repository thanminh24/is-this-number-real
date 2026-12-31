"""Searches and reads the company's documents."""

from app.core.run import Run
from app.core.sources import Sources, reading_tools
from app.core.specialist import Specialist, ask_tool
from app.core.tools import ToolError

FIND_RULES = """\
Somebody else will answer the question below from the tables. Find the rules,
formulas and definitions in the documents that they need for it. Report each
one completely, with every number, unit and exception. The documents hold no
rows of the tables, so do not look for names or values from the question.

Question: {question}"""


def hire(sources: Sources) -> Specialist:
    """Give the researcher the documents."""
    return Specialist(
        "researcher",
        "Searches and reads the company's documents.",
        "You are a researcher. You search and read company documents. Report"
        " what they say, their dates, and which part of the company they are"
        " about.",
        reading_tools(sources),
    )


def gather_rules(
    question: str, background: str, sources: Sources, run: Run
) -> str:
    """Have the researcher find the rules that a question depends on.

    This happens in code, before another agent starts. An agent that decides
    for itself often skips it, or loses a formula when it retells the rules.

    Args:
        question: What the person wants to know.
        background: What every agent is told about the company.
        sources: What the agents may read.
        run: Where steps, evidence and tokens are recorded.

    Returns:
        The background with the rules added, word for word. The background
        alone when there are no documents or nothing was found.
    """
    if not reading_tools(sources):
        return background
    ask = ask_tool(hire(sources), background, run)
    try:
        rules = ask.run({"task": FIND_RULES.format(question=question)})
    except ToolError:
        return background
    return f"{background}\n\nRules from the documents:\n{rules}"
