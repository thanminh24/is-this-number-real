"""Ask the full Iowa data which weeks and subjects suit a cause."""

from datetime import date, timedelta

import psycopg
from psycopg import sql

from evals.changes.build import SOURCE_SCHEMA
from evals.changes.cases import WEEKS_SHOWN, Scope
from evals.changes.measure import (
    Change,
    measure_change,
    scope_filter,
    totals_by_value,
    weekly_totals,
)

SCOPE_COLUMNS = ("county", "category", "supplier")
SMALLEST_WEEKLY_SALES = 40_000
WIDEST_RANGE = 0.65
FIRST_WEEK = date(2024, 7, 8)
LAST_WEEK = date(2025, 12, 8)
LARGEST_LIST = 60

SHARES_QUERY = """
SELECT {column}::text, sum(amount) / sum(sum(amount)) OVER () AS share
FROM {schema}.sales
WHERE {scope} AND ordered_on BETWEEN %(week)s AND %(last_day)s
    AND {column} IS NOT NULL
GROUP BY 1 ORDER BY 2 DESC LIMIT %(limit)s
"""


class Source:
    """Keep weekly totals in memory, because every case needs them."""

    def __init__(self, connection: psycopg.Connection) -> None:
        """Add up every week of every part of the company once."""
        self.connection = connection
        self.totals = {
            Scope(): weekly_totals(connection, SOURCE_SCHEMA, Scope())
        }
        for column in SCOPE_COLUMNS:
            found = totals_by_value(connection, SOURCE_SCHEMA, column)
            for value, totals in found.items():
                self.totals[Scope(column, value)] = totals

        self.steady = self._find_steady()

    def _find_steady(self) -> dict[tuple[Scope, date], Change]:
        """Keep the scopes and weeks that are large and calm enough."""
        weeks = [
            week
            for week in sorted(self.totals[Scope()])
            if FIRST_WEEK <= week <= LAST_WEEK
        ]
        steady = {}
        for scope, totals in self.totals.items():
            for week in weeks:
                change = self._change(scope, week)
                if change is None or totals[week] < SMALLEST_WEEKLY_SALES:
                    continue
                if change.high - change.low <= WIDEST_RANGE:
                    steady[scope, week] = change
        return steady

    def _change(self, scope: Scope, week: date) -> Change | None:
        first_week = week - timedelta(weeks=WEEKS_SHOWN - 1)
        return measure_change(self.totals[scope], first_week, week)

    def shares(
        self, scope: Scope, week: date, column: str
    ) -> list[tuple[str, float]]:
        """List the largest parts of the scope's sales in one week."""
        statement = sql.SQL(SHARES_QUERY).format(
            column=sql.Identifier(column),
            schema=sql.Identifier(SOURCE_SCHEMA),
            scope=scope_filter(scope),
        )
        values = {
            "week": week,
            "last_day": week + timedelta(days=6),
            "limit": LARGEST_LIST,
            "scope_value": scope.value,
        }
        rows = self.connection.execute(statement, values).fetchall()
        return [(value, float(share)) for value, share in rows]

    def store_name(self, store_no: str, week: date) -> str:
        """Find the name a store had in one week."""
        statement = sql.SQL(
            "SELECT max(store_name) FROM {}.sales WHERE store_no = %s"
            " AND ordered_on BETWEEN %s AND %s"
        ).format(sql.Identifier(SOURCE_SCHEMA))
        values = (store_no, week, week + timedelta(days=6))
        return self.connection.execute(statement, values).fetchone()[0]
