"""Prove an incomplete load from its record and from the rows of one part."""

from datetime import date

from app.core.changes import Change, Scope
from app.core.odd_days import ODD_BELOW, Day, weigh_days

SHORT_LOAD = (
    "Proven load fault on {day:%a} {day}: its load record says {counts}, and"
    " {part} has {rows} rows, usually {usual_rows:.0f}. Rows of this part are"
    " missing too."
)


def name_part(scope: Scope) -> str:
    """Name the part of the company, or the whole table."""
    return f"{scope.column} {scope.value}" if scope.column else "everything"


def write_record(record: dict) -> str:
    """Write a load record on one line."""
    return ", ".join(f"{name} {value}" for name, value in record.items())


def is_short(record: dict) -> bool:
    """Say whether far fewer rows were stored than were sent.

    A load record holds both counts, under names that differ by company. Small
    gaps are common and prove nothing.
    """
    counts = [value for value in record.values() if type(value) is int]
    return bool(counts) and min(counts) < max(counts) * ODD_BELOW


def write_faults(
    days: list[Day],
    records: dict[date, dict],
    scope: Scope,
    change: Change | None,
) -> list[str]:
    """State each proven fault, and whether it explains the change.

    A model often had both facts and still called the cause unknown.

    Args:
        days: The days of both weeks.
        records: The load records, by day.
        scope: The part in question. It must be far below its usual rows too.
        change: The change that was measured, if it could be.
    """
    effects = weigh_days(days, scope, change) if change else []
    lines = []
    for day in days:
        record = records.get(day.date, {})
        if day.rows >= day.usual_rows * ODD_BELOW or not is_short(record):
            continue
        fault = SHORT_LOAD.format(
            day=day.date,
            counts=write_record(record),
            part=name_part(scope),
            rows=day.rows,
            usual_rows=day.usual_rows,
        )
        about = [line for line in effects if str(day.date) in line]
        lines.append(" ".join([fault, *about]))
    return lines
