"""What the two parts of the tests share."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from app.core.run import Run
from app.core.sources import Sources


@dataclass(frozen=True)
class Task:
    """One question. truth holds the case or question with its answer."""

    name: str
    kind: str
    truth: object


@dataclass(frozen=True)
class View:
    """Everything a system may use to answer. It holds no truth."""

    question: str
    sources: Sources


System = Callable[[View, Run], dict]
MEASURES = {"changes": "right_verdict", "payments": "right"}


def average(values: Iterable[float]) -> float:
    """Return the average, or 0 when there is nothing to average."""
    numbers = list(values)
    return sum(numbers) / len(numbers) if numbers else 0.0


def right_every_time(entries: Iterable[dict], measure: str) -> float:
    """Return the share of questions with a right answer in every repeat.

    The average hides a system that is right on some tries only. Nobody can
    rely on such an answer.

    Args:
        entries: The saved runs, with all repeats of each question.
        measure: The name of the score that says a run was right.
    """
    tries: dict[str, list[bool]] = {}
    for entry in entries:
        is_right = entry["score"][measure]
        tries.setdefault(entry["case_id"], []).append(is_right)
    return average(all(results) for results in tries.values())
