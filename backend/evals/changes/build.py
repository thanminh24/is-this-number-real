"""Build and remove the private copy of the company for one case."""

import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

from app.core.sources import Sources
from app.company.company_file import load_company
from app.company.database import Database
from app.settings import COMPANIES, DATA
from evals.changes.cases import Case, Scope
from evals.changes.measure import scope_filter
from evals.changes.plants import PLANTS
from evals.parts import View

SOURCE_SCHEMA = "iowa"
LOCAL_PASSWORD = "local-only"
CASES_FOLDER = DATA / "cases"
COMPANY_FILE = COMPANIES / "iowa" / "company.toml"

LOCK_CASE = "SELECT pg_advisory_lock(hashtext(%s))"
COPY_STEPS = (
    "CREATE SCHEMA {schema}",
    "SET LOCAL search_path = {schema}",
    "CREATE UNLOGGED TABLE sales AS SELECT * FROM {source}.sales"
    " WHERE ordered_on BETWEEN %(first_day)s AND %(last_day)s",
    "CREATE INDEX ON sales (ordered_on)",
    "CREATE UNLOGGED TABLE load_records AS SELECT * FROM {source}.load_records"
    " WHERE sales_day BETWEEN %(first_day)s AND %(last_day)s",
)
FINISH_STEPS = (
    "ANALYZE sales",
    "CREATE ROLE {analyst} LOGIN PASSWORD {password}",
    "CREATE ROLE {checker} LOGIN PASSWORD {password}",
    "GRANT USAGE ON SCHEMA {schema} TO {analyst}, {checker}",
    "GRANT SELECT ON sales TO {analyst}, {checker}",
    "GRANT SELECT ON load_records TO {checker}",
)
DROP_STEPS = (
    "DROP SCHEMA IF EXISTS {schema} CASCADE",
    "DROP ROLE IF EXISTS {analyst}",
    "DROP ROLE IF EXISTS {checker}",
)


@dataclass(frozen=True)
class CaseView(View):
    """The part and the week are given apart, for systems without a model."""

    scope: Scope
    week: date


def run_steps(
    connection: psycopg.Connection, case: Case, steps: tuple[str, ...]
) -> None:
    """Run SQL steps with the names and values of one case filled in."""
    values = {
        "first_day": case.first_day,
        "last_day": case.last_day,
        "week": case.week,
        "first_changed": case.week,
        "scope_value": case.scope.value,
    } | case.plant.get("values", {})
    for step in steps:
        statement = sql.SQL(step).format(
            schema=sql.Identifier(case.schema),
            source=sql.Identifier(SOURCE_SCHEMA),
            analyst=sql.Identifier(f"{case.schema}_analyst"),
            checker=sql.Identifier(f"{case.schema}_checker"),
            password=sql.Literal(LOCAL_PASSWORD),
            scope=scope_filter(case.scope),
        )
        connection.execute(statement, values)


def build_tables(connection: psycopg.Connection, case: Case) -> None:
    """Copy the weeks shown and plant the cause, all or nothing."""
    plant_steps = PLANTS[case.plant["name"]]
    with connection.transaction():
        run_steps(
            connection,
            case,
            DROP_STEPS + COPY_STEPS + plant_steps + FINISH_STEPS,
        )


def drop_tables(connection: psycopg.Connection, case: Case) -> None:
    """Remove the tables and the database users of a case."""
    with connection.transaction():
        run_steps(connection, case, DROP_STEPS)


def login(address: str, case: Case, role: str) -> Database:
    """Open the tables of a case as one of its read-only users."""
    reader = make_conninfo(
        address, user=f"{case.schema}_{role}", password=LOCAL_PASSWORD
    )
    return Database(reader, case.schema)


@contextmanager
def open_case(
    address: str, case: Case, folder: Path = CASES_FOLDER
) -> Iterator[CaseView]:
    """Build a case, lend out its view, and remove the tables after.

    A second run of the same case waits for the first.
    """
    with psycopg.connect(address, autocommit=True) as connection:
        connection.execute(LOCK_CASE, (case.schema,))
        build_tables(connection, case)
        try:
            sources = Sources(
                load_company(write_files(case, folder)),
                login(address, case, "analyst"),
                login(address, case, "checker"),
            )
            yield CaseView(case.question, sources, case.scope, case.week)
        finally:
            drop_tables(connection, case)


def write_files(case: Case, folder: Path = CASES_FOLDER) -> Path:
    """Write only what an agent may see. Return the settings file."""
    case_folder = folder / case.case_id
    documents = case_folder / "documents"
    if documents.exists():
        shutil.rmtree(documents)
    documents.mkdir(parents=True)
    for note in case.notes:
        (documents / note.file_name).write_text(note.text)
    settings = COMPANY_FILE.read_text().replace(
        f'schema = "{SOURCE_SCHEMA}"',
        f'schema = "{case.schema}"\ndocuments = "documents"',
    )
    path = case_folder / "company.toml"
    path.write_text(settings)
    return path
