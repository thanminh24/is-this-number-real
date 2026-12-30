"""The tool that checks two weeks of data day by day, for the data checker."""

import re
from dataclasses import dataclass
from datetime import date, timedelta

from psycopg import sql

from app.company.company_file import Company
from app.company.database import Database, DatabaseError
from app.core.change_tool import check_name, read_scope, scope_properties
from app.core.changes import ONE_WEEK, Scope, fill
from app.core.tools import Tool, ToolError

DESCRIPTION = """\
Check the week in question and the week before it, day by day: the rows of \
each day, the usual rows for that weekday, copied rows, and the load record. \
Always use this first."""
WEEKS_COMPARED = 2
WEEKS_OF_HISTORY = 8
NO_RECORD = "no load record, so nothing shows whether the load was complete"
DAY_OFF = "no load record, as usual on a day without rows"
ODD_BELOW, ODD_ABOVE = 0.6, 1.6
SMALLEST_EFFECT = 0.05
ADDS_UP = re.compile(r"\s*(sum|count)\s*\((?!\s*distinct)[^()]*\)\s*", re.I)
WHAT_IF = (
    "If {day:%a} {day} had its usual {metric} of {usual:,.0f}, the week in"
    " question would differ by {repaired:+.1%} from the week before, instead"
    " of {change:+.1%}."
)
HEADER = "day | rows | usual rows | {metric} | copied rows | load record"

DAYS_QUERY = """
WITH counts AS (
    SELECT day::date AS day, count({date}) AS rows,
        CASE WHEN count({date}) > 0 THEN {formula} END AS total
    FROM generate_series(%(oldest)s::date, %(last)s::date, '1 day') AS day
    LEFT JOIN {table} ON {date}::date = day::date AND {scope}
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
COPIES_QUERY = """
SELECT {date}::date AS day, count(*) - count(DISTINCT entry::text) AS copies
FROM {table} AS entry
WHERE {scope} AND {date} >= %(first)s AND {date} < %(end)s
GROUP BY 1
"""
RECORDS_QUERY = """
SELECT * FROM {records}
WHERE {day} >= %(first)s AND {day} < %(end)s ORDER BY {day}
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
    """Return the values that the three queries share."""
    first = scope.week - ONE_WEEK * (WEEKS_COMPARED - 1)
    end = scope.week + ONE_WEEK
    return {
        "value": scope.value,
        "first": first,
        "oldest": first - ONE_WEEK * WEEKS_OF_HISTORY,
        "last": end - timedelta(days=1),
        "end": end,
    }


def read_records(
    database: Database, table: str, dates: dict[str, object]
) -> dict[date, str]:
    """Return what the load records say about each day.

    Args:
        database: A login that may read the load records.
        table: The table of load records. Its first date column is the day.
        dates: The values from read_dates.

    Returns:
        All other columns of the record, by day. Nothing when the table has no
        date column.
    """
    columns = database.read_tables()[table]
    day = next((name for name, kind in columns.items() if kind == "date"), "")
    if not day:
        return {}
    statement = sql.SQL(RECORDS_QUERY).format(
        records=sql.Identifier(table), day=sql.Identifier(day)
    )
    result = database.query(statement.as_string(), dates)
    records = [
        dict(zip(result.columns, row, strict=True)) for row in result.rows
    ]
    return {
        record.pop(day): ", ".join(
            f"{name} {value}" for name, value in record.items()
        )
        for record in records
    }


def write_days(database: Database, scope: Scope, table: str) -> str:
    """Return one line for each of the fourteen days, then what they mean."""
    dates = read_dates(scope)
    found = database.query(fill(DAYS_QUERY, scope), dates).rows
    days = [Day(*row) for row in found]
    copies = dict(database.query(fill(COPIES_QUERY, scope), dates).rows)
    records = read_records(database, table, dates)
    lines = [HEADER.format(metric=scope.metric.name)]
    for day in days:
        without_record = NO_RECORD if day.rows or day.usual_rows else DAY_OFF
        if day.date == scope.week:
            lines.append("--- the week in question ---")
        cells = (
            f"{day.date} {day.date:%a}",
            f"{day.rows}",
            f"{day.usual_rows:.0f}",
            f"{day.total:.2f}",
            f"{copies.get(day.date, 0)}",
            records.get(day.date, without_record),
        )
        lines.append(" | ".join(cells))
    return "\n".join(
        [*lines, "", *weigh_days(days, scope), explain_days(scope)]
    )


def weigh_days(days: list[Day], scope: Scope) -> list[str]:
    """Say what the change would be if each odd day had been a usual one.

    A fault in one day matters only when it is large enough to explain the
    change. A model that has to work this out often leaves it out.

    Args:
        days: The days of both weeks.
        scope: The number, the part of the company and the week.

    Returns:
        One line for each odd day that makes a clear difference. Nothing when
        the days do not add up to a week, as with an average.
    """
    before = sum(day.total for day in days if day.date < scope.week)
    after = sum(day.total for day in days if day.date >= scope.week)
    if not ADDS_UP.fullmatch(scope.metric.formula) or before <= 0:
        return []
    change = after / before - 1
    lines = []
    for day in filter(lambda day: day.is_odd, days):
        added = day.usual_total - day.total
        if day.date >= scope.week:
            repaired = (after + added) / before - 1
        elif before + added > 0:
            repaired = after / (before + added) - 1
        else:
            continue
        if abs(repaired - change) >= SMALLEST_EFFECT:
            line = WHAT_IF.format(
                day=day.date,
                metric=scope.metric.name,
                usual=day.usual_total,
                repaired=repaired,
                change=change,
            )
            lines.append(line)
    return lines


def explain_days(scope: Scope) -> str:
    """Say how the columns were counted, so that nobody misreads them."""
    part = f"{scope.column} {scope.value}" if scope.column else "everything"
    return (
        f"Rows are for {part}. Usual rows: the median of the same weekday in"
        f" the {WEEKS_OF_HISTORY} weeks before these two. Copied rows: rows"
        " that repeat another row of that day in every column. A load record"
        " is about the whole table, not one part of it."
    )


def day_tool(company: Company, database: Database) -> Tool:
    """Build the tool for a company that keeps load records.

    Args:
        company: Its load_records must name a table.
        database: The checker's login, which may read that table.
    """

    def run(arguments: dict) -> str:
        scope = read_scope(arguments, company)
        try:
            check_name(database, scope)
            return write_days(database, scope, company.load_records)
        except DatabaseError as error:
            raise ToolError(f"The database says: {error}") from None

    return Tool(
        "check_days",
        DESCRIPTION,
        scope_properties(company),
        run,
        is_source=True,
    )
