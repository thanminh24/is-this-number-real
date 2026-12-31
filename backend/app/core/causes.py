"""Business causes that can move a number in one direction only.

A load fault has no fixed direction: rows that are missing in the week before
make this week look higher.
"""

LOWERS = (
    "customer_stopped",
    "out_of_stock",
    "promotion_ended",
    "local_event",
    "delivery_problem",
)


def fits_direction(cause: str, change: float) -> bool:
    """Say whether a cause in the week itself can explain the change.

    Args:
        cause: One of the causes of a report.
        change: The change against the week before, so 0.2 means 20% more.
    """
    return change <= 0 or cause not in LOWERS
