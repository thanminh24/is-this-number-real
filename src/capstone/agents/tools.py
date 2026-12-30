"""What a tool is, and the tools that read a company's data."""

import json
from collections.abc import Callable
from dataclasses import dataclass

from capstone.agents.documents import DocumentFolder
from capstone.database import Database, DatabaseError, QueryResult

MAX_RESULT_LENGTH = 6_000
CUT_MESSAGE = "\n(cut here: ask for less, or add up in SQL)"


class ToolError(ValueError):
    """The call cannot be done. The text tells the model how to fix it."""


@dataclass(frozen=True)
class Tool:
    """A function the model may call, with its JSON description."""

    name: str
    description: str
    properties: dict
    run: Callable[[dict], str]
    is_source: bool = False

    @property
    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": self.properties,
                    "required": list(self.properties),
                },
            },
        }

    def read(self, arguments: dict | None) -> dict:
        """Check the arguments. Unpack a list that was sent as text."""
        if arguments is None:
            raise ToolError("The arguments are not valid JSON.")
        missing = [name for name in self.properties if name not in arguments]
        if missing:
            raise ToolError(f"Missing: {', '.join(missing)}.")
        return {
            name: unpack_list(value)
            if self.properties.get(name, {}).get("type") == "array"
            else value
            for name, value in arguments.items()
        }


def unpack_list(value: object) -> object:
    if not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value


def write_table(result: QueryResult) -> str:
    lines = [" | ".join(result.columns)]
    lines += [" | ".join(str(cell) for cell in row) for row in result.rows]
    if not result.rows:
        lines.append("(no rows)")
    if result.has_more:
        lines.append(f"(only the first {len(result.rows)} rows are shown)")
    text = "\n".join(lines)
    if len(text) > MAX_RESULT_LENGTH:
        return text[:MAX_RESULT_LENGTH] + CUT_MESSAGE
    return text


def sql_tool(name: str, description: str, database: Database) -> Tool:
    def run(arguments: dict) -> str:
        try:
            return write_table(database.query(str(arguments["query"])))
        except DatabaseError as error:
            raise ToolError(f"The database says: {error}") from None

    query = {"type": "string", "description": "One PostgreSQL SELECT"}
    return Tool(name, description, {"query": query}, run, is_source=True)


def document_tools(folder: DocumentFolder) -> tuple[Tool, Tool]:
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
