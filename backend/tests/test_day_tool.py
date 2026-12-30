"""Check the day by day data check on a table with known faults."""

import psycopg
import pytest
from conftest import BikeCompany

from app.company.company_file import Company, Metric
from app.company.database import Database
from app.core.day_tool import NO_RECORD, day_tool
from app.core.tools import Tool, ToolError

VISITS = """
CREATE TABLE IF NOT EXISTS visits AS
SELECT day::date AS visited_on, city, n AS visit_no
FROM generate_series(date '2025-01-06', '2025-03-30', '1 day') AS day,
    unnest(ARRAY['Hue', 'Hanoi']) AS city, generate_series(1, 5) AS n
WHERE extract(isodow FROM day) < 7;
CREATE TABLE IF NOT EXISTS visit_loads AS
SELECT visited_on AS day, count(*)::integer AS loaded
FROM visits GROUP BY 1;
"""
FAULTS = """
INSERT INTO visits SELECT * FROM visits WHERE visited_on = '2025-03-24';
DELETE FROM visits WHERE visited_on = '2025-03-26' AND visit_no > 1;
DELETE FROM visit_loads WHERE day = '2025-03-27';
"""
DAYS_SHOWN = 14
WHOLE = {"metric": "visits", "week": "2025-03-24", "column": "all", "value": ""}


@pytest.fixture(scope="module")
def tool(bike_company: BikeCompany) -> Tool:
    with psycopg.connect(bike_company.owner_address) as owner:
        owner.execute(f"SET search_path = {bike_company.schema}")
        owner.execute(VISITS + FAULTS)
    visits = Metric(
        "visits", "Visits", "visits", "visited_on", "count(*)", ("city",)
    )
    company = Company(
        "Bikes", bike_company.schema, (visits,), (), "visit_loads", None
    )
    owner_login = Database(bike_company.owner_address, bike_company.schema)
    return day_tool(company, owner_login)


def read_day(text: str, day: str) -> list[str]:
    line = next(line for line in text.splitlines() if line.startswith(day))
    return line.split(" | ")[1:]


def test_shows_two_whole_weeks(tool: Tool) -> None:
    lines = tool.run(WHOLE).splitlines()
    days = [line for line in lines if line.startswith("2025-")]
    assert len(days) == DAYS_SHOWN
    assert lines[8].startswith("--- the week in question")


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        ("2025-03-24", ["20", "10", "10", "loaded 10"]),
        ("2025-03-25", ["10", "10", "0", "loaded 10"]),
        ("2025-03-26", ["2", "10", "0", "loaded 10"]),
        ("2025-03-27", ["10", "10", "0", NO_RECORD]),
    ],
)
def test_every_fault_is_visible(
    tool: Tool, day: str, expected: list[str]
) -> None:
    rows, usual, _, copies, record = read_day(tool.run(WHOLE), day)
    assert [rows, usual, copies, record] == expected


def test_a_day_that_is_always_empty_is_not_a_fault(tool: Tool) -> None:
    cells = read_day(tool.run(WHOLE), "2025-03-30")
    assert (cells[0], cells[2]) == ("0", "0.00")
    assert cells[-1].endswith("as usual on a day without rows")


def test_says_how_much_of_the_change_each_odd_day_explains(tool: Tool) -> None:
    lines = [
        line for line in tool.run(WHOLE).splitlines() if line.startswith("If")
    ]
    monday, wednesday = lines
    assert "Mon 2025-03-24 had its usual visits of 10" in monday
    assert "by -13.3% from the week before, instead of +3.3%" in monday
    assert "Wed 2025-03-26" in wednesday
    assert "by +16.7%" in wednesday


def test_does_not_add_up_the_days_of_an_average(
    bike_company: BikeCompany, tool: Tool
) -> None:
    average = Metric(
        "visits", "Visits", "visits", "visited_on", "avg(visit_no)", ("city",)
    )
    company = Company(
        "Bikes", bike_company.schema, (average,), (), "visit_loads", None
    )
    owner_login = Database(bike_company.owner_address, bike_company.schema)
    text = day_tool(company, owner_login).run(WHOLE)
    assert read_day(text, "2025-03-24")
    assert "had its usual" not in text


def test_counts_only_the_part_that_was_asked_for(tool: Tool) -> None:
    text = tool.run(WHOLE | {"column": "city", "value": "Hue"})
    assert read_day(text, "2025-03-25")[:2] == ["5", "5"]


def test_refuses_a_name_that_is_not_in_the_data(tool: Tool) -> None:
    with pytest.raises(ToolError, match="Did you mean: Hue"):
        tool.run(WHOLE | {"column": "city", "value": "hue"})
