"""Notice when a query finds nothing because a name in it does not exist.

An agent that looks for the supplier '297' gets an empty result when the table
says 'Supplier 297'. It then tells the person that there is no data. The
program looks the name up, and shows the names that come close.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass, replace

from app.company.database import Database, DatabaseError
from app.core.tools import Tool, ToolError

COMPARED = re.compile(
    r"\"?(\w+)\"?(?:::\w+)?\s*\)?\s*(=|I?LIKE)\s*'((?:[^']|'')+)'",
    re.IGNORECASE,
)
TEXT_TYPES = ("text", "character")
NOTHING = {"None", "0", "", "(no rows)"}
CLOSE = (
    "This found nothing, because no row has {column} '{value}'. Names that"
    " come close: {names}. Use the right one and query again. When none of"
    " them is meant, tell the person that this name does not exist."
)
UNKNOWN = (
    "\n(No row has {column} '{value}', and no name comes close. Tell the"
    " person that this name does not exist. Do not say that there were no"
    " sales.)"
)


@dataclass(frozen=True)
class Name:
    """A value that a query compares with a text column."""

    table: str
    column: str
    value: str
    comparison: str

    def is_in(self, found: list[str]) -> bool:
        """Say whether the query could find this name as it is written."""
        if self.comparison == "ILIKE":
            return bool(found)
        if self.comparison == "LIKE":
            return any(self.value in item for item in found)
        return self.value in found


def is_empty(text: str) -> bool:
    """Say whether a result has no row, or only empty cells and zeros."""
    _, *rows = text.split("\n")
    return all(
        cell.strip() in NOTHING for row in rows for cell in row.split(" | ")
    )


def find_names(query: str, database: Database) -> Iterator[Name]:
    """List each name in a query with its table and column."""
    for table, columns in database.read_tables().items():
        if not re.search(rf"\b{re.escape(table)}\b", query, re.IGNORECASE):
            continue
        for column, comparison, value in COMPARED.findall(query):
            if columns.get(column.lower(), "").startswith(TEXT_TYPES):
                plain = value.replace("''", "'").strip("%")
                yield Name(table, column.lower(), plain, comparison.upper())


def explain_empty(query: str, database: Database) -> str:
    """Say which name does not exist, or nothing when all of them do.

    Raises:
        ToolError: A name does not exist, but others come close.
    """
    for name in find_names(query, database):
        found = database.find_close(name.table, name.column, name.value)
        if name.is_in(found):
            continue
        words = {"column": name.column, "value": name.value}
        if found:
            names = ", ".join(f"'{item}'" for item in found)
            raise ToolError(CLOSE.format(names=names, **words))
        return UNKNOWN.format(**words)
    return ""


def check_names(tool: Tool, database: Database) -> Tool:
    """Let a query tool explain a result that is empty by mistake."""

    def run(arguments: dict) -> str:
        text = tool.run(arguments)
        if not is_empty(text):
            return text
        try:
            return text + explain_empty(str(arguments["query"]), database)
        except DatabaseError:
            return text

    return replace(tool, run=run)
