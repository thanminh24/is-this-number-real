"""Ask the database for the few results that every view is made of."""

from dataclasses import dataclass
from datetime import date

from psycopg import sql

from app.company.company_file import Metric
from app.company.database import Database, DatabaseError
from app.core.changes import Scope, fill

MOST_PARTS = 8
ANY_WEEK = date(2000, 1, 3)
AS_ONE_ROW = (
    "SELECT coalesce(json_agg(found), '[]') FROM ({statement}) AS found"
)
DAYS = """
SELECT {date}::date AS day, count(*) AS rows, ({formula})::float AS total
FROM {table} WHERE {date} IS NOT NULL GROUP BY 1 ORDER BY 1
"""
WEEKS = """
SELECT date_trunc('week', {date})::date AS week, ({formula})::float AS total
FROM {table} WHERE {date} IS NOT NULL GROUP BY 1 ORDER BY 1
"""
WHOLE = "SELECT count(*), ({formula})::float FROM {table}"
PARTS = """
WITH split AS (
    SELECT nullif({group}::text, '') AS label, ({formula})::float AS value
    FROM {table} GROUP BY 1
)
SELECT label, value, whole.* FROM split, (
    SELECT count(label) AS parts, sum(value) AS every, min(value) AS lowest
    FROM split
) AS whole
WHERE label IS NOT NULL ORDER BY value DESC NULLS LAST, label LIMIT {limit}
"""
MIX = """
SELECT date_trunc({period}, {date})::date AS start,
    CASE WHEN {group}::text = ANY ({labels}) THEN {group}::text END AS label,
    ({formula})::float AS total
FROM {table} WHERE {date} IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2
"""
EMPTY = "count(*) FILTER (WHERE {column} IS NULL OR {column}::text = '')"
COPIES = """
SELECT coalesce(sum(copies - 1), 0)::bigint FROM (
    SELECT count(*) AS copies FROM {table} AS row_of_table
    GROUP BY hashtextextended(row_of_table::text, 0) HAVING count(*) > 1
) AS repeated
"""


@dataclass(frozen=True)
class DayCount:
    """How many rows one day has, and what they add up to."""

    day: date
    rows: int
    total: float


@dataclass(frozen=True)
class Parts:
    """The largest parts of one kind, such as the ten best counties.

    Attributes:
        column: The column that names the parts.
        count: How many different parts exist.
        largest: The name and the total of the largest ones.
        every: What all parts add up to, also the rows without a name.
        lowest: The smallest total of a part.
    """

    column: str
    count: int
    largest: list[tuple[str, float]]
    every: float = 0.0
    lowest: float = 0.0


class Reader:
    """Reads one number of a company in different ways."""

    def __init__(self, database: Database, metric: Metric) -> None:
        """Keep the login and the number. Nothing is read yet."""
        self.database = database
        self.metric = metric

    def fill(self, statement: str, **more: sql.Composable) -> str:
        """Put the table, the date and the formula into a query."""
        return fill(statement, Scope(self.metric, ANY_WEEK), **more)

    def read_list(self, statement: str) -> list[dict]:
        """Read a list of any length, which arrives as a single row."""
        whole = AS_ONE_ROW.format(statement=statement)
        return self.database.query(whole).rows[0][0]

    def read_whole(self) -> tuple[int, float]:
        """Return the number of rows and the total of the whole table."""
        rows, total = self.database.query(self.fill(WHOLE)).rows[0]
        return rows, total or 0.0

    def read_days(self) -> list[DayCount]:
        """Return each day that has rows, oldest first."""
        return [
            DayCount(
                date.fromisoformat(row["day"]), row["rows"], row["total"] or 0.0
            )
            for row in self.read_list(self.fill(DAYS))
        ]

    def read_weeks(self) -> dict[date, float]:
        """Return the total of each week that has rows, by its Monday."""
        return {
            date.fromisoformat(row["week"]): row["total"] or 0.0
            for row in self.read_list(self.fill(WEEKS))
        }

    def read_parts(self, column: str) -> Parts:
        """Return the largest parts of one kind."""
        names = {
            "group": sql.Identifier(column),
            "limit": sql.Literal(MOST_PARTS),
        }
        rows = self.read_list(self.fill(PARTS, **names))
        if not rows:
            return Parts(column, 0, [])
        whole = rows[0]
        return Parts(
            column,
            whole["parts"],
            [(row["label"], row["value"] or 0.0) for row in rows],
            whole["every"] or 0.0,
            whole["lowest"] or 0.0,
        )

    def read_mix(
        self, column: str, labels: list[str], period: str
    ) -> list[tuple[date, str | None, float]]:
        """Return what some parts add in each stretch of time.

        Args:
            column: The column that names the parts.
            labels: The parts to keep apart. All others count as None.
            period: A step that PostgreSQL knows, such as month.
        """
        names = {
            "group": sql.Identifier(column),
            "labels": sql.Literal(labels),
            "period": sql.Literal(period),
        }
        return [
            (
                date.fromisoformat(row["start"]),
                row["label"],
                row["total"] or 0.0,
            )
            for row in self.read_list(self.fill(MIX, **names))
        ]

    def count_empty(self) -> dict[str, int]:
        """Count the empty cells of each column."""
        columns = list(self.database.read_tables()[self.metric.table])
        tests = [
            sql.SQL(EMPTY).format(column=sql.Identifier(name))
            for name in columns
        ]
        statement = sql.SQL("SELECT {tests} FROM {table}").format(
            tests=sql.SQL(", ").join(tests),
            table=sql.Identifier(self.metric.table),
        )
        found = self.database.query(statement.as_string()).rows[0]
        return dict(zip(columns, found, strict=True))

    def count_copies(self) -> int | None:
        """Count rows that repeat another row exactly.

        Returns:
            The number, or None when the table is too large to compare.
        """
        try:
            return int(self.database.query(self.fill(COPIES)).rows[0][0])
        except DatabaseError:
            return None
