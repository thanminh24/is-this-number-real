"""Notice when a query leaves out rows because a value is empty.

In SQL, "zone = 'A'" is not true for a row without a zone. In a table of rules
such a row often means "every zone", so the query silently drops a rule that
applies. A model that has been told so still forgets it now and then.
"""

import re
from collections.abc import Iterable, Mapping

SAY_WHICH = (
    "Not run: some rows have no value in {columns}, and this query would drop"
    " them without saying so. In a table of rules, no value often means that"
    " the row applies to everything. Decide, and write it in the SQL. To keep"
    " them: ({example} = ... OR {example} IS NULL), or for a list"
    " (... OR cardinality({example}) = 0). To drop them on purpose:"
    " {example} IS NOT NULL. For an empty list array_length gives NULL,"
    " never 0."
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


def ask_which(columns: list[str]) -> str:
    """Ask the agent to say whether the empty rows belong in the result."""
    return SAY_WHICH.format(columns=", ".join(columns), example=columns[0])
