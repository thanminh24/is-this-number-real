"""What a company lets the agents read, and the tools for it."""

from dataclasses import dataclass

from capstone.agents.documents import DocumentFolder
from capstone.agents.tools import Tool, document_tools, sql_tool
from capstone.company import Company
from capstone.database import Database


@dataclass(frozen=True)
class Sources:
    """What the agents may read. The checker login also sees load records."""

    company: Company
    analyst: Database
    checker: Database | None = None


def load_tool(sources: Sources) -> tuple[Tool, ...]:
    """Nothing when the company keeps no load records."""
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
    folder = sources.company.documents
    return document_tools(DocumentFolder(folder)) if folder else ()


def query_tool(sources: Sources) -> Tool:
    return sql_tool("query_data", "Query the tables.", sources.analyst)


def source_tools(sources: Sources) -> tuple[Tool, ...]:
    return (
        query_tool(sources),
        *load_tool(sources),
        *reading_tools(sources),
    )
