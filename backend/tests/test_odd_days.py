"""Check how much of a weekly change one odd day explains."""

from datetime import date, timedelta

import pytest

from app.company.company_file import Metric
from app.core.changes import Change, Scope
from app.core.odd_days import Day, weigh_days

WEEK = date(2025, 3, 24)
USUAL = 100.0


def make_scope(formula: str = "sum(price)") -> Scope:
    return Scope(Metric("sales", "Sales", "sales", "day", formula, ()), WEEK)


def make_days(**changed: float) -> list[Day]:
    """Make two weeks of usual days, with other totals for some of them."""
    days = []
    for number in range(14):
        name = f"day_{number}"
        total = changed.get(name, USUAL)
        day = WEEK + timedelta(days=number - 7)
        days.append(Day(day, int(total), USUAL, total, USUAL))
    return days


@pytest.mark.parametrize(
    ("changed", "change", "expected"),
    [
        ({"day_8": 200}, 0.143, "+0.0% instead of +14.3%. A proven fault"),
        ({"day_8": 0}, -0.143, "+0.0% instead of -14.3%. A proven fault"),
        ({"day_1": 0}, 0.167, "+0.0% instead of +16.7%. A proven fault"),
        ({"day_8": 0, "day_9": 0}, -0.286, "This day alone does not explain"),
    ],
)
def test_says_whether_an_odd_day_explains_the_change(
    changed: dict[str, float], change: float, expected: str
) -> None:
    measured = Change(change, low=-0.1, high=0.1)
    lines = weigh_days(make_days(**changed), make_scope(), measured)
    assert len(lines) == len(changed)
    assert all(expected in line for line in lines)


def test_leaves_out_what_makes_no_difference() -> None:
    measured = Change(-0.2, low=-0.1, high=0.1)
    assert weigh_days(make_days(day_8=70), make_scope(), measured) == []


def test_does_not_add_up_the_days_of_an_average() -> None:
    measured = Change(0.143, low=-0.1, high=0.1)
    scope = make_scope("avg(price)")
    assert weigh_days(make_days(day_8=200), scope, measured) == []


def test_survives_an_empty_week_before() -> None:
    changed = {f"day_{number}": 0.0 for number in range(6)}
    days = make_days(**changed)
    empty = [Day(day.date, day.rows, 0, day.total, 0) for day in days[:7]]
    measured = Change(6.0, low=-0.1, high=0.1)
    assert weigh_days(empty + days[7:], make_scope(), measured)
