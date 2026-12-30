"""Check the measuring of a weekly change on a small known company."""

from datetime import date, timedelta

import pytest
from conftest import BikeCompany

from app.company.company_file import Company, Metric
from app.company.database import Database
from app.core.change_tool import change_tool
from app.core.changes import compare_weeks, percentile
from app.core.tools import Tool, ToolError

FIRST = date(2025, 1, 6)
WHOLE = {"metric": "rides", "week": "2025-03-05", "column": "all", "value": ""}


def weeks(*totals: float) -> dict[date, float]:
    return {
        FIRST + timedelta(weeks=place): total
        for place, total in enumerate(totals)
    }


@pytest.fixture
def tool(bike_company: BikeCompany) -> Tool:
    ride = Metric(
        "rides", "Rides", "Rides", "Started On", "count(*)", ("city",)
    )
    money = Metric(
        "money", "Money", "Rides", "Started On", "sum(price_paid)", ()
    )
    company = Company(
        "Bikes", bike_company.schema, (ride, money), (), None, None
    )
    reader = Database(bike_company.reader_address, bike_company.schema)
    return change_tool(company, reader)


def test_percentile_falls_between_neighbours() -> None:
    assert percentile([4, 1, 3, 2], 0.5) == pytest.approx(2.5)
    assert percentile([7], 0.9) == pytest.approx(7)


def test_a_large_drop_is_outside_and_a_small_one_inside() -> None:
    earlier = (100, 104, 99, 103, 98, 101)
    last = FIRST + timedelta(weeks=6)
    large = compare_weeks(weeks(*earlier, 60), last)
    small = compare_weeks(weeks(*earlier, 100), last)
    assert (large.is_usual, small.is_usual) == (False, True)


def test_no_change_without_enough_whole_weeks() -> None:
    last = FIRST + timedelta(weeks=6)
    assert compare_weeks(weeks(1, 2, 3, 0, 5, 6, 7), last) is None
    assert compare_weeks(weeks(1, 2, 3), FIRST + timedelta(weeks=2)) is None
    assert compare_weeks({}, last) is None


def test_the_tool_uses_whole_weeks_and_any_day_of_the_week(tool: Tool) -> None:
    text = tool.run(WHOLE)
    lines = text.splitlines()
    assert lines[:2] == ["week_start | rides", "2025-01-06 | 7.00"]
    assert "2025-03-03 | 7.00" in lines
    assert "+0.0%" in text and "INSIDE" in text
    assert "money: 18 before, 18 now" in text
    assert "By city: " in text


def test_the_tool_measures_one_part(tool: Tool) -> None:
    part = {"column": "city", "value": "Hue"}
    lines = tool.run(WHOLE | part).splitlines()
    assert all(float(line.split(" | ")[1]) in (3, 4) for line in lines[1:9])


@pytest.mark.parametrize(
    ("wrong", "problem"),
    [
        ({"metric": "profit"}, "metric must be one of: rides, money"),
        ({"column": "price_paid"}, "column must be one of: all, city"),
        ({"week": "last week"}, "week must be a date"),
        ({"column": "city", "value": "hue"}, "Did you mean: Hue?"),
        ({"column": "city", "value": "Paris"}, "Check the name"),
    ],
)
def test_the_tool_says_what_it_accepts(
    tool: Tool, wrong: dict, problem: str
) -> None:
    with pytest.raises(ToolError, match=problem):
        tool.run(WHOLE | wrong)
