"""Notice when a query leaves out rows because a value is empty.

In SQL, "zone = 'A'" is not true for a row without a zone. In a table of rules
such a row often means "every zone", so the query silently drops a rule that
applies. A model that has been told so still forgets it now and then.
"""

import re
from collections.abc import Iterable, Mapping

LEFT_OUT = (
    "NOTE: this query leaves out every row where one of these is empty:"
    " {columns}. If an empty value means that the row applies to everything,"
    " the result is wrong: run it again with OR {example} IS NULL, and for a"
    " list with OR cardinality({example}) = 0. For an empty list array_length"
    " gives NULL, never 0."
)
COMPARED = (
    r"{name}(::\w+)?\s*(=|<|>|!=|~|@>|&&|(NOT\s+)?(IN|LIKE|ILIKE|BETWEEN)\b)"
    r"|(ANY|ALL)\s*\(\s*{name}"
)
EMPTY_ALLOWED = (
    r"{name}\s+IS\s+(NOT\s+)?(NULL|DISTINCT)|{name}\s*=\s*'(\{{\}})?'"
    r"|(cardinality|coalesce)\s*\(\s*{name}"
)
LENGTH_IS_ZERO = r"array_length\s*\(\s*{name}\s*,\s*1\s*\)\s*=\s*0"
LENGTH_IS_NULL = r"array_length\s*\(\s*{name}\s*,\s*1\s*\)\s+IS\s+NULL"
EMPTY_LIST = r"{name}\s*=\s*'\{{\}}'|cardinality\s*\(\s*{name}"


def find_left_out(query: str, gaps: Mapping[str, Iterable[str]]) -> list[str]:
    """Name the columns whose empty rows a query leaves out by accident.

    Args:
        query: The SQL text.
        gaps: For each table, its columns that are empty in some rows.

    Returns:
        The columns that the query compares without a word about empty values,
        in alphabetical order.
    """
    columns = {
        column
        for table, empty_columns in gaps.items()
        if re.search(rf"\b{re.escape(table)}\b", query, re.IGNORECASE)
        for column in empty_columns
    }
    return sorted(name for name in columns if is_forgotten(query, name))


def is_forgotten(query: str, column: str) -> bool:
    """Tell whether a query compares a column and forgets its empty rows."""
    name = rf'(?:\w+\.)?"?\b{re.escape(column)}\b"?'

    def has(pattern: str) -> bool:
        return bool(re.search(pattern.format(name=name), query, re.IGNORECASE))

    if has(LENGTH_IS_ZERO):
        return not (has(LENGTH_IS_NULL) or has(EMPTY_LIST))
    is_allowed = has(EMPTY_ALLOWED) or has(LENGTH_IS_NULL)
    return has(COMPARED) and not is_allowed


def write_note(columns: list[str]) -> str:
    """Say what was left out and how to put it back."""
    return LEFT_OUT.format(columns=", ".join(columns), example=columns[0])
