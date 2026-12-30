"""Draft a company.toml from the tables found in a database."""

import json

from app.company.company_file import Tables

DATE_TYPES = ("date", "timestamp")
NUMBER_TYPES = ("numeric", "double", "real", "integer", "bigint", "money")
TEXT_TYPES = ("text", "character")
MAX_GROUPS = 6


def columns_of_type(columns: dict[str, str], types: tuple) -> list[str]:
    """List the columns whose type starts with one of these words."""
    return [
        name
        for name, column_type in columns.items()
        if column_type.startswith(types)
    ]


def draft_metric(table: str, columns: dict[str, str]) -> list[str]:
    """Guess one number for a table. Nothing when it has no date."""
    dates = columns_of_type(columns, DATE_TYPES)
    numbers = columns_of_type(columns, NUMBER_TYPES)
    if not dates:
        return []
    groups = columns_of_type(columns, TEXT_TYPES)[:MAX_GROUPS]
    quoted_number = numbers[-1].replace('"', '""') if numbers else ""
    formula = f'sum("{quoted_number}")' if numbers else "count(*)"
    return [
        f"[metrics.{json.dumps(table)}]",
        'description = "CHECK: say what this number means"',
        f"table = {json.dumps(table)}",
        f"date = {json.dumps(dates[0])}",
        f"formula = {json.dumps(formula)}",
        f"groups = {json.dumps(groups)}",
        "",
    ]


def draft_company(schema: str, tables: Tables) -> str:
    """Guess one number per dated table. The user corrects the guesses."""
    lines = [
        'name = "CHECK: company name"',
        f"schema = {json.dumps(schema)}",
        "notes = []",
        "",
    ]
    for table, columns in tables.items():
        lines.extend(draft_metric(table, columns))
    return "\n".join(lines)
