"""Check that an empty result names what does not exist."""

import pytest

from app.company.database import Database
from app.core.tools import Tool, ToolError, sql_tool
from app.core.wrong_names import check_names, is_empty
from conftest import BikeCompany

COUNT = 'SELECT count(*) FROM "Rides" WHERE '


@pytest.fixture
def tool(bike_company: BikeCompany) -> Tool:
    reader = Database(bike_company.reader_address, bike_company.schema)
    return check_names(sql_tool("query_data", "", reader), reader)


@pytest.mark.parametrize(
    "condition", ["city = 'hue'", "city = 'Hue city'", "city LIKE '%HUE%'"]
)
def test_a_name_that_comes_close_is_shown(tool: Tool, condition: str) -> None:
    with pytest.raises(ToolError, match="come close: 'Hue'"):
        tool.run({"query": COUNT + condition})


def test_a_name_that_nothing_resembles_is_called_unknown(tool: Tool) -> None:
    text = tool.run({"query": f"{COUNT}city = 'Paris'"})
    assert "No row has city 'Paris'" in text


@pytest.mark.parametrize(
    "condition",
    [
        "city = 'Hue'",
        "city ILIKE '%hue%' AND price_paid > 100",
        "city = 'Hue' AND \"Started On\" = '2030-01-01'",
    ],
)
def test_a_true_answer_stays_as_it_is(tool: Tool, condition: str) -> None:
    text = tool.run({"query": COUNT + condition})
    assert text.startswith("count\n")
    assert "No row" not in text


def test_zeros_and_empty_cells_are_an_empty_result() -> None:
    assert is_empty("a | b\nNone | 0")
    assert is_empty("a\n(no rows)")
    assert not is_empty("a | b\nNone | 3")
