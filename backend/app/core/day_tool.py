"""The tool that checks two weeks of data day by day, for the data checker."""

from datetime import date

from psycopg import sql

from app.company.company_file import Company
from app.company.database import Database, DatabaseError
from app.core.change_tool import check_name, read_scope, scope_properties
from app.core.changes import Scope, fill
from app.core.odd_days import WEEKS_OF_HISTORY, read_dates, read_days
from app.core.tools import Tool, ToolError

DESCRIPTION = """\
Check the week in question and the week before it, day by day: the rows of \
each day, the usual rows for that weekday, copied rows, and the load record. \
Always use this first."""
NO_RECORD = "no load record, so nothing shows whether the load was complete"
DAY_OFF = "no load record, as usual on a day without rows"
HEADER = "day | rows | usual rows | {metric} | copied rows | load record"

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
    """Return one line for each of the fourteen days."""
    dates = read_dates(scope)
    days = read_days(database, scope)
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
    return "\n".join([*lines, "", explain_days(scope)])


def explain_days(scope: Scope) -> str:
    """Say how the columns were counted, so that nobody misreads them."""
    part = f"{scope.column} {scope.value}" if scope.column else "everything"
    return (
        f"Rows are for {part}. Usual rows: the median of the same weekday in"
        f" the {WEEKS_OF_HISTORY} weeks before these two. Copied rows: rows"
        " that repeat another row of that day in every column. A load record"
        " counts the whole table. When it shows that most of a day was lost and"
        " this part also has far fewer rows than usual on that day, this proves"
        " that rows of this part are missing. No record of its own is needed."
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
