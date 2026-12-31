"""The single agent, with the rules read before it starts.

In the team, code makes the researcher read the documents first. The single
agent may skip that. This third system tells how much of the difference comes
from that one step, and how much from the rest of the team.
"""

from dataclasses import replace

from app.agents import researcher, single
from app.core.briefing import describe_company
from app.core.run import Run
from evals.parts import View


def answer_with_rules(view: View, run: Run) -> dict:
    """Gather the rules as the team does, then let one agent do the rest.

    Args:
        view: The question and what may be read.
        run: Where steps, evidence and tokens are recorded.

    Returns:
        The answer and the claims behind it.

    Raises:
        AgentError: The agent gave no usable answer.
        ModelError: The model server failed.
    """
    sources = view.sources
    company = sources.company
    background = describe_company(company, sources.analyst)
    told = researcher.gather_rules(view.question, background, sources, run)
    rules = told.removeprefix(background).strip()
    notes = (*company.notes, rules) if rules else company.notes
    informed = replace(sources, company=replace(company, notes=notes))
    return single.answer_question(view.question, informed, run)
