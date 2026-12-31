"""Put an uploaded table in a schema of its own, with its own login."""

from collections.abc import Iterator

import psycopg
from psycopg import sql

from app.company.table_file import Column, Table, read_date, read_number

TABLE_NAME = "records"
DATABASE_TYPES = {"date": "date", "number": "numeric", "text": "text"}


def create_schema(owner: str, schema: str, password: str, table: Table) -> None:
    """Create a schema with one filled table, and a login that reads it.

    Args:
        owner: The database address that may create schemas and logins.
        schema: The name of the new schema, and of its login.
        password: The password of the login.
        table: The columns and the rows.
    """
    name = sql.Identifier(schema)
    target = sql.SQL("{}.{}").format(name, sql.Identifier(TABLE_NAME))
    columns = sql.SQL(", ").join(
        sql.SQL("{} {}").format(
            sql.Identifier(column.name), sql.SQL(DATABASE_TYPES[column.kind])
        )
        for column in table.columns
    )
    commands = (
        sql.SQL("CREATE SCHEMA {}").format(name),
        sql.SQL("CREATE TABLE {} ({})").format(target, columns),
        sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
            name, sql.Literal(password)
        ),
        sql.SQL("GRANT USAGE ON SCHEMA {0} TO {0}").format(name),
        sql.SQL("GRANT SELECT ON {} TO {}").format(target, name),
    )
    with psycopg.connect(owner) as connection:
        for command in commands:
            connection.execute(command)
        copy_rows(connection, target, table)


def drop_schema(owner: str, schema: str) -> None:
    """Delete a schema with its table and its login."""
    name = sql.Identifier(schema)
    with psycopg.connect(owner) as connection:
        connection.execute(
            sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(name)
        )
        connection.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(name))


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
