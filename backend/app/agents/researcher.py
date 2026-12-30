"""Searches and reads the company's documents."""

from app.core.sources import Sources, reading_tools
from app.core.specialist import Specialist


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
