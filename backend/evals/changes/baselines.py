"""Two systems without a model: the floor, and a set of fixed rules."""

from datetime import date, datetime, timedelta

from app.core.run import Run
from app.company.database import Database
from evals.changes.build import CaseView
from evals.changes.cases import WEEKS_SHOWN
from evals.changes.measure import Change, measure_change

NOTE_DAYS = 10
WORKDAYS = 5
SMALLEST_FULL_LOAD = 0.95


def answer(verdict: str, cause: str) -> dict:
    """Build a report with only the two fields that are scored."""
    return {"verdict": verdict, "cause": cause}


UNKNOWN = answer("not_enough_evidence", "unknown")
NORMAL = answer("normal", "none")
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


def always_unknown(view: CaseView, run: Run) -> dict:
    """Say for every case that the evidence is not enough."""
    return UNKNOWN


def fixed_rules(view: CaseView, run: Run) -> dict:
    """Measure, then trust the load records, then look for key words."""
    change = measure(view)
    if change is None:
        return UNKNOWN
    if change.is_normal:
        return NORMAL
    return check_records(view) or search_notes(view)


def measure(view: CaseView) -> Change | None:
    """Compare the week with the weeks before, or return None."""
    first_week = view.week - timedelta(weeks=WEEKS_SHOWN - 1)
    totals = {
        first_week + timedelta(weeks=number): week_total(
            view.sources.analyst, view, first_week + timedelta(weeks=number)
        )
        for number in range(WEEKS_SHOWN)
    }
    return measure_change(totals, first_week, view.week)


def week_total(database: Database, view: CaseView, week: date) -> float:
    """Add up one week of sales for the part in the question."""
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


def check_records(view: CaseView) -> dict | None:
    """Look for a fault in the load records of the five workdays.

    Returns:
        The answer the records point to, or None when they look right.
    """
    last_day = view.week + timedelta(days=WORKDAYS - 1)
    values = {"first": view.week, "last": last_day}
    records = view.sources.checker.query(RECORDS_QUERY, values).rows
    if len(records) < WORKDAYS:
        return UNKNOWN
    for _, expected, loaded in records:
        if expected is None:
            return UNKNOWN
        if loaded > expected:
            return answer("data", "repeated_load")
        if loaded == 0 and expected > 0:
            return answer("data", "late_load")
        if loaded < expected * SMALLEST_FULL_LOAD:
            return answer("data", "incomplete_load")
    return None


def search_notes(view: CaseView) -> dict:
    """Name a business cause when the recent notes point to only one."""
    causes = {
        cause
        for text in recent_notes(view)
        for cause, words in WORDS.items()
        if any(word in text.lower() for word in words)
    }
    if len(causes) != 1:
        return UNKNOWN
    return answer("business", causes.pop())


def recent_notes(view: CaseView) -> list[str]:
    """Read the notes from shortly before the week, or later."""
    earliest = view.week - timedelta(days=NOTE_DAYS)
    return [
        path.read_text()
        for path in sorted(view.sources.company.documents.glob("*.md"))
        if datetime.fromisoformat(path.name[:10]).date() >= earliest
    ]
