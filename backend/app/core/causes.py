"""The causes a report may name, and which way each can move a number."""

LOWERS = (
    "customer_stopped",
    "out_of_stock",
    "promotion_ended",
    "local_event",
    "delivery_problem",
    "incomplete_load",
    "late_load",
    "missing_group",
)
RAISES = ("repeated_load", "returns_error")


def fits_direction(cause: str, change: float) -> bool:
    """Say whether a cause in the week itself can explain the change.

    Args:
        cause: One of the causes of a report.
        change: The change against the week before, so 0.2 means 20% more.
    """
    if change > 0:
        return cause not in LOWERS
    return cause not in RAISES
