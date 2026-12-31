"""The tool that measures a weekly change and writes it in plain words."""

import re
from datetime import date, timedelta

from app.company.company_file import Company, Metric
from app.company.database import Database, DatabaseError
from app.core.changes import (
    ONE_WEEK,
    Change,
    Scope,
    compare_weeks,
    find_like_names,
    has_rows,
    read_parts,
    read_weeks,
)
from app.core.odd_days import read_days, weigh_days
from app.core.run import Run
from app.core.tools import Tool, ToolError

DESCRIPTION = """\
Measure one weekly change: the weekly totals, the usual range, whether the \
change is inside it, and the parts that moved most. Always use this first."""
WHOLE = "all"
PERCENT = 100
TOOL_NAME = "measure_change"
WRITTEN_CHANGE = re.compile(
    r"^Change against the week before: ([+-][\d.]+)%", re.MULTILINE
)


def scope_properties(company: Company) -> dict:
    """Describe the arguments that read_scope understands."""
    groups = {name for metric in company.metrics for name in metric.groups}
    return {
        "metric": {
            "type": "string",
            "enum": [metric.name for metric in company.metrics],
        },
        "week": {"type": "string", "description": "Its Monday: YYYY-MM-DD"},
        "column": {"type": "string", "enum": [WHOLE, *sorted(groups)]},
        "value": {
            "type": "string",
            "description": f"The exact part, or {WHOLE}",
        },
    }


def read_scope(arguments: dict, company: Company) -> Scope:
    """Check the arguments against the company file.

    Raises:
        ToolError: A name or the date is wrong. The text lists what exists.
    """
    metrics = {metric.name: metric for metric in company.metrics}
    metric = metrics.get(str(arguments["metric"]))
    if metric is None:
        raise ToolError(f"metric must be one of: {', '.join(metrics)}")
    column = str(arguments["column"])
    if column != WHOLE and column not in metric.groups:
        choices = ", ".join((WHOLE, *metric.groups))
        raise ToolError(f"column must be one of: {choices}")
    try:
        day = date.fromisoformat(str(arguments["week"]))
    except ValueError:
        raise ToolError("week must be a date such as 2025-03-17") from None
    monday = day - timedelta(days=day.weekday())
    if column == WHOLE:
        return Scope(metric, monday)
    return Scope(metric, monday, column, str(arguments["value"]))


def check_name(database: Database, scope: Scope) -> None:
    """Refuse a part that is not in the data, instead of measuring nothing.

    Raises:
        ToolError: No row has this name. The text gives the closest names.
    """
    if scope.column is None or has_rows(database, scope):
        return
    names = find_like_names(database, scope)
    hint = f"Did you mean: {'; '.join(names)}?" if names else "Check the name."
    raise ToolError(f"No {scope.column} is called {scope.value!r}. {hint}")


def write_change(change: Change | None) -> str:
    """Write the change and say whether it is inside the usual range."""
    if change is None:
        return (
            "The change cannot be measured: a week has no rows, or there are"
            " too few earlier weeks."
        )
    place = "INSIDE" if change.is_usual else "OUTSIDE"
    return (
        f"Change against the week before: {change.change:+.1%}. Usual range"
        f" (10th to 90th percentile of earlier changes): {change.low:+.1%} to"
        f" {change.high:+.1%}. The change is {place} the usual range."
    )


def find_measured_change(run: Run) -> float | None:
    """Return the change that was measured first, which the question is about.

    Args:
        run: The run whose results are read.

    Returns:
        The change, so 0.2 means 20% more. None when nothing was measured.
    """
    for item in run.evidence.values():
        found = WRITTEN_CHANGE.search(item.result)
        if item.tool == TOOL_NAME and found:
            return float(found[1]) / PERCENT
    return None


def write_metric(totals: dict[date, float], scope: Scope) -> str:
    """Show how another number moved, such as order lines beside sales."""
    before = totals.get(scope.week - ONE_WEEK, 0)
    after = totals.get(scope.week, 0)
    return f"{scope.metric.name}: {before:,.0f} before, {after:,.0f} now"


def write_parts(database: Database, scope: Scope) -> list[str]:
    """Write the parts that moved most, one line for each group."""
    groups = [name for name in scope.metric.groups if name != scope.column]
    lines = []
    for group in groups:
        parts = [
            f"{part} {before:,.0f} to {after:,.0f} ({after - before:+,.0f})"
            for part, before, after in read_parts(database, scope, group)
        ]
        lines.append(f"By {group}: {'; '.join(parts)}")
    return lines


def write_report(database: Database, scope: Scope, others: list[Metric]) -> str:
    """Return a table of weeks, then the facts, one on each line."""
    totals = read_weeks(database, scope)
    lines = [f"week_start | {scope.metric.name}"]
    lines += [f"{week} | {total:.2f}" for week, total in totals.items()]
    change = compare_weeks(totals, scope.week)
    lines += ["", write_change(change)]
    if change and not change.is_usual:
        lines += weigh_days(read_days(database, scope), scope, change)
    for metric in others:
        other = Scope(metric, scope.week, scope.column, scope.value)
        lines.append(write_metric(read_weeks(database, other), other))
    lines += ["Parts that moved most, week before to this week:"]
    return "\n".join(lines + write_parts(database, scope))


def find_others(company: Company, scope: Scope) -> list[Metric]:
    """Return the other metrics that can be measured for the same part."""
    return [
        metric
        for metric in company.metrics
        if metric != scope.metric
        and (scope.column is None or scope.column in metric.groups)
    ]


def change_tool(company: Company, database: Database) -> Tool:
    """Build the tool for the metrics and parts that this company has."""

    def run(arguments: dict) -> str:
        scope = read_scope(arguments, company)
        others = find_others(company, scope)
        try:
            check_name(database, scope)
            return write_report(database, scope, others)
        except DatabaseError as error:
            raise ToolError(f"The database says: {error}") from None

    return Tool(
        TOOL_NAME, DESCRIPTION, scope_properties(company), run, is_source=True
    )
