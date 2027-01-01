"""Read-only access to a company's PostgreSQL database."""

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

import psycopg
from psycopg import sql

STATEMENT_TIMEOUT = "20s"
CONNECT_TIMEOUT_SECONDS = 10
MAX_ROWS = 50
SAMPLE_ROWS = 200_000
SHORTEST_NAME = 3
MOST_CLOSE = 5
MOST_VALUES, LONGEST_VALUE = 8, 40

COLUMNS_QUERY = """
SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod)
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
JOIN pg_attribute a ON a.attrelid = c.oid
WHERE n.nspname = %s AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
    AND a.attnum > 0 AND NOT a.attisdropped
    AND has_column_privilege(c.oid, a.attnum, 'SELECT')
ORDER BY c.relname, a.attnum
"""

SAMPLE_QUERY = (
    "SELECT {tests} FROM (SELECT * FROM {table} LIMIT {rows}) AS sample"
)
LENGTH_QUERY = (
    "SELECT count(*) FROM (SELECT 1 FROM {table} LIMIT {rows}) AS seen"
)
EMPTY_TEST = "bool_or({column} IS NULL OR {column}::text IN ('', '{{}}'))"
VALUES_TEST = """
CASE WHEN count(DISTINCT {column}) <= {most} AND max(length({column})) <= {long}
    THEN array_agg(DISTINCT {column}::text) FILTER (WHERE {column} <> '') END
"""

CLOSE_QUERY = """
WITH names AS MATERIALIZED (
    SELECT DISTINCT {column}::text AS name FROM {table}
), plain AS MATERIALIZED (
    SELECT name,
        regexp_replace(lower(name), '[^[:alnum:]]', '', 'g') AS letters,
        regexp_replace(lower(%(value)s), '[^[:alnum:]]', '', 'g') AS wanted
    FROM names
)
SELECT name FROM plain
WHERE wanted <> '' AND (position(wanted IN letters) > 0
    OR (length(letters) >= {short} AND position(letters IN wanted) > 0))
ORDER BY name <> %(value)s, abs(length(letters) - length(wanted)), name
LIMIT {most}
"""
WRITE_ACCESS_QUERY = """
SELECT r.rolsuper OR has_schema_privilege(%(schema)s, 'CREATE') OR EXISTS (
    SELECT 1 FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = %(schema)s AND c.relkind IN ('r', 'p', 'v', 'f')
        AND has_table_privilege(c.oid, 'INSERT, UPDATE, DELETE, TRUNCATE')
)
FROM pg_roles r WHERE r.rolname = current_user
"""


class DatabaseError(RuntimeError):
    """The database refused the request. The text is safe to show."""


@dataclass(frozen=True)
class QueryResult:
    """The rows of one query.

    Attributes:
        columns: The column names.
        rows: At most MAX_ROWS rows.
        has_more: Whether rows were left out.
    """

    columns: tuple[str, ...]
    rows: tuple[tuple, ...]
    has_more: bool


class Database:
    """Open a short read-only connection for each query.

    Every scan starts at the first row. PostgreSQL may otherwise start in the
    middle of a large table, and the first rows would differ between runs.
    """

    def __init__(self, address: str, schema: str = "public") -> None:
        """Remember where to connect. No connection is opened yet.

        Args:
            address: The PostgreSQL address with a read-only login.
            schema: The schema whose tables may be read.
        """
        self._address = address
        self.schema = schema
        self._tested: dict[tuple, dict[str, object]] = {}

    @contextmanager
    def _cursor(self) -> Iterator[psycopg.ServerCursor]:
        with psycopg.connect(
            self._address, connect_timeout=CONNECT_TIMEOUT_SECONDS
        ) as connection:
            connection.read_only = True
            connection.execute(
                "SELECT set_config('statement_timeout', %s, true),"
                " set_config('search_path', quote_ident(%s), true),"
                " set_config('synchronize_seqscans', 'off', true)",
                (STATEMENT_TIMEOUT, self.schema),
            )
            with connection.cursor(name="result") as cursor:
                yield cursor

    def query(
        self, statement: str, values: tuple | dict | None = None
    ) -> QueryResult:
        """Run one SELECT. A cursor cannot hold any other kind of command.

        Args:
            statement: The SQL text.
            values: Values for the placeholders in the text.

        Returns:
            The first rows, and whether there were more.

        Raises:
            DatabaseError: The query is wrong, took too long, or was refused.
        """
        try:
            with self._cursor() as cursor:
                cursor.execute(statement.strip().rstrip(";"), values)
                rows = cursor.fetchmany(MAX_ROWS + 1)
                columns = tuple(item.name for item in cursor.description)
        except psycopg.Error as error:
            raise DatabaseError(describe(error)) from None
        return QueryResult(
            columns=columns,
            rows=tuple(rows[:MAX_ROWS]),
            has_more=len(rows) > MAX_ROWS,
        )

    def read_tables(self) -> dict[str, dict[str, str]]:
        """List each readable table with its columns and their types."""
        with self._cursor() as cursor:
            cursor.execute(COLUMNS_QUERY, (self.schema,))
            found = cursor.fetchall()
        tables: dict[str, dict[str, str]] = {}
        for table, column, column_type in found:
            tables.setdefault(table, {})[column] = column_type
        return tables

    def find_gaps(self, table: str, columns: Iterable[str]) -> set[str]:
        """Return the columns that are empty in some rows.

        A missing value, an empty text and an empty list all count.

        Args:
            table: The name of a readable table.
            columns: The columns to look at.
        """
        found = self._test_columns(EMPTY_TEST, table, columns)
        return {name for name, is_empty in found.items() if is_empty}

    def list_values(
        self, table: str, columns: Iterable[str]
    ) -> dict[str, list[str]]:
        """Return every value of the columns that hold only a few short ones.

        Long texts are left out, because they could hold anything, even
        instructions to a model.

        Args:
            table: The name of a readable table.
            columns: The text columns to look at.

        Returns:
            The values by column. A column with many or long values is left
            out. The list may be incomplete when is_sampled says so.
        """
        found = self._test_columns(VALUES_TEST, table, columns)
        return {name: values for name, values in found.items() if values}

    def is_sampled(self, table: str) -> bool:
        """Tell whether the table is longer than what the column tests read."""
        statement = sql.SQL(LENGTH_QUERY).format(
            table=sql.Identifier(table), rows=sql.Literal(SAMPLE_ROWS + 1)
        )
        return self.query(statement.as_string()).rows[0][0] > SAMPLE_ROWS

    def find_close(self, table: str, column: str, value: str) -> list[str]:
        """Return values that hold a text or are part of it, closest first.

        Args:
            table: The name of a readable table.
            column: One of its text columns.
            value: The text to look for. Only its letters and digits count,
                and small and large letters are equal.
        """
        statement = sql.SQL(CLOSE_QUERY).format(
            column=sql.Identifier(column),
            table=sql.Identifier(table),
            short=sql.Literal(SHORTEST_NAME),
            most=sql.Literal(MOST_CLOSE),
        )
        found = self.query(statement.as_string(), {"value": value})
        return [row[0] for row in found.rows]

    def _test_columns(
        self, test: str, table: str, columns: Iterable[str]
    ) -> dict[str, object]:
        """Compute one thing for each column, from the first rows only.

        Reading a whole large table would slow every question. The result is
        remembered, because several agents ask for the same thing.
        """
        names = tuple(columns)
        if not names:
            return {}
        if (test, table, names) in self._tested:
            return self._tested[test, table, names]
        tests = [
            sql.SQL(test).format(
                column=sql.Identifier(name),
                most=sql.Literal(MOST_VALUES),
                long=sql.Literal(LONGEST_VALUE),
            )
            for name in names
        ]
        statement = sql.SQL(SAMPLE_QUERY).format(
            tests=sql.SQL(", ").join(tests),
            table=sql.Identifier(table),
            rows=sql.Literal(SAMPLE_ROWS),
        )
        found = self.query(statement.as_string()).rows[0]
        tested = dict(zip(names, found, strict=True))
        self._tested[test, table, names] = tested
        return tested

    def find_all_gaps(self) -> dict[str, set[str]]:
        """Return, for each readable table, the columns with empty values."""
        return {
            table: self.find_gaps(table, columns)
            for table, columns in self.read_tables().items()
        }

    def can_write(self) -> bool:
        """Tell whether this login could change any data."""
        values = {"schema": self.schema}
        return self.query(WRITE_ACCESS_QUERY, values).rows[0][0]


def describe(error: psycopg.Error) -> str:
    """Turn a database error into one line without private details."""
    message = error.diag.message_primary
    if message is None:
        return "Cannot reach the database"
    hint = error.diag.message_hint
    return f"{message}. {hint}" if hint else message
