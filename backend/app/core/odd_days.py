"""Find days with far too few or too many rows, and what they explain."""

import math
import re
from dataclasses import dataclass
from datetime import date, timedelta

from app.company.database import Database
from app.core.changes import ONE_WEEK, Change, Scope, fill

WEEKS_COMPARED = 2
WEEKS_OF_HISTORY = 8
ODD_BELOW, ODD_ABOVE = 0.6, 1.6
SMALLEST_EFFECT = 0.05
ADDS_UP = re.compile(r"\s*(sum|count)\s*\((?!\s*distinct)[^()]*\)\s*", re.I)
WHAT_IF = (
    "Unusual day: {day:%a} {day} has {rows} rows, usually {usual_rows:.0f}."
    " With its usual total, the change would be {repaired:+.1%} instead of"
    " {change:+.1%}. {meaning}"
)
EXPLAINS = "A proven fault on this day alone would explain the change."
EXPLAINS_NOT = "This day alone does not explain the change."

DAYS_QUERY = """
WITH counts AS (
    SELECT series_of_days.one_day::date AS day, count({date}) AS rows,
        CASE WHEN count({date}) > 0 THEN {formula} END AS total
    FROM generate_series(%(oldest)s::date, %(last)s::date, '1 day')
        AS series_of_days (one_day)
    LEFT JOIN {table} ON {date}::date = one_day::date AND {scope}
    GROUP BY 1
)
SELECT shown.day, shown.rows,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY earlier.rows) AS usual_rows,
    coalesce(shown.total, 0)::float AS total,
    percentile_cont(0.5) WITHIN GROUP
        (ORDER BY coalesce(earlier.total, 0)::float) AS usual_total
FROM counts AS shown
JOIN counts AS earlier ON extract(dow FROM earlier.day)
    = extract(dow FROM shown.day) AND earlier.day < %(first)s
WHERE shown.day >= %(first)s
GROUP BY shown.day, shown.rows, shown.total
ORDER BY shown.day
"""


@dataclass(frozen=True)
class Day:
    """What was counted for one day, beside the median of that weekday."""

    date: date
    rows: int
    usual_rows: float
    total: float
    usual_total: float

    @property
    def is_odd(self) -> bool:
        """Whether the day has far fewer or far more rows than usual."""
        low, high = self.usual_rows * ODD_BELOW, self.usual_rows * ODD_ABOVE
        return not low <= self.rows <= high


def read_dates(scope: Scope) -> dict[str, object]:
    """Return the values that the queries about single days share."""
    first = scope.week - ONE_WEEK * (WEEKS_COMPARED - 1)
    end = scope.week + ONE_WEEK
    return {
        "value": scope.value,
        "first": first,
        "oldest": first - ONE_WEEK * WEEKS_OF_HISTORY,
        "last": end - timedelta(days=1),
        "end": end,
    }


def read_days(database: Database, scope: Scope) -> list[Day]:
    """Count the week in question and the week before it, day by day."""
    rows = database.query(fill(DAYS_QUERY, scope), read_dates(scope)).rows
    return [Day(*row) for row in rows]


def weigh_days(days: list[Day], scope: Scope, change: Change) -> list[str]:
    """Say what the change would be if each odd day had been a usual one.

    A fault in one day matters only when it is large enough to explain the
    change. A model that has to work this out often leaves it out.

    Args:
        days: The days of both weeks.
        scope: The number, the part of the company and the week.
        change: The change that was measured, with its usual range.

    Returns:
        One line for each odd day that makes a clear difference. Nothing when
        the days do not add up to a week, as with an average.
    """
    if not ADDS_UP.fullmatch(scope.metric.formula):
        return []
    lines = []
    for day in filter(lambda day: day.is_odd, days):
        repaired = repair(days, day, scope.week)
        if abs(repaired - change.change) < SMALLEST_EFFECT:
            continue
        is_usual = change.low <= repaired <= change.high
        line = WHAT_IF.format(
            day=day.date,
            rows=day.rows,
            usual_rows=day.usual_rows,
            repaired=repaired,
            change=change.change,
            meaning=EXPLAINS if is_usual else EXPLAINS_NOT,
        )
        lines.append(line)
    return lines


def repair(days: list[Day], odd: Day, week: date) -> float:
    """Return the weekly change with one day set to its usual total."""
    totals = {"before": 0.0, "after": 0.0}
    for day in days:
        total = day.usual_total if day is odd else day.total
        totals["before" if day.date < week else "after"] += total
    if not totals["before"]:
        return math.inf
    return totals["after"] / totals["before"] - 1
