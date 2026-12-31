"""Check how a saved total becomes a row on the scores page."""

from evals.scores_page import PAYMENTS, write_row

TOTAL = {
    "right": 0.7,
    "right_every_time": 0.5,
    "average_tokens": 110_290,
    "average_seconds": 102,
}


def test_a_row_holds_the_scores_and_the_cost() -> None:
    row = write_row(PAYMENTS, "Team", TOTAL)
    assert row == {"system": "Team", "values": ["70%", "50%", "110k", "102 s"]}


def test_a_system_without_a_model_uses_no_tokens() -> None:
    row = write_row(PAYMENTS, "Always zero", TOTAL | {"average_tokens": 0})
    assert "none" in row["values"]
