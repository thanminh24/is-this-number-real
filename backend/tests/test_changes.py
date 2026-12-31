"""Check the measuring of a weekly change on a small known company."""

from collections.abc import Iterator
from datetime import date, timedelta

import pytest
from conftest import BikeCompany, connect_as_owner
from scripted_model import ScriptedModel

from app.company.company_file import Company, Metric
from app.company.database import Database
from app.core.change_tool import change_tool, find_measured_change, write_change
from app.core.changes import Change, compare_weeks, percentile
from app.core.reports import check_direction
from app.core.run import Run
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


def test_a_metric_without_the_column_is_left_out(tool: Tool) -> None:
    text = tool.run(WHOLE | {"column": "city", "value": "Hue"})
    assert "money: " not in text


@pytest.mark.parametrize(
    ("formula", "expected"),
    [
        ("sum(price_paid) / count(*)", "Hanoi 2 to 2 (+0)"),
        ("round(sum(price_paid), 2)", "Hanoi 8 to 10 (+2)"),
    ],
)
def test_the_parts_of_a_longer_formula_are_right(
    bike_company: BikeCompany, formula: str, expected: str
) -> None:
    metric = Metric("m", "M", "Rides", "Started On", formula, ("city",))
    company = Company("Bikes", bike_company.schema, (metric,), (), None, None)
    reader = Database(bike_company.reader_address, bike_company.schema)
    text = change_tool(company, reader).run(WHOLE | {"metric": "m"})
    assert expected in text


@pytest.fixture
def sold(bike_company: BikeCompany) -> Iterator[str]:
    """Lend out a table whose date column is called day, with two days gone."""
    schema = bike_company.schema
    with connect_as_owner() as owner:
        owner.execute(f"CREATE TABLE {schema}.sold (day date, amount integer)")
        owner.execute(
            f"INSERT INTO {schema}.sold SELECT date '2025-01-06' + n, 5"
            " FROM generate_series(0, 69) AS n WHERE n NOT IN (64, 65)"
        )
        owner.execute(f"GRANT SELECT ON {schema}.sold TO {schema}")
        yield "sold"
        owner.execute(f"DROP TABLE {schema}.sold")


def test_a_date_column_may_be_called_day(
    bike_company: BikeCompany, sold: str
) -> None:
    metric = Metric("sold", "Sold", sold, "day", "sum(amount)", ())
    company = Company("Shop", bike_company.schema, (metric,), (), None, None)
    reader = Database(bike_company.reader_address, bike_company.schema)
    tool = change_tool(company, reader)
    text = tool.run(WHOLE | {"metric": "sold", "week": "2025-03-10"})
    assert "OUTSIDE" in text
    assert "Unusual day: Tue 2025-03-11 has 0 rows, usually 1." in text


def test_a_rise_cannot_come_from_a_store_that_stopped() -> None:
    run = Run(ScriptedModel())
    text = write_change(Change(0.175, -0.1, 0.12))
    run.keep("lead", "measure_change", {}, text)
    assert find_measured_change(run) == pytest.approx(0.175)
    with pytest.raises(ToolError, match="can only lower it"):
        check_direction("customer_stopped", find_measured_change(run))
    check_direction("price_change", find_measured_change(run))
    check_direction("customer_stopped", None)
