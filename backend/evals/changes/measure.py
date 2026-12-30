"""Measure weekly changes and decide what counts as normal."""

from dataclasses import dataclass
from datetime import date, timedelta

import psycopg
from psycopg import sql

from evals.changes.cases import Scope

LOW_SHARE = 0.10
HIGH_SHARE = 0.90
ONE_WEEK = timedelta(weeks=1)


@dataclass(frozen=True)
class Change:
    """A weekly change beside the usual range of the weeks before it."""

    change: float
    low: float
    high: float

    @property
    def is_normal(self) -> bool:
        """Whether the change lies inside the usual range."""
        return self.low <= self.change <= self.high


def percentile(values: list[float], share: float) -> float:
    """Interpolate between neighbours, as PostgreSQL's percentile_cont."""
    ordered = sorted(values)
    position = share * (len(ordered) - 1)
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def measure_change(
    totals: dict[date, float], first_week: date, week: date
) -> Change | None:
    """Return None when a week is missing, so no fair change exists."""
    count = (week - first_week).days // ONE_WEEK.days
    weeks = [first_week + ONE_WEEK * number for number in range(count + 1)]
    if any(totals.get(item, 0) <= 0 for item in weeks):
        return None
    changes = [
        totals[later] / totals[earlier] - 1
        for earlier, later in zip(weeks, weeks[1:], strict=False)
    ]
    earlier_changes = changes[:-1]
    return Change(
        change=changes[-1],
        low=percentile(earlier_changes, LOW_SHARE),
        high=percentile(earlier_changes, HIGH_SHARE),
    )


def scope_filter(scope: Scope) -> sql.Composable:
    """Build the filter. The query needs scope_value among its values."""
    if scope.column is None:
        return sql.SQL("true")
    return sql.SQL("{} = %(scope_value)s").format(sql.Identifier(scope.column))


def weekly_totals(
    connection: psycopg.Connection, schema: str, scope: Scope
) -> dict[date, float]:
    """Add up sales per week for one part of the company."""
    statement = sql.SQL(
        "SELECT date_trunc('week', ordered_on)::date, sum(amount)"
        " FROM {}.sales WHERE {} GROUP BY 1"
    ).format(sql.Identifier(schema), scope_filter(scope))
    values = {"scope_value": scope.value}
    rows = connection.execute(statement, values).fetchall()
    return {week: float(total) for week, total in rows}


def totals_by_value(
    connection: psycopg.Connection, schema: str, column: str
) -> dict[str, dict[date, float]]:
    """Add up sales per week for every value of one column."""
    statement = sql.SQL(
        "SELECT {column}, date_trunc('week', ordered_on)::date, sum(amount)"
        " FROM {schema}.sales WHERE {column} IS NOT NULL GROUP BY 1, 2"
    ).format(column=sql.Identifier(column), schema=sql.Identifier(schema))
    totals: dict[str, dict[date, float]] = {}
    for value, week, total in connection.execute(statement).fetchall():
        totals.setdefault(value, {})[week] = float(total)
    return totals
