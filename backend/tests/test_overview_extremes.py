"""Check the highest and lowest values that the program names."""

from app.overview.extremes import count_leaders, name_extremes
from app.overview.grids import OTHERS

MONTHS = (
    ("month", "Shop A", "Shop B", OTHERS),
    [
        ("2025-01", 5.0, 3.0, 90.0),
        ("2025-02", 2.0, 4.0, 80.0),
        ("2025-03", 6.0, "", 70.0),
    ],
)


def test_each_column_gets_its_highest_and_lowest_value() -> None:
    first, second, _ = name_extremes(MONTHS)
    assert first == (
        "Shop A: highest 6.0 in month 2025-03, lowest 2.0 in month 2025-02"
    )
    assert second.endswith("lowest 3.0 in month 2025-01")


def test_a_column_without_numbers_is_left_out() -> None:
    weeks = (("week", "sales", "unusual"), [("2025-01-06", 7, "yes")])
    assert len(name_extremes(weeks)) == 1


def test_the_others_together_never_lead() -> None:
    assert count_leaders(MONTHS).endswith("month: Shop A 2, Shop B 1")
