"""Read company.toml, the file that explains what the tables mean."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

Tables = dict[str, dict[str, str]]


class CompanyError(ValueError):
    """company.toml does not match the database."""


@dataclass(frozen=True)
class Metric:
    """One company number, such as sales, and how to calculate it."""

    name: str
    description: str
    table: str
    date_column: str
    formula: str
    groups: tuple[str, ...]


@dataclass(frozen=True)
class Company:
    """What company.toml says about one company.

    Attributes:
        name: The company name, as people know it.
        schema: The PostgreSQL schema that holds its tables.
        metrics: The numbers that people ask about.
        notes: Facts every agent is told, such as how a week is counted.
        load_records: The table that records each data load, if there is one.
        documents: The folder with the company's notes, if there is one.
    """

    name: str
    schema: str
    metrics: tuple[Metric, ...]
    notes: tuple[str, ...]
    load_records: str | None
    documents: Path | None


def to_metric(name: str, entry: dict) -> Metric:
    """Turn one [metrics.name] block of the file into a metric."""
    return Metric(
        name=name,
        description=entry["description"],
        table=entry["table"],
        date_column=entry["date"],
        formula=entry["formula"],
        groups=tuple(entry.get("groups", ())),
    )


def load_company(path: Path) -> Company:
    """Read company.toml.

    Args:
        path: Where the file is. Its documents folder is relative to it.

    Returns:
        The company, not yet checked against a database.

    Raises:
        CompanyError: A required setting is missing.
    """
    entries = tomllib.loads(path.read_text())
    folder = entries.get("documents")
    try:
        metrics = tuple(
            to_metric(name, entry) for name, entry in entries["metrics"].items()
        )
        return Company(
            name=entries["name"],
            schema=entries.get("schema", "public"),
            metrics=metrics,
            notes=tuple(entries.get("notes", ())),
            load_records=entries.get("load_records"),
            documents=path.parent / folder if folder else None,
        )
    except KeyError as error:
        raise CompanyError(f"{path.name}: {error} is missing") from None


def find_problems(company: Company, tables: Tables) -> list[str]:
    """Compare the settings with the real tables and folders.

    Args:
        company: What company.toml says.
        tables: Each table with its columns, from the database.

    Returns:
        One sentence for each problem. Empty when all is well.
    """
    problems = [
        problem
        for metric in company.metrics
        for problem in metric_problems(metric, tables)
    ]
    if company.load_records and company.load_records not in tables:
        problems.append(f"load_records: no table {company.load_records}")
    if company.documents and not company.documents.is_dir():
        problems.append(f"documents: no folder {company.documents}")
    return problems


def metric_problems(metric: Metric, tables: Tables) -> list[str]:
    """List the table or columns of a metric that do not exist."""
    if metric.table not in tables:
        return [f"{metric.name}: no table {metric.table}"]
    columns = tables[metric.table]
    return [
        f"{metric.name}: no column {metric.table}.{column}"
        for column in (metric.date_column, *metric.groups)
        if column not in columns
    ]


def probe_query(metric: Metric) -> str:
    """Build a small query that fails when the formula is wrong."""
    return (
        f'SELECT {metric.formula} FROM (SELECT * FROM "{metric.table}"'
        f" LIMIT 1) AS sample"
    )
