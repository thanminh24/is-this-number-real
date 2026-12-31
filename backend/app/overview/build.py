"""Put the whole overview of one number together."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict

from app.company.company_file import Metric
from app.core.sources import Sources
from app.overview.read import Reader
from app.overview.views import (
    Week,
    average_weekdays,
    find_odd_days,
    judge_weeks,
    spread_days,
)

QUERIES_AT_ONCE = 4
MOST_ODD_WEEKS = 6
MOST_ODD_DAYS = 8


class NoNumberError(LookupError):
    """The company has no number of this name, or none at all."""


def choose_metric(sources: Sources, name: str | None) -> Metric:
    """Return the number with this name, or the first one.

    Raises:
        NoNumberError: There is no such number.
    """
    for metric in sources.company.metrics:
        if name in (None, metric.name):
            return metric
    raise NoNumberError(f"There is no number called {name}.")


def write_week(week: Week) -> dict:
    """Write one week for the page. A usual week has no distance."""
    change = asdict(week.change) if week.change else None
    return {
        "date": week.start,
        "value": week.total,
        "change": change,
        "is_unusual": week.distance > 0,
    }


def build_overview(sources: Sources, name: str | None = None) -> dict:
    """Look at one number of a company from every side.

    Args:
        sources: What may be read.
        name: The number, or None for the first one of the company.

    Returns:
        The size, the weeks, the parts, the weekdays, the spread of the days
        and the quality of the data.

    Raises:
        NoNumberError: There is no such number.
        DatabaseError: The database refused a query or took too long.
    """
    metric = choose_metric(sources, name)
    reader = Reader(sources.analyst, metric)
    with ThreadPoolExecutor(QUERIES_AT_ONCE) as pool:
        whole = pool.submit(reader.read_whole)
        days_read = pool.submit(reader.read_days)
        weeks_read = pool.submit(reader.read_weeks)
        empty = pool.submit(reader.count_empty)
        copies = pool.submit(reader.count_copies)
        parts = list(pool.map(reader.read_parts, metric.groups))
    (rows, total), days = whole.result(), days_read.result()
    weeks = []
    if days:
        weeks = judge_weeks(weeks_read.result(), days[0].day, days[-1].day)
    unusual = sorted(weeks, key=lambda week: week.distance, reverse=True)
    odd_days = find_odd_days(days)
    return {
        "company": sources.company.name,
        "metrics": [item.name for item in sources.company.metrics],
        "metric": metric.name,
        "description": metric.description,
        "rows": rows,
        "total": total,
        "first": days[0].day if days else None,
        "last": days[-1].day if days else None,
        "weeks": [write_week(week) for week in weeks],
        "unusual_weeks": [
            write_week(week)
            for week in unusual[:MOST_ODD_WEEKS]
            if week.distance > 0
        ],
        "parts": [asdict(item) for item in parts if item.largest],
        "weekdays": average_weekdays(days),
        "spread": spread_days(days),
        "quality": {
            "empty": {name: n for name, n in empty.result().items() if n},
            "copies": copies.result(),
            "odd_day_count": len(odd_days),
            "odd_days": [asdict(day) for day in odd_days[-MOST_ODD_DAYS:]],
        },
    }
