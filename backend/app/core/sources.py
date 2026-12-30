"""What a company lets the agents read, and the tools for it."""

from dataclasses import dataclass

from app.core.change_tool import change_tool
from app.core.day_tool import day_tool
from app.core.documents import DocumentFolder
from app.core.tools import Tool, document_tools, sql_tool
from app.company.company_file import Company
from app.company.database import Database


@dataclass(frozen=True)
class Sources:
    """What the agents may read.

    Attributes:
        company: The settings of the company.
        analyst: The login that reads the business tables.
        checker: The login that also reads the load records, if there are any.
    """

    company: Company
    analyst: Database
    checker: Database | None = None


def load_tool(sources: Sources) -> tuple[Tool, ...]:
    """Return the load record tool, or nothing without such records."""
    table = sources.company.load_records
    if sources.checker is None or table is None:
        return ()
    columns = ", ".join(sources.checker.read_tables()[table])
    description = (
        f'Query "{table}" ({columns}), the record of each data load,'
        " together with the other tables."
    )
    return (sql_tool("check_loads", description, sources.checker),)


def reading_tools(sources: Sources) -> tuple[Tool, ...]:
    """Return the document tools, or nothing without documents."""
    folder = sources.company.documents
    return document_tools(DocumentFolder(folder)) if folder else ()


def query_tool(sources: Sources) -> Tool:
    """Return the tool that queries the business tables."""
    return sql_tool("query_data", "Query the tables.", sources.analyst)


def measure_tool(sources: Sources) -> tuple[Tool, ...]:
    """Return the measuring tool, or nothing without any numbers."""
    if not sources.company.metrics:
        return ()
    return (change_tool(sources.company, sources.analyst),)


def check_tools(sources: Sources) -> tuple[Tool, ...]:
    """The day check and the load records, for the data checker."""
    loads = load_tool(sources)
    if not loads or not sources.company.metrics:
        return loads
    return (day_tool(sources.company, sources.checker), *loads)


def source_tools(sources: Sources) -> tuple[Tool, ...]:
    """Return every tool that reads data, for an agent on its own."""
    return (query_tool(sources), *check_tools(sources), *reading_tools(sources))
