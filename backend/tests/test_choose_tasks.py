"""Check which questions a test run takes."""

from pathlib import Path

import pytest

from evals import versions
from evals.parts import MEASURES, Task
from evals.run import PARTS, SYSTEMS, check_label, choose_tasks, read_choices
from evals.versions import check_locked_run

TASKS = [Task(name, "count", None) for name in ("one", "two", "three")]


def test_takes_all_the_first_or_the_named_questions() -> None:
    assert choose_tasks(TASKS, None, None) == TASKS
    assert choose_tasks(TASKS, 2, None) == TASKS[:2]
    assert choose_tasks(TASKS, None, ["three", "one"]) == [TASKS[0], TASKS[2]]


def test_a_wrong_name_stops_the_run() -> None:
    with pytest.raises(ValueError, match="No such question: four"):
        choose_tasks(TASKS, None, ["one", "four"])


def test_a_label_keeps_to_one_system_and_version(tmp_path: Path) -> None:
    settings = {
        "system": "team",
        "engine": "loop",
        "model": "m",
        "code": "a",
        "scorer": "b",
    }
    check_label(tmp_path, settings)
    check_label(tmp_path, settings | {"tries": 3})
    with pytest.raises(SystemExit, match="another system, code"):
        check_label(tmp_path, settings | {"system": "single", "code": "c"})
    with pytest.raises(SystemExit, match="another engine"):
        check_label(tmp_path, settings | {"engine": "langgraph"})


def test_every_part_has_systems_and_a_measure() -> None:
    assert PARTS.keys() == SYSTEMS.keys() == MEASURES.keys()


def test_a_locked_part_cannot_run_in_pieces(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = ["run", "changes-locked", "team", "x", "--first", "2"]
    monkeypatch.setattr("sys.argv", command)
    with pytest.raises(SystemExit):
        read_choices()


def test_a_locked_run_needs_committed_code_and_the_frozen_questions(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(versions, "find_commit", lambda: "abc-changed")
    with pytest.raises(SystemExit, match="Commit the code"):
        check_locked_run()
    monkeypatch.setattr(versions, "find_commit", lambda: "abc")
    monkeypatch.setattr(versions, "PROJECT", tmp_path)
    monkeypatch.setattr(versions, "FROZEN_SETS", tmp_path / "sums")
    (tmp_path / "sums").write_text(f"{'0' * 64}  cases.json\n")
    (tmp_path / "cases.json").write_text("[]")
    with pytest.raises(SystemExit, match="cases.json changed"):
        check_locked_run()
