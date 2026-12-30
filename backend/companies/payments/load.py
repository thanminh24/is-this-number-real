"""Load the DABstep payment files, without its tasks or answers."""

import json
import shutil
from pathlib import Path

import psycopg
from psycopg import sql

from evals.payments.download import TARGET
from companies.iowa.load import OWNER_ADDRESS

SQL_FOLDER = Path(__file__).resolve().parent
DOCUMENTS = TARGET.parent / "payments" / "documents"
DOCUMENT_NAMES = ("manual.md", "payments-readme.md")
CSV_TABLES = ("payments", "merchant_category_codes", "acquirer_countries")
JSON_TABLES = {"merchants": "merchant_data.json", "fees": "fees.json"}


def copy_csv(connection: psycopg.Connection, table: str) -> None:
    """Copies one CSV file into the table of the same name.

    Args:
        connection: A connection that may write to the database.
        table: The table to fill; its file is "<table>.csv".
    """
    command = sql.SQL("COPY {} FROM STDIN WITH (FORMAT csv, HEADER true)")
    text = (TARGET / f"{table}.csv").read_bytes()
    with (
        connection.cursor() as cursor,
        cursor.copy(command.format(sql.Identifier(table))) as copy,
    ):
        copy.write(text)


def insert_json(
    connection: psycopg.Connection, table: str, file_name: str
) -> None:
    """Inserts a JSON list of records into a table.

    The keys of the first record name the columns.

    Args:
        connection: A connection that may write to the database.
        table: The table to fill.
        file_name: The JSON file in the download folder.
    """
    rows = json.loads((TARGET / file_name).read_text())
    columns = [name.lower() for name in rows[0]]
    statement = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
        sql.Identifier(table),
        sql.SQL(", ").join(map(sql.Identifier, columns)),
        sql.SQL(", ").join(sql.Placeholder() * len(columns)),
    )
    with connection.cursor() as cursor:
        cursor.executemany(statement, [tuple(row.values()) for row in rows])


def copy_documents() -> None:
    """Copies the manuals to the folder the agents may read."""
    DOCUMENTS.mkdir(parents=True, exist_ok=True)
    for name in DOCUMENT_NAMES:
        shutil.copy(TARGET / name, DOCUMENTS / name)


def main() -> None:
    """Creates the tables, loads the data and copies the manuals."""
    with psycopg.connect(OWNER_ADDRESS) as connection:
        connection.execute((SQL_FOLDER / "tables.sql").read_text())
        for table in CSV_TABLES:
            copy_csv(connection, table)
        for table, file_name in JSON_TABLES.items():
            insert_json(connection, table, file_name)
        connection.execute((SQL_FOLDER / "finish.sql").read_text())
        count = connection.execute("SELECT count(*) FROM fees").fetchone()
    copy_documents()
    print(f"Loaded the payments and {count[0]:,} fee rules")


if __name__ == "__main__":
    main()
