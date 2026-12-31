"""Check the overview: what it counts, and what it calls unusual."""

from datetime import date, timedelta

import pytest
from conftest import BikeCompany, connect_as_owner, open_page

from app.company.company_file import Company, Metric
from app.company.database import Database
from app.core.sources import Sources
from app.core.tools import ToolError
from app.overview.build import NoNumberError, build_overview
from app.overview.read import DayCount
from app.overview.tool import explore_tool
from app.overview.views import find_odd_days, judge_weeks, spread_days
from app.server.api import Folders, create_app
from app.server.live import LiveRunner

MONDAY = date(2025, 1, 6)
WEEK = timedelta(weeks=1)
RIDES, PRICE = 120, 2.5
USUAL, FEW = 100, 10
SHORT, GONE = 60, 70
NOT_FOUND = 404
METRIC = Metric(
    "money", "Money paid", "Rides", "Started On", "sum(price_paid)", ("city",)
)


@pytest.fixture
def sources(bike_company: BikeCompany) -> Sources:
    company = Company("Bikes", bike_company.schema, (METRIC,), (), None, None)
    reader = Database(bike_company.reader_address, bike_company.schema)
    return Sources(company, reader)


def test_counts_the_whole_table(sources: Sources) -> None:
    overview = build_overview(sources)
    assert (overview["rows"], overview["total"]) == (RIDES, RIDES * PRICE)
    assert overview["first"] == date(2025, 1, 2)
    assert overview["parts"][0]["largest"] == [
        ("Hanoi", RIDES * PRICE / 2),
        ("Hue", RIDES * PRICE / 2),
    ]
    assert overview["quality"]["copies"] == 0
    assert overview["quality"]["empty"] == {}


def test_leaves_out_weeks_that_are_not_whole(sources: Sources) -> None:
    weeks = build_overview(sources)["weeks"]
    assert weeks[0]["date"] == MONDAY
    assert {week["value"] for week in weeks} == {7 * PRICE}


def test_a_number_that_does_not_exist_is_refused(sources: Sources) -> None:
    with pytest.raises(NoNumberError, match="profit"):
        build_overview(sources, "profit")


def test_marks_only_the_week_that_jumps() -> None:
    totals = {MONDAY + WEEK * n: 100.0 + n % 3 for n in range(12)}
    jump = MONDAY + WEEK * 11
    totals[jump] = 200.0
    weeks = judge_weeks(totals, MONDAY, jump + timedelta(days=6))
    assert max(weeks, key=lambda week: week.distance).start == jump
    assert weeks[0].change is None


def test_finds_a_short_day_and_a_missing_day() -> None:
    days = [
        DayCount(MONDAY + timedelta(days=n), USUAL, 1.0)
        for n in range(80)
        if n != GONE
    ]
    days[SHORT] = DayCount(days[SHORT].day, FEW, 1.0)
    found = [(item.day, item.rows) for item in find_odd_days(days)]
    assert found == [
        (MONDAY + timedelta(days=SHORT), FEW),
        (MONDAY + timedelta(days=GONE), 0),
    ]


def test_every_day_falls_in_one_step() -> None:
    days = [DayCount(MONDAY, 1, float(total)) for total in range(31)]
    steps = spread_days(days)
    assert sum(count for _, _, count in steps) == len(days)
    assert spread_days(days[:1]) == []


@pytest.mark.parametrize(
    ("view", "column", "expected"),
    [
        ("weeks", "none", "2025-01-06 | 17.5"),
        ("parts", "city", "Hue | 150"),
        ("weekdays", "none", "Monday | 2.5"),
        ("quality", "none", "repeated rows | 0"),
    ],
)
def test_the_chat_can_look_from_every_side(
    sources: Sources, view: str, column: str, expected: str
) -> None:
    (tool,) = explore_tool(sources.company, sources.analyst)
    text = tool.run({"metric": "money", "view": view, "column": column})
    assert expected in text


def test_the_chat_can_split_only_by_a_known_column(sources: Sources) -> None:
    (tool,) = explore_tool(sources.company, sources.analyst)
    with pytest.raises(ToolError, match="column must be one of: city"):
        tool.run({"metric": "money", "view": "parts", "column": "password"})


def test_the_page_gets_the_overview(sources: Sources, tmp_path) -> None:
    connect_as_owner().close()
    opened = []

    def open_sources() -> Sources:
        opened.append(True)
        return sources

    folders = Folders(page=tmp_path / "page", chats=tmp_path / "chats")
    runner = LiveRunner(open_sources, chats=folders.chats)
    client = open_page(create_app(folders, runner))
    assert client.get("/api/overview").json()["rows"] == RIDES
    assert client.get("/api/overview").json()["metric"] == "money"
    assert len(opened) == 1
    wrong = client.get("/api/overview", params={"metric": "profit"})
    assert wrong.status_code == NOT_FOUND
