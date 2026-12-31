"""Lay the days and the parts out over time, as tables of two sides."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import fmean, quantiles

from app.overview.read import DayCount
from app.overview.views import WEEKDAYS

LONGEST_SPANS = (("day", 31), ("week", 182), ("month", 1098), ("quarter", 4392))
MONTHS_IN_QUARTER = 3
SPREAD_STEPS = 20
PERCENT = 100
SPREAD_NAMES = tuple(
    f"{place * PERCENT // SPREAD_STEPS}%" for place in range(SPREAD_STEPS + 1)
)
FEWEST_DAYS = 8
OTHERS = "All others"


@dataclass(frozen=True)
class Grid:
    """A number for each row and each stretch of time.

    Attributes:
        period: How long one column is, such as month.
        columns: The first day of each stretch, oldest first.
        rows: The name of each row and its values. None means no data.
    """

    period: str
    columns: list[date]
    rows: list[tuple[str, list[float | None]]]


def choose_period(first: date, last: date) -> str:
    """Choose a step of time that gives about 10 to 40 steps in all."""
    days = (last - first).days + 1
    for period, longest in LONGEST_SPANS:
        if days <= longest:
            return period
    return "year"


def start_of(day: date, period: str) -> date:
    """Return the first day of the week, month, quarter or year of a day."""
    if period == "day":
        return day
    if period == "week":
        return day - timedelta(days=day.weekday())
    if period == "month":
        return day.replace(day=1)
    if period == "quarter":
        month = day.month - (day.month - 1) % MONTHS_IN_QUARTER
        return day.replace(month=month, day=1)
    return day.replace(month=1, day=1)


def average_over_time(days: list[DayCount], period: str) -> Grid:
    """Return the average day for each weekday in each stretch of time."""
    totals: dict[tuple[int, date], list[float]] = defaultdict(list)
    for item in days:
        start = start_of(item.day, period)
        totals[item.day.weekday(), start].append(item.total)
    columns = sorted({start for _, start in totals})
    present = sorted({weekday for weekday, _ in totals})
    rows = [
        (
            WEEKDAYS[weekday],
            [
                fmean(totals[weekday, start])
                if (weekday, start) in totals
                else None
                for start in columns
            ],
        )
        for weekday in present
    ]
    return Grid(period, columns, rows)


def mix_over_time(
    found: list[tuple[date, str | None, float]], labels: list[str], period: str
) -> Grid:
    """Lay out what each part adds in each stretch of time.

    Args:
        found: The start of a stretch, a part, and its total. The part is
            None for everything outside the named parts.
        labels: The named parts, largest first.
        period: How long one stretch is.

    Returns:
        One row for each named part, and a last one for the others.
    """
    totals = {(label, start): total for start, label, total in found}
    columns = sorted({start for start, _, _ in found})
    names = list(labels)
    if any(label is None for _, label, _ in found):
        names.append(None)
    rows = [
        (name or OTHERS, [totals.get((name, start), 0.0) for start in columns])
        for name in names
    ]
    return Grid(period, columns, rows)


def spread_weekdays(days: list[DayCount]) -> list[tuple[str, list[float]]]:
    """Return how the totals of each weekday spread, from lowest to highest.

    Returns:
        For each weekday with enough days, the values below which 0%, 5%,
        10% and so on up to 100% of its days lie.
    """
    totals: dict[int, list[float]] = defaultdict(list)
    for item in days:
        totals[item.day.weekday()].append(item.total)
    return [
        (name, spread_values(totals[place]))
        for place, name in enumerate(WEEKDAYS)
        if len(totals[place]) >= FEWEST_DAYS
    ]


def spread_values(values: list[float]) -> list[float]:
    """Cut the values into equal shares, and return every edge."""
    edges = quantiles(values, n=SPREAD_STEPS, method="inclusive")
    return [min(values), *edges, max(values)]
