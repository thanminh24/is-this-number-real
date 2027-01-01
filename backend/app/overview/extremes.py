"""Name the highest and lowest values of a table, so no model has to look."""

from collections import Counter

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
    counts = ", ".join(f"{name} {n}" for name, n in leaders.most_common())
    return f"Times with the highest value of a {columns[0]}: {counts}"
