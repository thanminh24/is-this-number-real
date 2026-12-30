"""Load the Iowa sales into the example database.

Sales are real. The load records are made up: a clean load for every day.
"""

import csv
import io
import os
import zipfile
from collections.abc import Iterator
from pathlib import Path

import psycopg

from companies.iowa.download import DATASET_IDS, TARGET

LOCAL_OWNER = "postgresql://owner:local-only@127.0.0.1:5440/company"
OWNER_ADDRESS = os.environ.get("DATABASE_OWNER_URL", LOCAL_OWNER)
SQL_FOLDER = Path(__file__).resolve().parent
CHUNK_BYTES = 1 << 20


def read_header(archive: zipfile.ZipFile, name: str) -> list[str]:
    """Reads the column names of one CSV file.

    Args:
        archive: The open zip file.
        name: The CSV file inside it.

    Returns:
        The column names, in file order.
    """
    with archive.open(name) as file:
        text = io.TextIOWrapper(file, encoding="utf-8", newline="")
        return next(csv.reader(text))


def read_chunks(archive: zipfile.ZipFile, name: str) -> Iterator[bytes]:
    """Reads one file in pieces, so a year never fills the memory.

    Args:
        archive: The open zip file.
        name: The file inside it.

    Yields:
        The next piece, at most CHUNK_BYTES long.
    """
    with archive.open(name) as file:
        while chunk := file.read(CHUNK_BYTES):
            yield chunk


def copy_archive(connection: psycopg.Connection, path: Path) -> None:
    """Copies every CSV file of one zip file into raw_sales.

    Args:
        connection: A connection that may write to the database.
        path: The zip file to copy.
    """
    with zipfile.ZipFile(path) as archive, connection.cursor() as cursor:
        for name in archive.namelist():
            columns = ", ".join(read_header(archive, name))
            command = (
                f"COPY raw_sales ({columns}) FROM STDIN"
                " WITH (FORMAT csv, HEADER true)"
            )
            with cursor.copy(command) as copy:
                for chunk in read_chunks(archive, name):
                    copy.write(chunk)


def main() -> None:
    """Creates the tables, loads every year and prints the row count."""
    with psycopg.connect(OWNER_ADDRESS) as connection:
        connection.execute((SQL_FOLDER / "tables.sql").read_text())
        for year in DATASET_IDS:
            copy_archive(connection, TARGET / f"sales-{year}.zip")
        connection.execute((SQL_FOLDER / "finish.sql").read_text())
        count = connection.execute("SELECT count(*) FROM sales").fetchone()
    print(f"Loaded {count[0]:,} rows")


if __name__ == "__main__":
    main()
