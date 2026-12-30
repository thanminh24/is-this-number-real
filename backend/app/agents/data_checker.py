"""Finds out whether the data can be trusted."""

from app.core.sources import Sources, check_tools
from app.core.specialist import Specialist


def hire(sources: Sources) -> Specialist:
    """Give the checker the day check and the load records."""
    return Specialist(
        "data_checker",
        "Checks whether the data can be trusted: load records, row counts,"
        " repeated or missing rows.",
        "You are a data checker. You find out whether rows are missing,"
        " repeated or wrong, by comparing the tables with the load records"
        " and with ordinary weeks. Call check_days first, for the part you"
        " are asked about. A day is suspect when its rows are far from usual,"
        " when it has many copied rows, or when its load record differs or is"
        " missing. Say how much of the change a fault explains.",
        check_tools(sources),
    )
