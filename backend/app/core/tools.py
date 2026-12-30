"""What a tool is, and the tools that read a company's data."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from itertools import accumulate

from app.core.documents import DocumentFolder
from app.company.database import Database, DatabaseError, QueryResult

MAX_RESULT_LENGTH = 6_000
BROKEN_CALL = (
    "The call was too long and was cut, or it is not valid JSON. Send a much"
    " shorter one."
)
INCOMPLETE = (
    "INCOMPLETE: only the first {shown} rows are shown, and there are more. Do"
    " not count, add up or list from them. Do that inside the SQL. A long list"
    " fits in one cell with string_agg."
)


class ToolError(ValueError):
    """The call cannot be done. The text tells the model how to fix it."""


@dataclass(frozen=True)
class Tool:
    """A function the model may call, with its JSON description.

    Attributes:
        name: What the model calls.
        description: When and why to use it.
        properties: The JSON schema of each argument.
        run: The function itself. It returns the text for the model.
        is_source: Whether the result counts as evidence.
        optional: The arguments that may be left out.
    """

    name: str
    description: str
    properties: dict
    run: Callable[[dict], str]
    is_source: bool = False
    optional: tuple[str, ...] = ()

    @property
    def schema(self) -> dict:
        """The description in the form that the model server expects."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": self.properties,
                    "required": [
                        name
                        for name in self.properties
                        if name not in self.optional
                    ],
                },
            },
        }

    def read(self, arguments: dict | None) -> dict:
        """Check the arguments and repair the two known packing mistakes.

        Models sometimes send a list as text, and sometimes put all the
        arguments that follow a list inside that text.

        Args:
            arguments: What the model sent, or None when it was not JSON.

        Returns:
            One value for every property of the tool.

        Raises:
            ToolError: The call was not JSON, or an argument is missing.
        """
        if arguments is None:
            raise ToolError(BROKEN_CALL)
        given = dict.fromkeys(self.optional, "") | self.unpack(arguments)
        missing = [name for name in self.properties if name not in given]
        if missing:
            raise ToolError(f"Missing: {', '.join(missing)}.")
        return given

    def unpack(self, arguments: dict) -> dict:
        """Turn lists sent as text back into lists.

        Args:
            arguments: What the model sent.

        Returns:
            The same arguments, plus any that were packed inside a list. An
            argument that was sent in its own place is never replaced.
        """
        in_place = dict(arguments)
        packed = {}
        for name, value in arguments.items():
            is_list = self.properties.get(name, {}).get("type") == "array"
            if is_list and isinstance(value, str):
                packed |= unpack_text(name, in_place.pop(name))
        return packed | in_place


def unpack_text(name: str, text: str) -> dict:
    """Read a list that was sent as text.

    Args:
        name: The argument the text was sent for.
        text: A JSON list, perhaps followed by the rest of the arguments.

    Returns:
        The list under its name, with the arguments that followed it. Text
        that cannot be read is returned unchanged.
    """
    for packed in (f'{{"{name}": {text}}}', f'{{"{name}": {text}'):
        try:
            return json.loads(packed)
        except json.JSONDecodeError:
            continue
    return {name: text}


def write_table(result: QueryResult) -> str:
    """Write a result as text, whole rows only.

    Args:
        result: What the database returned.

    Returns:
        The column names and rows. When rows are left out, the first line
        says so, because a note at the end was read too late or cut off.
    """
    heading = " | ".join(result.columns)
    lines = [" | ".join(str(cell) for cell in row) for row in result.rows]
    if not lines:
        return f"{heading}\n(no rows)"
    shown = count_fitting(lines)
    table = "\n".join([heading, *lines[:shown]])
    if result.has_more or shown < len(lines):
        return f"{INCOMPLETE.format(shown=shown)}\n{table}"
    return table


def count_fitting(lines: list[str]) -> int:
    """Count the first lines that fit in one result together."""
    lengths = accumulate(len(line) + 1 for line in lines)
    return sum(length <= MAX_RESULT_LENGTH for length in lengths)


def sql_tool(name: str, description: str, database: Database) -> Tool:
    """Build a tool that runs SQL with one login.

    Args:
        name: What the model calls.
        description: Which tables it is for.
        database: The login. It decides what can be read.
    """

    def run(arguments: dict) -> str:
        try:
            return write_table(database.query(str(arguments["query"])))
        except DatabaseError as error:
            raise ToolError(f"The database says: {error}") from None

    query = {"type": "string", "description": "One PostgreSQL SELECT"}
    return Tool(name, description, {"query": query}, run, is_source=True)


def document_tools(folder: DocumentFolder) -> tuple[Tool, Tool]:
    """Build the tools that search the documents and read one."""

    def search(arguments: dict) -> str:
        return folder.search(str(arguments["words"]))

    def read(arguments: dict) -> str:
        try:
            return folder.read(str(arguments["name"]))
        except KeyError:
            names = ", ".join(folder.names)
            raise ToolError(f"No such document. There are: {names}") from None

    words = {"type": "string", "description": "Words to look for"}
    name = {"type": "string", "description": "A name from the search"}
    return (
        Tool(
            "search_documents",
            "Find company documents by key words. Shows names and first lines.",
            {"words": words},
            search,
            is_source=True,
        ),
        Tool(
            "read_document",
            "Read one company document in full.",
            {"name": name},
            read,
            is_source=True,
        ),
    )
