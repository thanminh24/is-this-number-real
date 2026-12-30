"""Two systems without a model: the floor, and a set of fixed rules."""

from datetime import date, datetime, timedelta

from capstone.database import Database
from evals.changes.build import CaseView
from evals.changes.cases import WEEKS_SHOWN
from evals.changes.measure import Change, measure_change
from evals.changes.score import Answer

NOTE_DAYS = 10
WORKDAYS = 5
SMALLEST_FULL_LOAD = 0.95
UNKNOWN = Answer("not_enough_evidence", "unknown")
NORMAL = Answer("normal", "none")
WORDS = {
    "customer_stopped": ("closed the shop", "no orders will", "stop buying"),
    "price_change": ("price", "costs"),
    "out_of_stock": ("stock",),
    "promotion_ended": ("offer", "discount", "promotion"),
    "local_event": ("flood", "storm", "emergency"),
    "delivery_problem": ("strike", "deliver"),
}
RECORDS_QUERY = """
SELECT sales_day, rows_expected, rows_loaded FROM load_records
WHERE sales_day BETWEEN %(first)s AND %(last)s
"""


def always_unknown(view: CaseView) -> Answer:
    return UNKNOWN


def fixed_rules(view: CaseView) -> Answer:
    """Measure, then trust the load records, then look for key words."""
    change = measure(view)
    if change is None:
        return UNKNOWN
    if change.is_normal:
        return NORMAL
    return check_records(view) or search_notes(view)


def measure(view: CaseView) -> Change | None:
    first_week = view.week - timedelta(weeks=WEEKS_SHOWN - 1)
    totals = {
        first_week + timedelta(weeks=number): week_total(
            view.analyst, view, first_week + timedelta(weeks=number)
        )
        for number in range(WEEKS_SHOWN)
    }
    return measure_change(totals, first_week, view.week)


def week_total(database: Database, view: CaseView, week: date) -> float:
    column = view.scope.column
    scope = f"{column} = %(value)s" if column else "true"
    result = database.query(
        f"SELECT coalesce(sum(amount), 0) FROM sales WHERE {scope}"
        " AND ordered_on BETWEEN %(first)s AND %(last)s",
        {
            "value": view.scope.value,
            "first": week,
            "last": week + timedelta(days=6),
        },
    )
    return float(result.rows[0][0])


def check_records(view: CaseView) -> Answer | None:
    last_day = view.week + timedelta(days=WORKDAYS - 1)
    values = {"first": view.week, "last": last_day}
    records = view.checker.query(RECORDS_QUERY, values).rows
    if len(records) < WORKDAYS:
        return UNKNOWN
    for _, expected, loaded in records:
        if expected is None:
            return UNKNOWN
        if loaded > expected:
            return Answer("data", "repeated_load")
        if loaded == 0 and expected > 0:
            return Answer("data", "late_load")
        if loaded < expected * SMALLEST_FULL_LOAD:
            return Answer("data", "incomplete_load")
    return None


def search_notes(view: CaseView) -> Answer:
    causes = {
        cause
        for text in recent_notes(view)
        for cause, words in WORDS.items()
        if any(word in text.lower() for word in words)
    }
    if len(causes) != 1:
        return UNKNOWN
    return Answer("business", causes.pop())


def recent_notes(view: CaseView) -> list[str]:
    earliest = view.week - timedelta(days=NOTE_DAYS)
    return [
        path.read_text()
        for path in sorted((view.folder / "documents").glob("*.md"))
        if datetime.fromisoformat(path.name[:10]).date() >= earliest
    ]
