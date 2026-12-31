"""Read an uploaded CSV or Excel file, and work out what each column holds."""

import csv
import io
import re
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import PurePath

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

DATE_FORMATS = {
    "year-month-day": ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S"),
    "day-month-year": ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"),
    "month-day-year": ("%m/%d/%Y", "%m-%d-%Y"),
}
NUMBER = re.compile(r"-?[$€£]?(0|[1-9]\d*|[1-9]\d{0,2}(,\d{3})+)(\.\d+)?")
SIGNS = str.maketrans("", "", "$€£,")
MOST_COLUMNS = 200
LONGEST_NAME = 50
SNIFF_LENGTH = 20_000


class FileError(ValueError):
    """The file cannot be used. The text says why, for the person."""


@dataclass(frozen=True)
class Column:
    """A column, and each order of day and month that fits its dates."""

    name: str
    kind: str
    date_orders: tuple[str, ...] = ()


@dataclass(frozen=True)
class Table:
    """An uploaded table, with every cell still as text."""

    columns: tuple[Column, ...]
    rows: list[list[str]]

    def find(self, name: str) -> tuple[int, Column]:
        """Find a column by name.

        Returns:
            The place of the column in each row, and the column.

        Raises:
            FileError: There is no such column.
        """
        for place, column in enumerate(self.columns):
            if column.name == name:
                return place, column
        raise FileError(f"There is no column {name}")


def read_table(file_name: str, content: bytes) -> Table:
    """Read an uploaded file and describe its columns.

    Args:
        file_name: Used only for its ending: .xlsx, or anything else for text.
        content: The bytes of the file.

    Returns:
        The columns and the rows, without empty rows.

    Raises:
        FileError: The file is damaged, empty or too wide.
    """
    is_excel = PurePath(file_name).suffix.lower() == ".xlsx"
    lines = read_excel(content) if is_excel else read_csv(content)
    lines = [line for line in lines if any(line)]
    if len(lines) <= 1:
        raise FileError("The file needs a header row and at least one row.")
    names = clean_names(lines[0])
    rows = [fit_row(row, len(names)) for row in lines[1:]]
    columns = tuple(
        describe_column(name, {row[place] for row in rows})
        for place, name in enumerate(names)
    )
    return Table(columns, rows)


def read_csv(content: bytes) -> list[list[str]]:
    """Read text cells, and guess the character set and the separator."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252", errors="replace")
    try:
        reader = csv.reader(
            io.StringIO(text, newline=""),
            delimiter=find_separator(text[:SNIFF_LENGTH]),
            skipinitialspace=True,
        )
        return [[cell.strip() for cell in row] for row in reader]
    except csv.Error as error:
        raise FileError(f"The file is not a clean CSV: {error}") from None


def find_separator(sample: str) -> str:
    """Guess only the separator from the first lines.

    The guess about quotes is not used: it is wrong for the whole file when
    the first doubled quote comes later.
    """
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def read_excel(content: bytes) -> list[list[str]]:
    """Read the first sheet only."""
    try:
        book = load_workbook(
            io.BytesIO(content), read_only=True, data_only=True
        )
        rows = book.worksheets[0].iter_rows(values_only=True)
        return [[write_cell(value) for value in row] for row in rows]
    except (InvalidFileException, zipfile.BadZipFile, KeyError, IndexError):
        raise FileError("The Excel file cannot be read.") from None


def write_cell(value: object) -> str:
    """Write an Excel value as text, and a time as its date."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d")
    return str(value).strip()


def clean_names(header: list[str]) -> list[str]:
    """Give every column a short, plain and different name."""
    while header and not header[-1]:
        header = header[:-1]
    if len(header) > MOST_COLUMNS:
        raise FileError(f"The file has more than {MOST_COLUMNS} columns.")
    names: list[str] = []
    for place, title in enumerate(header, start=1):
        plain = re.sub(r"\W+", "_", title.lower()).strip("_")[:LONGEST_NAME]
        plain = plain or f"column_{place}"
        names.append(f"{plain}_{place}" if plain in names else plain)
    return names


def fit_row(row: list[str], width: int) -> list[str]:
    """Fill a short row with empty cells, and refuse a long one."""
    if any(row[width:]):
        raise FileError(f"A row has more than {width} cells: {row[:3]}")
    return row[:width] + [""] * (width - len(row))


def describe_column(name: str, values: set[str]) -> Column:
    """Work out from its values whether a column holds dates."""
    values = values - {""}
    if values and all(NUMBER.fullmatch(value) for value in values):
        return Column(name, "number")
    orders = tuple(order for order in DATE_FORMATS if all_fit(values, order))
    return Column(name, "date" if orders else "text", orders)


def all_fit(values: set[str], order: str) -> bool:
    """Tell whether every value is a date in this order."""
    return bool(values) and all(read_date(item, order) for item in values)


def read_date(text: str, order: str) -> str | None:
    """Write a date as year-month-day, or None when it does not fit."""
    for form in DATE_FORMATS[order]:
        try:
            return datetime.strptime(text, form).date().isoformat()
        except ValueError:
            continue
    return None


def read_number(text: str) -> str | None:
    """Remove money signs and commas, or None when nothing is left."""
    return text.translate(SIGNS) or None
