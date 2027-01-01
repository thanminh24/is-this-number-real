"""Check how saved totals become a row on the scores page."""

from evals.scores_page import PAYMENTS, Totals, write_row

LOCKED = {
    "right": 0.6,
    "right_every_time": 0.4,
    "average_tokens": 144_543,
    "average_seconds": 118,
}
PRACTICE = LOCKED | {"right": 0.7, "right_every_time": 0.5}


def test_a_row_holds_both_scores_and_the_locked_cost() -> None:
    row = write_row(PAYMENTS, "Team", Totals(LOCKED, PRACTICE))
    values = ["60% (70%)", "40% (50%)", "145k", "118 s"]
    assert row == {"system": "Team", "values": values}


def test_a_system_without_a_model_uses_no_tokens() -> None:
    free = LOCKED | {"average_tokens": 0}
    row = write_row(PAYMENTS, "Always zero", Totals(free, PRACTICE))
    assert "none" in row["values"]
