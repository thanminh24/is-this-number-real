"""Connect a database: draft company.toml, or check the one that exists."""

import argparse
import os
import sys
from pathlib import Path

from app.company.company_file import (
    CompanyError,
    find_problems,
    load_company,
    probe_query,
)
from app.company.database import Database, DatabaseError
from app.company.draft import draft_company

ADDRESS_NAME = "DATABASE_URL"


def check_company(path: Path, address: str) -> list[str]:
    """Check a company file against its database.

    Args:
        path: Where company.toml is.
        address: The PostgreSQL address with a read-only login.

    Returns:
        One sentence for each problem. Empty when the company is ready.
    """
    company = load_company(path)
    database = Database(address, company.schema)
    if database.can_write():
        return ["This login can change data. Use a read-only login."]
    problems = find_problems(company, database.read_tables())
    if problems:
        return problems
    return formula_problems(company.metrics, database)


def formula_problems(metrics: tuple, database: Database) -> list[str]:
    """Try each formula on one row, and list those that fail."""
    problems = []
    for metric in metrics:
        try:
            database.query(probe_query(metric))
        except DatabaseError as error:
            problems.append(f"{metric.name}: {error}")
    return problems


def write_draft(path: Path, address: str, schema: str) -> None:
    """Write a first company.toml for the user to correct.

    Args:
        path: Where to write the file.
        address: The PostgreSQL address with a read-only login.
        schema: The schema that holds the tables.

    Raises:
        CompanyError: The login can change data, which is not safe.
    """
    database = Database(address, schema)
    if database.can_write():
        raise CompanyError("This login can change data. Use a read-only login.")
    text = draft_company(schema, database.read_tables())
    path.write_text(text)


def main() -> int:
    """Draft the file when it is missing, and check it when it exists."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="where company.toml is")
    parser.add_argument("--schema", default="public")
    choices = parser.parse_args()
    address = os.environ.get(ADDRESS_NAME)
    if not address:
        sys.exit(f"Set {ADDRESS_NAME} to a read-only PostgreSQL address")
    try:
        if not choices.path.exists():
            write_draft(choices.path, address, choices.schema)
            print(f"Wrote {choices.path}. Correct each CHECK, then run again.")
            return 0
        problems = check_company(choices.path, address)
    except (CompanyError, DatabaseError) as error:
        sys.exit(str(error))
    print("\n".join(problems) or "Ready")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
