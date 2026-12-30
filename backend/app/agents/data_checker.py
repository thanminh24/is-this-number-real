"""Finds out whether the data can be trusted."""

from app.core.sources import Sources, load_tool
from app.core.specialist import Specialist


def hire(sources: Sources) -> Specialist:
    return Specialist(
        "data_checker",
        "Checks whether the data can be trusted: load records, row counts,"
        " repeated or missing rows.",
        "You are a data checker. You find out whether rows are missing,"
        " repeated or wrong, by comparing the tables with the load records"
        " and with ordinary weeks. Say how much of the change a fault"
        " explains.",
        load_tool(sources),
    )
