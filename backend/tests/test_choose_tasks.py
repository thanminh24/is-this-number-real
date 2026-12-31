"""Check which questions a test run takes."""

from pathlib import Path

import pytest

from evals.parts import Task
from evals.run import check_label, choose_tasks

TASKS = [Task(name, "count", None) for name in ("one", "two", "three")]


def test_takes_all_the_first_or_the_named_questions() -> None:
    assert choose_tasks(TASKS, None, None) == TASKS
    assert choose_tasks(TASKS, 2, None) == TASKS[:2]
    assert choose_tasks(TASKS, None, ["three", "one"]) == [TASKS[0], TASKS[2]]


def test_a_wrong_name_stops_the_run() -> None:
    with pytest.raises(ValueError, match="No such question: four"):
        choose_tasks(TASKS, None, ["one", "four"])


def test_a_label_keeps_to_one_system_and_version(tmp_path: Path) -> None:
    settings = {"system": "team", "model": "m", "code": "a", "scorer": "b"}
    check_label(tmp_path, settings)
    check_label(tmp_path, settings | {"tries": 3})
    with pytest.raises(SystemExit, match="another system, code"):
        check_label(tmp_path, settings | {"system": "single", "code": "c"})
