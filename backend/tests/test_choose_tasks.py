"""Check which questions a test run takes."""

import pytest

from evals.parts import Task
from evals.run import choose_tasks

TASKS = [Task(name, "count", None) for name in ("one", "two", "three")]


def test_takes_all_the_first_or_the_named_questions() -> None:
    assert choose_tasks(TASKS, None, None) == TASKS
    assert choose_tasks(TASKS, 2, None) == TASKS[:2]
    assert choose_tasks(TASKS, None, ["three", "one"]) == [TASKS[0], TASKS[2]]


def test_a_wrong_name_stops_the_run() -> None:
    with pytest.raises(ValueError, match="No such question: four"):
        choose_tasks(TASKS, None, ["one", "four"])
