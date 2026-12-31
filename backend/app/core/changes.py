"""Measure a weekly change in code, so that no agent has to work it out."""

from dataclasses import dataclass
from datetime import date, timedelta

from psycopg import sql

from app.company.company_file import Metric
from app.company.database import Database

LOW_SHARE, HIGH_SHARE = 0.10, 0.90
ONE_WEEK = timedelta(weeks=1)
WEEKS_SHOWN = 27
FEWEST_CHANGES = 4
LARGEST_PARTS = 3
NAMES_SHOWN = 5

WEEKS_QUERY = """
SELECT date_trunc('week', {date})::date AS week_start, {formula} AS total
FROM {table}
WHERE {scope} AND {date} >= %(first)s AND {date} < %(end)s
GROUP BY 1 ORDER BY 1
"""
FIRST_DAY_QUERY = "SELECT min({date})::date FROM {table}"
PARTS_QUERY = """
WITH weekly AS (
    SELECT {group}::text AS part, {date} >= %(week)s AS is_now,
        {formula} AS total
    FROM {table}
    WHERE {scope} AND {date} >= %(earlier)s AND {date} < %(end)s
        AND {group} IS NOT NULL
    GROUP BY 1, 2
), parts AS (
    SELECT part, coalesce(max(total) FILTER (WHERE NOT is_now), 0) AS before,
        coalesce(max(total) FILTER (WHERE is_now), 0) AS after
    FROM weekly GROUP BY part
)
SELECT part, before, after FROM parts
ORDER BY abs(after - before) DESC, part LIMIT {limit}
"""

SAME_NAME_QUERY = "SELECT 1 FROM {table} WHERE {scope} LIMIT 1"
LIKE_NAMES_QUERY = """
SELECT {column}::text AS name FROM {table}
WHERE position(lower(%(value)s) IN lower({column}::text)) > 0
GROUP BY 1 ORDER BY length({column}::text), 1 LIMIT {limit}
"""


@dataclass(frozen=True)
class Scope:
    """One metric in one week, for the whole company or for one part of it.

    Attributes:
        metric: The number to measure.
        week: The Monday that starts the week in question.
        column: The column that names the part, or None for everything.
        value: The part itself, such as "POLK" when the column is county.
    """

    metric: Metric
    week: date
    column: str | None = None
    value: str | None = None


@dataclass(frozen=True)
class Change:
    """A weekly change beside the usual range of the weeks before it.

    Attributes:
        change: The change against the week before, so 0.2 means 20% more.
        low: The 10th percentile of the earlier weekly changes.
        high: The 90th percentile of the earlier weekly changes.
    """

    change: float
    low: float
    high: float

    @property
    def is_usual(self) -> bool:
        """Whether the change lies inside the usual range."""
        return self.low <= self.change <= self.high


def percentile(values: list[float], share: float) -> float:
    """Return the value below which this share of the values lies.

    Args:
        values: At least one number, in any order.
        share: Between 0 and 1. The result falls between two neighbours when
            no value sits exactly there.
    """
    ordered = sorted(values)
    position = share * (len(ordered) - 1)
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def compare_weeks(totals: dict[date, float], week: date) -> Change | None:
    """Compare the last weekly change with the earlier ones.

    Args:
        totals: The total of each week that has rows, by its Monday.
        week: The week in question.

    Returns:
        The change, or None when a week is missing or there is too little
        history to say what is usual.
    """
    first = min(totals, default=week)
    count = (week - first).days // ONE_WEEK.days
    weeks = [first + ONE_WEEK * number for number in range(count + 1)]
    if any(totals.get(item, 0) <= 0 for item in weeks):
        return None
    changes = [
        totals[later] / totals[earlier] - 1
        for earlier, later in zip(weeks, weeks[1:], strict=False)
    ]
    if len(changes) <= FEWEST_CHANGES:
        return None
    return Change(
        changes[-1],
        percentile(changes[:-1], LOW_SHARE),
        percentile(changes[:-1], HIGH_SHARE),
    )


def fill(statement: str, scope: Scope, **more: sql.Composable) -> str:
    """Put the names of the company's own table and columns into a query.

    Args:
        statement: A query with places for date, table, formula and scope.
        scope: What to measure. Its value is never written into the text.
        **more: Names for any other places in the query.
    """
    where = sql.SQL("true")
    if scope.column:
        where = sql.SQL("{} = %(value)s").format(sql.Identifier(scope.column))
    names = {
        "date": sql.Identifier(scope.metric.date_column),
        "table": sql.Identifier(scope.metric.table),
        "formula": sql.SQL(scope.metric.formula),
        "scope": where,
    }
    return sql.SQL(statement).format(**names, **more).as_string()


def has_rows(database: Database, scope: Scope) -> bool:
    """Say whether the part exists in the data under exactly this name."""
    statement = fill(SAME_NAME_QUERY, scope)
    return bool(database.query(statement, {"value": scope.value}).rows)


def find_like_names(database: Database, scope: Scope) -> list[str]:
    """Return names that contain the given one, the shortest first.

    Capital letters make no difference, so "Polk" finds "POLK".
    """
    statement = fill(
        LIKE_NAMES_QUERY,
        scope,
        column=sql.Identifier(scope.column),
        limit=sql.Literal(NAMES_SHOWN),
    )
    rows = database.query(statement, {"value": scope.value}).rows
    return [name for (name,) in rows]


def read_weeks(database: Database, scope: Scope) -> dict[date, float]:
    """Return weekly totals. A first week that starts late is left out."""
    first_day = database.query(fill(FIRST_DAY_QUERY, scope)).rows[0][0]
    if first_day is None:
        return {}
    first_monday = first_day + timedelta(days=-first_day.weekday() % 7)
    oldest = scope.week - ONE_WEEK * (WEEKS_SHOWN - 1)
    values = {
        "value": scope.value,
        "first": max(first_monday, oldest),
        "end": scope.week + ONE_WEEK,
    }
    rows = database.query(fill(WEEKS_QUERY, scope), values).rows
    return {week: float(total or 0) for week, total in rows}


def read_parts(
    database: Database, scope: Scope, group: str
) -> list[tuple[str, float, float]]:
    """Return the parts that moved most: name, week before, this week."""
    statement = fill(
        PARTS_QUERY,
        scope,
        group=sql.Identifier(group),
        limit=sql.Literal(LARGEST_PARTS),
    )
    values = {
        "value": scope.value,
        "earlier": scope.week - ONE_WEEK,
        "week": scope.week,
        "end": scope.week + ONE_WEEK,
    }
    rows = database.query(statement, values).rows
    return [(part, float(before), float(after)) for part, before, after in rows]
