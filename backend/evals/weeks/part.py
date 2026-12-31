"""Ask about real weeks, where nobody knows the true cause.

No answer can be called right here. Two faults still show: another verdict on
another try, and a cause that cannot move the number in that direction.
"""

from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date

from app.core.changes import ONE_WEEK, Change, Scope, compare_weeks, read_weeks
from app.core.causes import fits_direction
from app.server.live import open_company
from evals.changes.build import CASES_FOLDER
from evals.changes.cases import Scope as Part
from evals.changes.cases import load_cases
from evals.parts import Task, View, average

METRIC = "sales"
FIRST_WEEK, LAST_WEEK = date(2024, 7, 1), date(2025, 12, 15)
PER_DIRECTION = 5
QUESTION = (
    "{label} in the week of Monday {day} look different from the week before."
    " What happened?"
)


def spread(weeks: list[date]) -> list[date]:
    """Take a few weeks, evenly from the first to the last."""
    step = max(len(weeks) // PER_DIRECTION, 1)
    return weeks[::step][:PER_DIRECTION]


def measure_weeks() -> dict[date, Change]:
    """Measure every real week that no test case uses."""
    used = {
        case.week
        for name in ("development", "locked")
        for case in load_cases(CASES_FOLDER / f"{name}.json")
        if case.scope.column is None
    }
    sources = open_company()
    metric = next(m for m in sources.company.metrics if m.name == METRIC)
    changes = {}
    week = FIRST_WEEK
    while week <= LAST_WEEK:
        totals = read_weeks(sources.analyst, Scope(metric, week))
        change = compare_weeks(totals, week)
        if change and week not in used:
            changes[week] = change
        week += ONE_WEEK
    return changes


class RealWeeks:
    """Unusual weeks of the real Iowa sales: five rises and five falls."""

    def load(self) -> list[Task]:
        """Choose the weeks by rule, never by looking at an answer."""
        odd = {
            week: change
            for week, change in measure_weeks().items()
            if not change.is_usual
        }
        rises = [week for week, change in odd.items() if change.change > 0]
        falls = [week for week, change in odd.items() if change.change < 0]
        chosen = sorted(spread(rises) + spread(falls))
        return [
            Task(
                f"{week:%Y%m%d}",
                "rise" if odd[week].change > 0 else "fall",
                odd[week],
            )
            for week in chosen
        ]

    @contextmanager
    def open(self, task: Task) -> Iterator[View]:
        """Lend out the real tables. This company has no notes."""
        week = date.fromisoformat(task.name)
        day = f"{week.day} {week:%B %Y}"
        question = QUESTION.format(label=Part().label, day=day)
        yield View(question, open_company())

    def score(self, task: Task, report: dict) -> dict:
        """Check only that the cause can move the number this way."""
        cause = report.get("cause", "")
        fits = "error" not in report and fits_direction(
            cause, task.truth.change
        )
        return {"score": {"fits": fits, "verdict": report.get("verdict")}}

    def summarize(self, entries: list[dict]) -> dict:
        """Say how often the verdict stays the same over the tries."""
        verdicts: dict[str, set[str]] = {}
        for entry in entries:
            verdict = entry["score"]["verdict"]
            verdicts.setdefault(entry["case_id"], set()).add(verdict)
        causes = Counter(entry["report"].get("cause") for entry in entries)
        return {
            "fits": average(entry["score"]["fits"] for entry in entries),
            "same_verdict_every_time": average(
                len(found) == 1 for found in verdicts.values()
            ),
            "causes": dict(causes),
        }
