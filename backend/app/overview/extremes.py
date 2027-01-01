"""Say in words what a table shows, so that no model has to work it out."""

from collections import Counter
from math import isclose

from app.overview.graphs import CLOSE_ENOUGH
from app.overview.grids import OTHERS

Rows = tuple[tuple[str, ...], list[tuple]]


def name_extremes(table: Rows) -> list[str]:
    """Write the highest and the lowest value of each column with numbers."""
    columns, rows = table
    lines = []
    for place, name in enumerate(columns[1:], 1):
        cells = [
            (row[place], row[0])
            for row in rows
            if isinstance(row[place], int | float)
        ]
        if cells:
            high, high_start = max(cells)
            low, low_start = min(cells)
            lines.append(
                f"{name}: highest {high} in {columns[0]} {high_start},"
                f" lowest {low} in {columns[0]} {low_start}"
            )
    return lines


def count_leaders(table: Rows) -> str:
    """Write how often each column has the highest value of its line."""
    columns, rows = table
    leaders = Counter()
    for row in rows:
        cells = [
            (value, name)
            for name, value in zip(columns[1:], row[1:], strict=True)
            if isinstance(value, int | float) and name != OTHERS
        ]
        if cells:
            leaders[max(cells)[1]] += 1
    counts = ", ".join(
        f"{name} in {n} of {leaders.total()}"
        for name, n in leaders.most_common()
    )
    always = "always" if len(leaders) == 1 else "not always"
    return (
        f"Highest of its {columns[0]}: {counts}. It is {always} the same one."
    )


def add_shares(rows: list[tuple[str, float]], total: float) -> list[str]:
    """Write the share of each part, alone and with all larger parts.

    Averages and counts of shared customers do not add up to the total. They
    have no shares, so nothing is written for them.
    """
    whole = sum(value for _, value in rows)
    if total <= 0 or not isclose(whole, total, rel_tol=CLOSE_ENOUGH):
        return []
    lines, together = [], 0.0
    largest = [row for row in rows if row[0] != OTHERS]
    for place, (name, value) in enumerate(largest, 1):
        together += value
        lines.append(
            f"{name}: {value / total:.1%} of the total,"
            f" the first {place} together {together / total:.1%}"
        )
    return lines
