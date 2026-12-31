"""The tool with which the chat looks over the data without writing SQL."""

from collections.abc import Callable

from app.company.company_file import Company, Metric
from app.company.database import Database, DatabaseError, QueryResult
from app.core.tools import Tool, ToolError, write_table
from app.overview.read import Reader
from app.overview.views import average_weekdays, judge_weeks, spread_days

TOOL_NAME = "explore_data"
DESCRIPTION = """\
Look over one company number from one side, over the whole period. The program \
does the work, so it is quicker and safer than a query. Ask for several views \
in the same step.
- weeks: the total of each whole week, with its change and whether that is \
outside the usual range
- parts: the largest parts of one column, such as the largest shops
- weekdays: the average day, from Monday to Sunday
- usual_days: how many days have a low, middle or high total
- quality: empty cells and repeated rows"""
NO_COLUMN = "none"
PERCENT = 100
TEXT = {"type": "string"}
Rows = tuple[tuple[str, ...], list[tuple]]


def show_weeks(reader: Reader, column: str) -> Rows:
    """List the whole weeks and their changes."""
    days = reader.read_days()
    weeks = []
    if days:
        weeks = judge_weeks(reader.read_weeks(), days[0].day, days[-1].day)
    rows = [
        (
            week.start,
            round(week.total, 2),
            f"{week.change.change * PERCENT:+.1f}" if week.change else "",
            "yes" if week.distance > 0 else "",
        )
        for week in weeks
    ]
    return ("week", reader.metric.name, "change_percent", "unusual"), rows


def show_parts(reader: Reader, column: str) -> Rows:
    """List the largest parts of one column.

    Raises:
        ToolError: The number cannot be split by this column.
    """
    groups = reader.metric.groups
    if column not in groups:
        raise ToolError(f"column must be one of: {', '.join(groups)}")
    parts = reader.read_parts(column)
    rows = [(name, round(value, 2)) for name, value in parts.largest]
    return (column, reader.metric.name), rows


def show_weekdays(reader: Reader, column: str) -> Rows:
    """List the average total of each weekday."""
    rows = [
        (name, round(value, 2))
        for name, value in average_weekdays(reader.read_days())
    ]
    return ("weekday", f"average_{reader.metric.name}"), rows


def show_usual_days(reader: Reader, column: str) -> Rows:
    """List how many days fall in each step of the daily total."""
    rows = [
        (f"{low:,.0f} to {high:,.0f}", count)
        for low, high, count in spread_days(reader.read_days())
    ]
    return (f"daily_{reader.metric.name}", "number_of_days"), rows


def show_quality(reader: Reader, column: str) -> Rows:
    """List the empty cells of each column, and the repeated rows."""
    rows = [(f"empty {name}", n) for name, n in reader.count_empty().items()]
    copies = reader.count_copies()
    rows.append(("repeated rows", "not checked" if copies is None else copies))
    return ("check", "cells_or_rows"), rows


VIEWS: dict[str, Callable[[Reader, str], Rows]] = {
    "weeks": show_weeks,
    "parts": show_parts,
    "weekdays": show_weekdays,
    "usual_days": show_usual_days,
    "quality": show_quality,
}


def find_metric(company: Company, name: str) -> Metric:
    """Return the number with this name.

    Raises:
        ToolError: The company has no such number.
    """
    metrics = {metric.name: metric for metric in company.metrics}
    if name not in metrics:
        raise ToolError(f"metric must be one of: {', '.join(metrics)}")
    return metrics[name]


def explore_tool(company: Company, database: Database) -> tuple[Tool, ...]:
    """Build the tool, or nothing for a company without any numbers.

    Args:
        company: Whose numbers may be asked for.
        database: The login that reads the business tables.
    """
    if not company.metrics:
        return ()

    def run(arguments: dict) -> str:
        view = arguments["view"]
        if view not in VIEWS:
            raise ToolError(f"view must be one of: {', '.join(VIEWS)}")
        metric = find_metric(company, arguments["metric"])
        reader = Reader(database, metric)
        try:
            columns, rows = VIEWS[view](reader, str(arguments["column"]))
        except DatabaseError as error:
            raise ToolError(f"The database says: {error}") from None
        return write_table(QueryResult(columns, tuple(rows), has_more=False))

    names = [metric.name for metric in company.metrics]
    properties = {
        "metric": {"type": "string", "enum": names},
        "view": {"type": "string", "enum": list(VIEWS)},
        "column": TEXT
        | {"description": f"Only for parts. Otherwise {NO_COLUMN}"},
    }
    return (Tool(TOOL_NAME, DESCRIPTION, properties, run, is_source=True),)
