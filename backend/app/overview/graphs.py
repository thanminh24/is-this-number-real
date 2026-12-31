"""Decide which graphs make sense for a data set, and collect their data."""

from dataclasses import dataclass
from math import isclose

from app.overview.grids import (
    Grid,
    average_over_time,
    choose_period,
    mix_over_time,
    spread_weekdays,
)
from app.overview.read import DayCount, Parts, Reader
from app.overview.views import average_weekdays, spread_days

PARTS_IN_MIX = 5
FEWEST = 2
FEWEST_PERIODS = 3
FEWEST_DAYS_TO_COUNT = 20
CLOSE_ENOUGH = 1e-6


@dataclass(frozen=True)
class Found:
    """What was already read about one number.

    Attributes:
        total: What the whole table adds up to.
        days: Each day with rows, oldest first.
        parts: The largest parts of each kind.
    """

    total: float
    days: list[DayCount]
    parts: list[Parts]


def adds_up(parts: Parts, total: float) -> bool:
    """Say whether the parts are shares of one whole.

    Sales of all shops add up to the sales of the company. Averages do not,
    and neither do counts of customers who visit several shops.
    """
    is_same = isclose(parts.every, total, rel_tol=CLOSE_ENOUGH)
    return is_same and total > 0 and parts.lowest >= 0


def write_parts(parts: Parts, total: float) -> dict:
    """Write one kind of part. Only shares of a whole get the total."""
    return {
        "shape": "parts",
        "column": parts.column,
        "count": parts.count,
        "rows": parts.largest,
        "total": total if adds_up(parts, total) else None,
    }


def write_grid(shape: str, grid: Grid, column: str | None = None) -> dict:
    """Write a table over time for the page."""
    return {
        "shape": shape,
        "column": column,
        "period": grid.period,
        "columns": grid.columns,
        "rows": grid.rows,
    }


def read_mix(reader: Reader, parts: Parts, days: list[DayCount]) -> Grid:
    """Read what the largest parts add in each stretch of time."""
    period = choose_period(days[0].day, days[-1].day)
    labels = [label for label, _ in parts.largest[:PARTS_IN_MIX]]
    found = reader.read_mix(parts.column, labels, period)
    return mix_over_time(found, labels, period)


def choose_mix(found: Found) -> Parts | None:
    """Choose the kind whose largest parts cover most of the whole."""
    whole = [
        parts
        for parts in found.parts
        if parts.count >= FEWEST and adds_up(parts, found.total)
    ]
    return max(whole, key=cover, default=None)


def cover(parts: Parts) -> float:
    """Return what the parts that a mix shows add up to."""
    return sum(value for _, value in parts.largest[:PARTS_IN_MIX])


def draw_mix(reader: Reader, found: Found) -> list[dict]:
    """Show how the shares change, when there are shares and enough time."""
    parts = choose_mix(found)
    if parts is None or not found.days:
        return []
    grid = read_mix(reader, parts, found.days)
    if len(grid.columns) < FEWEST_PERIODS:
        return []
    return [write_grid("mix", grid, parts.column)]


def draw_calendar(days: list[DayCount]) -> list[dict]:
    """Show the weekdays over time, when both sides have enough to compare."""
    period = choose_period(days[0].day, days[-1].day)
    if period == "day":
        return []
    grid = average_over_time(days, period)
    if len(grid.columns) < FEWEST_PERIODS or len(grid.rows) < FEWEST:
        return []
    return [write_grid("calendar", grid)]


def draw_weekdays(days: list[DayCount]) -> list[dict]:
    """Show the spread of each weekday, or only averages for a few days."""
    spread = spread_weekdays(days)
    if len(spread) >= FEWEST:
        return [{"shape": "spread", "rows": spread}]
    averages = average_weekdays(days)
    if len(averages) >= FEWEST:
        return [{"shape": "weekdays", "rows": averages}]
    return []


def draw_steps(days: list[DayCount]) -> list[dict]:
    """Count the days by their total, when there are enough of them."""
    steps = spread_days(days)
    if len(days) < FEWEST_DAYS_TO_COUNT or not steps:
        return []
    return [{"shape": "steps", "rows": steps}]


def draw_graphs(reader: Reader, found: Found) -> list[dict]:
    """Return every graph that suits the data, in the order of the page."""
    split = [parts for parts in found.parts if parts.count >= FEWEST]
    graphs = [
        *draw_mix(reader, found),
        *(write_parts(parts, found.total) for parts in split),
    ]
    if not found.days:
        return graphs
    return [
        *graphs,
        *draw_calendar(found.days),
        *draw_weekdays(found.days),
        *draw_steps(found.days),
    ]
