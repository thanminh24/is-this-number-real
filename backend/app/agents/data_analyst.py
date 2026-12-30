"""Measures numbers in the company's tables."""

from app.core.sources import Sources, query_tool
from app.core.specialist import Specialist


def hire(sources: Sources) -> Specialist:
    """Give the analyst the business tables."""
    return Specialist(
        "data_analyst",
        "Measures numbers in the company's tables with SQL.",
        "You are a data analyst. You measure numbers with SQL.",
        (query_tool(sources),),
    )
