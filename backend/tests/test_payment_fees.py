import pytest

from evals.payments.fees import fits_delay, fits_flag, fits_list, fits_range


@pytest.mark.parametrize(
    ("range_text", "value", "expected"),
    [
        (None, 5, True),
        ("<100k", 99_999, True),
        ("<100k", 100_000, False),
        ("100k-1m", 1_000_000, True),
        (">5m", 5_000_000, False),
        ("7.7%-8.3%", 8.0, True),
        (">8.3%", 8.3, False),
    ],
)
def test_range_follows_the_manual(
    range_text: str | None, value: float, expected: bool
) -> None:
    assert fits_range(range_text, value) is expected


@pytest.mark.parametrize(
    ("required", "delay", "expected"),
    [
        (None, "manual", True),
        ("manual", "manual", True),
        ("<3", "2", True),
        ("3-5", "7", False),
        (">5", "7", True),
        ("<3", "immediate", False),
        ("manual", "1", False),
    ],
)
def test_capture_delay(
    required: str | None, delay: str, expected: bool
) -> None:
    assert fits_delay(required, delay) is expected


def test_empty_rule_field_fits_any_value() -> None:
    assert fits_list((), "R")
    assert fits_flag(None, False)
    assert not fits_list(("H",), "R")
    assert not fits_flag(True, False)
