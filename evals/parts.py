"""What the two parts of the tests share."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from capstone.agents.run import Run
from capstone.agents.sources import Sources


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


def average(values: Iterable[float]) -> float:
    numbers = list(values)
    return sum(numbers) / len(numbers) if numbers else 0.0
