"""Turn the results into views: weeks, weekdays, usual days and faults."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import fmean, median

from app.core.changes import ONE_WEEK, WEEKS_SHOWN, Change, compare_weeks
from app.core.odd_days import ODD_ABOVE, ODD_BELOW, WEEKS_OF_HISTORY
from app.overview.read import DayCount

BARS = 10
FEWEST_USUAL_ROWS = 20
WEEKDAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)


@dataclass(frozen=True)
class Week:
    """One week and its change, when there is enough history to judge it.

    Attributes:
        start: Its Monday.
        total: What it adds up to.
        change: The change beside the usual range, or None.
    """

    start: date
    total: float
    change: Change | None

    @property
    def distance(self) -> float:
        """How far the change lies outside the usual range, or 0."""
        if self.change is None:
            return 0.0
        change = self.change
        return max(change.low - change.change, change.change - change.high, 0.0)


@dataclass(frozen=True)
class OddDay:
    """A day with far fewer or far more rows than the same weekday before."""

    day: date
    rows: int
    usual_rows: float


def judge_weeks(
    totals: dict[date, float], first: date, last: date
) -> list[Week]:
    """Judge every whole week by the rule that the agents use.

    Args:
        totals: The total of each week, by its Monday.
        first: The first day with data. A week that starts before it is not
            whole, so it is left out.
        last: The last day with data. The same holds for a week that ends
            after it.
    """
    whole = {
        week: total
        for week, total in totals.items()
        if week >= first and week + ONE_WEEK - timedelta(days=1) <= last
    }
    return [
        Week(week, total, compare_weeks(look_back(whole, week), week))
        for week, total in sorted(whole.items())
    ]


def look_back(totals: dict[date, float], week: date) -> dict[date, float]:
    """Keep as many earlier weeks as the agents compare with."""
    oldest = week - ONE_WEEK * (WEEKS_SHOWN - 1)
    return {
        item: total for item, total in totals.items() if oldest <= item <= week
    }


def average_weekdays(days: list[DayCount]) -> list[tuple[str, float]]:
    """Return the average total of each weekday, from Monday to Sunday."""
    totals: dict[int, list[float]] = defaultdict(list)
    for item in days:
        totals[item.day.weekday()].append(item.total)
    return [
        (name, fmean(totals[place]))
        for place, name in enumerate(WEEKDAYS)
        if totals[place]
    ]


def spread_days(days: list[DayCount]) -> list[tuple[float, float, int]]:
    """Count the days in equal steps between the lowest and highest total.

    Returns:
        The start, the end and the number of days of each step.
    """
    totals = [item.total for item in days]
    if not totals or min(totals) == max(totals):
        return []
    lowest = min(totals)
    size = (max(totals) - lowest) / BARS
    counts = [0] * BARS
    for total in totals:
        counts[min(int((total - lowest) / size), BARS - 1)] += 1
    return [
        (lowest + size * place, lowest + size * (place + 1), count)
        for place, count in enumerate(counts)
    ]


def find_odd_days(days: list[DayCount]) -> list[OddDay]:
    """Find days with an unusual number of rows, also days without any."""
    if not days:
        return []
    rows = {item.day: item.rows for item in days}
    first, last = days[0].day, days[-1].day
    found = []
    for number in range((last - first).days + 1):
        day = first + timedelta(days=number)
        earlier = [
            rows.get(day - ONE_WEEK * back, 0)
            for back in range(1, WEEKS_OF_HISTORY + 1)
            if day - ONE_WEEK * back >= first
        ]
        if len(earlier) < WEEKS_OF_HISTORY:
            continue
        usual, count = median(earlier), rows.get(day, 0)
        is_usual = usual * ODD_BELOW <= count <= usual * ODD_ABOVE
        if max(usual, count) >= FEWEST_USUAL_ROWS and not is_usual:
            found.append(OddDay(day, count, usual))
    return found
