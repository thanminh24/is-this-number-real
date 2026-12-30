"""Keep uploaded data: files in a folder, tables in a schema of their own.

Each upload has its own reading login, so agents that work on one upload
cannot see another one, or the example company.
"""

import io
import json
import os
import re
import secrets
import shutil
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path, PurePath

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.company.company_file import load_company
from app.company.database import Database
from app.company.draft import MAX_GROUPS
from app.company.table_file import (
    Column,
    FileError,
    Table,
    read_date,
    read_number,
    read_table,
)
from app.core.sources import Sources
from app.settings import DATA

LOCAL_OWNER = "postgresql://owner:local-only@127.0.0.1:5440/company"
TABLE_NAME = "records"
TABLE_ENDINGS = (".csv", ".tsv", ".xlsx")
NOTE_ENDINGS = (".md", ".txt", ".pdf")
UPLOAD_ID = re.compile(r"[0-9a-f]{12}")
DATABASE_TYPES = {"date": "date", "number": "numeric", "text": "text"}
SAMPLE_ROWS = 3
UNFINISHED_SECONDS = 24 * 60 * 60


class MissingUploadError(LookupError):
    """This upload does not exist, or was removed."""


@dataclass(frozen=True)
class Choice:
    """What the person said about the columns."""

    name: str
    date: str
    date_order: str
    amount: str


class Uploads:
    """Every upload, with its files, its schema and its login.

    Attributes:
        folder: Where the files of each upload are kept.
        owner: The database address that may create schemas and logins.
    """

    def __init__(
        self, folder: Path = DATA / "uploads", owner: str | None = None
    ) -> None:
        """Use the local folder and database unless others are given."""
        self.folder = folder
        self.owner = owner or os.environ.get("DATABASE_OWNER_URL", LOCAL_OWNER)

    def add_table(self, file_name: str, content: bytes) -> dict:
        """Save the file and describe it. Nothing is in the database yet.

        Args:
            file_name: The name the person's file had.
            content: The bytes of the file.

        Returns:
            The new upload_id, the columns, the row count and a few sample rows.

        Raises:
            FileError: The file has the wrong ending or cannot be read.
        """
        ending = PurePath(file_name).suffix.lower()
        if ending not in TABLE_ENDINGS:
            raise FileError(f"Use one of these: {', '.join(TABLE_ENDINGS)}")
        table = read_table(file_name, content)
        self._forget_unfinished()
        upload_id = secrets.token_hex(6)
        place = self.folder / upload_id
        (place / "documents").mkdir(parents=True)
        (place / f"table{ending}").write_bytes(content)
        return {
            "upload_id": upload_id,
            "file_name": PurePath(file_name).name,
            "row_count": len(table.rows),
            "columns": table.columns,
            "sample": table.rows[:SAMPLE_ROWS],
        }

    def finish(self, upload_id: str, choice: Choice) -> dict:
        """Load the table with the chosen date and amount.

        Args:
            upload_id: What add_table returned.
            choice: Which columns hold the date and the amount.

        Returns:
            The same description as describe.

        Raises:
            MissingUploadError: There is no such upload.
            FileError: It is already loaded, or the choice does not fit.
        """
        place = self._place(upload_id)
        if (place / "company.toml").exists():
            raise FileError("This data is already loaded.")
        path = next(place.glob("table.*"))
        table = read_table(path.name, path.read_bytes())
        check_choice(table, choice)
        password = secrets.token_hex(16)
        self._load(upload_id, set_kinds(table, choice), password)
        (place / "login").write_text(password)
        text = write_company(table, choice, schema_name(upload_id))
        (place / "company.toml").write_text(text)
        return self.describe(upload_id)

    def add_note(self, upload_id: str, file_name: str, content: bytes) -> dict:
        """Save a document beside the table, as text.

        Raises:
            MissingUploadError: There is no such upload.
            FileError: The document has the wrong ending or holds no text.
        """
        path = PurePath(file_name)
        if path.suffix.lower() not in NOTE_ENDINGS:
            raise FileError(f"Use one of these: {', '.join(NOTE_ENDINGS)}")
        text = read_note(path.suffix.lower(), content)
        stem = re.sub(r"[^\w-]+", "-", path.stem).strip("-") or "note"
        folder = self._place(upload_id) / "documents"
        (folder / f"{stem}.md").write_text(text)
        return self.describe(upload_id)

    def describe(self, upload_id: str) -> dict:
        """Return the id, the name and the note names of an upload."""
        place = self._place(upload_id)
        company = load_company(place / "company.toml")
        notes = sorted(path.name for path in place.glob("documents/*.md"))
        return {"upload_id": upload_id, "name": company.name, "notes": notes}

    def listed(self) -> list[dict]:
        """Describe every loaded upload, newest first."""
        files = self.folder.glob("*/company.toml")
        newest = sorted(files, key=lambda path: -path.stat().st_mtime)
        return [self.describe(path.parent.name) for path in newest]

    def open(self, upload_id: str) -> Sources:
        """Return what the agents may read, with this upload's own login."""
        place = self._place(upload_id)
        company = load_company(place / "company.toml")
        address = make_conninfo(
            self.owner,
            user=company.schema,
            password=(place / "login").read_text(),
        )
        return Sources(company, Database(address, company.schema))

    def remove(self, upload_id: str) -> None:
        """Delete the schema, the login and the files of an upload."""
        place = self._place(upload_id)
        name = sql.Identifier(schema_name(upload_id))
        with psycopg.connect(self.owner) as connection:
            connection.execute(
                sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(name)
            )
            connection.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(name))
        shutil.rmtree(place)

    def _forget_unfinished(self) -> None:
        """Delete files whose person never chose the columns."""
        oldest = time.time() - UNFINISHED_SECONDS
        for place in self.folder.glob("*"):
            is_finished = (place / "company.toml").exists()
            if not is_finished and place.stat().st_mtime < oldest:
                shutil.rmtree(place)

    def _place(self, upload_id: str) -> Path:
        """Return the folder of an upload, and refuse any other path."""
        place = self.folder / upload_id
        if not UPLOAD_ID.fullmatch(upload_id) or not place.is_dir():
            raise MissingUploadError(upload_id)
        return place

    def _load(self, upload_id: str, table: Table, password: str) -> None:
        """Create the schema, the table and its login, then fill it."""
        name = sql.Identifier(schema_name(upload_id))
        target = sql.SQL("{}.{}").format(name, sql.Identifier(TABLE_NAME))
        columns = sql.SQL(", ").join(
            sql.SQL("{} {}").format(
                sql.Identifier(column.name),
                sql.SQL(DATABASE_TYPES[column.kind]),
            )
            for column in table.columns
        )
        with psycopg.connect(self.owner) as connection:
            for command in (
                sql.SQL("CREATE SCHEMA {}").format(name),
                sql.SQL("CREATE TABLE {} ({})").format(target, columns),
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                    name, sql.Literal(password)
                ),
                sql.SQL("GRANT USAGE ON SCHEMA {0} TO {0}").format(name),
                sql.SQL("GRANT SELECT ON {} TO {}").format(target, name),
            ):
                connection.execute(command)
            copy_rows(connection, target, table)


def copy_rows(
    connection: psycopg.Connection, target: sql.Composed, table: Table
) -> None:
    """Send every row to the new table."""
    command = sql.SQL("COPY {} FROM STDIN").format(target)
    with connection.cursor() as cursor, cursor.copy(command) as copy:
        for row in convert_rows(table):
            copy.write_row(row)


def convert_rows(table: Table) -> Iterator[list[str | None]]:
    """Give each cell the form its column needs, row by row."""
    for row in table.rows:
        yield [
            convert(cell, column)
            for cell, column in zip(row, table.columns, strict=True)
        ]


def convert(cell: str, column: Column) -> str | None:
    """Write one cell for the database. An empty cell becomes None."""
    if not cell:
        return None
    if column.kind == "number":
        return read_number(cell)
    if column.kind == "date":
        return read_date(cell, column.date_orders[0])
    return cell.replace("\x00", "")


def schema_name(upload_id: str) -> str:
    """Return the name of the schema and of the login of an upload."""
    return f"upload_{upload_id}"


def check_choice(table: Table, choice: Choice) -> None:
    """Refuse a date or amount column that does not hold what it should.

    Raises:
        FileError: The column is missing, or its values are of another kind.
    """
    _, date = table.find(choice.date)
    if choice.date_order not in date.date_orders:
        raise FileError(f"{choice.date} does not hold dates in that order.")
    if table.find(choice.amount)[1].kind != "number":
        raise FileError(f"{choice.amount} does not hold only numbers.")


def set_kinds(table: Table, choice: Choice) -> Table:
    """Other date columns stay text when their order is not certain."""

    def settle(column: Column) -> Column:
        if column.name == choice.date:
            return Column(column.name, "date", (choice.date_order,))
        is_unclear = len(column.date_orders) > 1
        return Column(column.name, "text") if is_unclear else column

    return Table(tuple(map(settle, table.columns)), table.rows)


def write_company(table: Table, choice: Choice, schema: str) -> str:
    """Write company.toml with two numbers: the total and the rows."""
    groups = [item.name for item in table.columns if item.kind == "text"]
    shared = [
        f'table = "{TABLE_NAME}"',
        f"date = {quote(choice.date)}",
        f"groups = {quote(groups[:MAX_GROUPS])}",
        "",
    ]
    total = f'sum("{choice.amount}")'
    lines = [
        f"name = {quote(choice.name)}",
        f'schema = "{schema}"',
        'documents = "documents"',
        'notes = ["Weeks run from Monday to Sunday."]',
        "",
        "[metrics.total]",
        f"description = {quote(f'Total of {choice.amount}')}",
        f"formula = {quote(total)}",
        *shared,
        "[metrics.row_count]",
        'description = "Number of rows"',
        'formula = "count(*)"',
        *shared,
    ]
    return "\n".join(lines)


def quote(value: str | list[str]) -> str:
    """Write a text or a list so that TOML can read it."""
    return json.dumps(value, ensure_ascii=False)


def read_note(ending: str, content: bytes) -> str:
    """Read a document as text.

    Args:
        ending: The file ending, such as .pdf.
        content: The bytes of the file.

    Raises:
        FileError: The PDF is damaged, or holds pictures only.
    """
    if ending != ".pdf":
        return content.decode("utf-8", errors="replace")
    try:
        pages = PdfReader(io.BytesIO(content)).pages
        text = "\n\n".join(page.extract_text() for page in pages)
    except PyPdfError:
        raise FileError("The PDF cannot be read.") from None
    if not text.strip():
        raise FileError("The PDF holds only pictures, so it has no text.")
    return text
