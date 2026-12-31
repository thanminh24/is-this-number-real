"""Check the overview: what it counts, and what it calls unusual."""

from dataclasses import replace
from datetime import date, timedelta

import pytest
from conftest import BikeCompany, connect_as_owner, open_page

from app.company.company_file import Company, Metric
from app.company.database import Database
from app.core.sources import Sources
from app.core.tools import ToolError
from app.overview.build import NoNumberError, build_overview
from app.overview.graphs import Found, adds_up, draw_graphs
from app.overview.grids import average_over_time, spread_values, start_of
from app.overview.read import DayCount, Parts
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


def find_graph(overview: dict, shape: str) -> dict:
    return next(
        graph for graph in overview["graphs"] if graph["shape"] == shape
    )


def make_days(count: int) -> list[DayCount]:
    return [
        DayCount(MONDAY + timedelta(days=n), 1, float(n)) for n in range(count)
    ]


def test_counts_the_whole_table(sources: Sources) -> None:
    overview = build_overview(sources)
    assert (overview["rows"], overview["total"]) == (RIDES, RIDES * PRICE)
    assert overview["first"] == date(2025, 1, 2)
    parts = find_graph(overview, "parts")
    assert parts["total"] == RIDES * PRICE
    assert parts["rows"] == [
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
        ("parts_over_time", "city", " | Hanoi | Hue"),
        ("weekdays", "none", "Monday | 2.5"),
        ("weekdays_over_time", "none", "2025-01-06 | 2.5"),
        ("weekday_spread", "none", "weekday | 0% | 5% | 10%"),
        ("quality", "none", "repeated rows | 0"),
    ],
)
def test_the_chat_can_look_from_every_side(
    sources: Sources, view: str, column: str, expected: str
) -> None:
    (tool,) = explore_tool(sources.company, sources.analyst)
    text = tool.run({"metric": "money", "view": view, "column": column})
    assert expected in text


def test_the_mix_adds_up_to_the_whole(sources: Sources) -> None:
    mix = find_graph(build_overview(sources), "mix")
    assert [name for name, _ in mix["rows"]] == ["Hanoi", "Hue"]
    assert sum(sum(values) for _, values in mix["rows"]) == RIDES * PRICE


def test_averages_are_never_shares_of_a_whole(sources: Sources) -> None:
    average = replace(METRIC, formula="avg(price_paid)")
    company = replace(sources.company, metrics=(average,))
    overview = build_overview(replace(sources, company=company))
    assert find_graph(overview, "parts")["total"] is None
    assert "mix" not in {graph["shape"] for graph in overview["graphs"]}


def test_parts_below_zero_are_never_shares_of_a_whole() -> None:
    rows = [("sold", 12.0), ("returned", -2.0)]
    assert not adds_up(Parts("kind", 2, rows, 10.0, -2.0), 10.0)
    assert adds_up(Parts("kind", 2, [("a", 10.0)], 10.0, 0.0), 10.0)


@pytest.mark.parametrize(
    ("days", "shapes"),
    [
        (1, []),
        (7, ["weekdays"]),
        (30, ["weekdays", "steps"]),
        (90, ["calendar", "spread", "steps"]),
    ],
)
def test_the_graphs_follow_the_data(days: int, shapes: list[str]) -> None:
    found = Found(1.0, make_days(days), [])
    graphs = draw_graphs(None, found)
    assert [graph["shape"] for graph in graphs] == shapes


def test_a_weekday_without_data_stays_empty() -> None:
    days = [day for day in make_days(21) if day.day != MONDAY + WEEK]
    grid = average_over_time(days, "week")
    assert grid.rows[0] == ("Monday", [0.0, None, 14.0])


def test_the_spread_runs_from_the_lowest_to_the_highest() -> None:
    edges = spread_values([float(value) for value in range(101)])
    assert edges == [float(value) for value in range(0, 101, 5)]


@pytest.mark.parametrize(
    ("day", "period", "start"),
    [
        (date(2025, 5, 15), "week", date(2025, 5, 12)),
        (date(2025, 5, 15), "month", date(2025, 5, 1)),
        (date(2025, 5, 15), "quarter", date(2025, 4, 1)),
        (date(2025, 5, 15), "year", date(2025, 1, 1)),
    ],
)
def test_finds_the_start_of_a_period(
    day: date, period: str, start: date
) -> None:
    assert start_of(day, period) == start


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
