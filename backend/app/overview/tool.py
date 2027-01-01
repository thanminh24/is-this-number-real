"""The tool with which the chat looks over the data without writing SQL."""

from collections.abc import Callable

from app.company.company_file import Company, Metric
from app.company.database import Database, DatabaseError, QueryResult
from app.core.tools import Tool, ToolError, write_table
from app.overview.extremes import add_shares, count_leaders, name_extremes
from app.overview.graphs import CLOSE_ENOUGH, adds_up, read_mix
from app.overview.grids import (
    OTHERS,
    SPREAD_NAMES,
    Grid,
    average_over_time,
    choose_period,
    spread_weekdays,
)
from app.overview.read import DayCount, Parts, Reader
from app.overview.views import average_weekdays, judge_weeks, spread_days

TOOL_NAME = "explore_data"
DESCRIPTION = """\
Look over one company number from one side, over the whole period. The program \
does the work, so it is quicker and safer than a query. Ask for several views \
in the same step.
- weeks: the total of each whole week, with its change and whether that is \
outside the usual range
- parts: the largest parts of one column, such as the largest shops, and all \
others together. Suits a ranking, or a share for few parts
- parts_over_time: the five largest parts of one column in each month, and \
all others together. Suits a mix graph
- weekdays: the average day, from Monday to Sunday
- weekdays_over_time: the average day for each weekday in each month. Suits a \
heatmap
- weekday_spread: how the totals of each weekday spread, from the lowest (0%) \
over the middle (50%) to the highest (100%). Suits a spread graph
- usual_days: how many days have a low, middle or high total
- quality: empty cells and repeated rows
Below a view, the program names the total, and the shares or the highest and \
lowest values."""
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


def read_parts(reader: Reader, column: str) -> Parts:
    """Read the largest parts of one column.

    Raises:
        ToolError: The number cannot be split by this column.
    """
    groups = reader.metric.groups
    if column not in groups:
        raise ToolError(f"column must be one of: {', '.join(groups)}")
    return reader.read_parts(column)


def read_days(reader: Reader) -> list[DayCount]:
    """Read each day.

    Raises:
        ToolError: No row has a date.
    """
    days = reader.read_days()
    if not days:
        raise ToolError("No row has a date.")
    return days


def write_grid(grid: Grid) -> Rows:
    """Write one line for each stretch of time."""
    names = tuple(name for name, _ in grid.rows)
    values = zip(*(values for _, values in grid.rows), strict=True)
    rows = [
        (start, *("" if value is None else round(value, 2) for value in line))
        for start, line in zip(grid.columns, values, strict=True)
    ]
    return (grid.period, *names), rows


def show_parts(reader: Reader, column: str) -> Rows:
    """List the largest parts of one column, and the others together."""
    parts, (_, total) = read_parts(reader, column), reader.read_whole()
    rows = [(name, round(value, 2)) for name, value in parts.largest]
    others = total - sum(value for _, value in parts.largest)
    if adds_up(parts, total) and others > total * CLOSE_ENOUGH:
        rows.append((OTHERS, round(others, 2)))
    return (column, reader.metric.name), rows


def show_parts_over_time(reader: Reader, column: str) -> Rows:
    """List what the largest parts add in each stretch of time.

    Raises:
        ToolError: The parts are not shares of one whole.
    """
    parts, (_, total) = read_parts(reader, column), reader.read_whole()
    if not adds_up(parts, total):
        raise ToolError("These parts do not add up to one whole. Use parts.")
    return write_grid(read_mix(reader, parts, read_days(reader)))


def show_weekdays_over_time(reader: Reader, column: str) -> Rows:
    """List the average day for each weekday in each stretch of time."""
    days = read_days(reader)
    period = choose_period(days[0].day, days[-1].day)
    return write_grid(average_over_time(days, period))


def show_weekday_spread(reader: Reader, column: str) -> Rows:
    """List how the totals of each weekday spread."""
    rows = [
        (name, *(round(value, 2) for value in values))
        for name, values in spread_weekdays(reader.read_days())
    ]
    return ("weekday", *SPREAD_NAMES), rows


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
    "parts_over_time": show_parts_over_time,
    "weekdays": show_weekdays,
    "weekdays_over_time": show_weekdays_over_time,
    "weekday_spread": show_weekday_spread,
    "usual_days": show_usual_days,
    "quality": show_quality,
}
VIEWS_OVER_TIME = ("weeks", "parts_over_time", "weekdays_over_time")


def describe_table(view: str, table: Rows, reader: Reader) -> str:
    """Say what a table shows: its total, and its highest values or shares."""
    _, total = reader.read_whole()
    lines = [f"Total of the whole data set: {total:.2f}"]
    if view in VIEWS_OVER_TIME:
        lines += name_extremes(table)
    if view in VIEWS_OVER_TIME and view != "weeks":
        lines.append(count_leaders(table))
    if view == "parts":
        lines += add_shares(table[1], total)
    return "\n" + "\n".join(lines)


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
            table = VIEWS[view](reader, str(arguments["column"]))
        except DatabaseError as error:
            raise ToolError(f"The database says: {error}") from None
        columns, rows = table
        text = write_table(QueryResult(columns, tuple(rows), has_more=False))
        return text + describe_table(view, table, reader)

    names = [metric.name for metric in company.metrics]
    properties = {
        "metric": {"type": "string", "enum": names},
        "view": {"type": "string", "enum": list(VIEWS)},
        "column": TEXT
        | {
            "description": "Only for parts and parts_over_time."
            f" Otherwise {NO_COLUMN}"
        },
    }
    return (Tool(TOOL_NAME, DESCRIPTION, properties, run, is_source=True),)
