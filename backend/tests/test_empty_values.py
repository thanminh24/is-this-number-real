"""Check the question about rows that a query leaves out by accident."""

import pytest

from app.core.empty_values import find_left_out

GAPS = {"fares": {"zone", "cards"}, "trips": set()}


@pytest.mark.parametrize(
    ("condition", "left_out"),
    [
        ("zone = 'A'", ["zone"]),
        ("f.zone IN ('A', 'B')", ["zone"]),
        ("t.zone = f.zone AND 'gold' = ANY(f.cards)", ["cards", "zone"]),
        ("\"zone\" LIKE 'A%'", ["zone"]),
        ("zone = 'A' OR zone IS NULL", []),
        ("COALESCE(zone, 'A') = 'A'", []),
        ("'gold' = ANY(cards) OR cards = '{}'", []),
        ("'gold' = ANY(cards) OR cardinality(cards) = 0", []),
        ("cards IS NULL OR array_length(cards, 1) = 0", ["cards"]),
        ("'gold' = ANY(cards) OR array_length(cards, 1) IS NULL", []),
        ("price = 3", []),
    ],
)
def test_names_the_columns_whose_empty_rows_are_lost(
    condition: str, left_out: list[str]
) -> None:
    query = f"SELECT price FROM fares f WHERE {condition}"
    assert find_left_out(query, GAPS) == left_out


def test_a_table_that_is_not_read_does_not_count() -> None:
    assert find_left_out("SELECT 1 FROM trips WHERE zone = 'A'", GAPS) == []
