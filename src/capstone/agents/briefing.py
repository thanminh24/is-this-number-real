"""Tell an agent about the company, the work and the rules."""

from dataclasses import dataclass
from pathlib import Path

from capstone.company import Company, Tables
from capstone.database import Database

RULES_FILE = Path(__file__).with_name("answer-rules.md")


@dataclass(frozen=True)
class Sources:
    """What the agents may read. The checker login also sees load records."""

    company: Company
    analyst: Database
    checker: Database | None = None


def describe_tables(tables: Tables) -> str:
    return "\n".join(
        f'- "{table}": '
        + ", ".join(f'"{name}" {kind}' for name, kind in columns.items())
        for table, columns in tables.items()
    )


def describe_company(company: Company, database: Database) -> str:
    """List tables from the live database, and meanings from the settings."""
    metrics = "\n".join(
        f"- {metric.name}: {metric.description}. {metric.formula} on"
        f' "{metric.table}", by "{metric.date_column}"'
        for metric in company.metrics
    )
    notes = "\n".join(f"- {note}" for note in company.notes)
    return (
        f"## Company: {company.name}\n\nTables:\n"
        f"{describe_tables(database.read_tables())}\n\nNumbers:\n{metrics}"
        f"\n\nNotes:\n{notes}"
    )
