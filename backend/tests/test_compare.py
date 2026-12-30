import json
from pathlib import Path

import pytest

from evals import compare
from evals.compare import differences_by_kind, find_range
from evals.parts import right_every_time


def save(folder: Path, name: str, kind: str, is_right: bool) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    case_id = name.rsplit("-", 1)[0]
    entry = {"kind": kind, "case_id": case_id, "score": {"right": is_right}}
    (folder / f"{name}.json").write_text(json.dumps(entry))


def test_averages_runs_of_a_case_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(compare, "RUNS", tmp_path)
    for label, second_run in (("old", False), ("new", True)):
        folder = tmp_path / "payments" / label
        save(folder, "a-1", "day", True)
        save(folder, "a-2", "day", second_run)
        save(folder, "b-1", "month", True)
        (folder / "total.json").write_text("{}")
    result = compare.compare("payments", "old", "new")
    assert (result["old"], result["new"]) == (0.75, 1.0)
    assert result["by_kind"] == {"day": 0.5, "month": 0.0}
    assert not result["clear"]


def test_a_steady_gain_is_clear() -> None:
    low, high = find_range({"day": [0.5, 0.5], "month": [0.5]})
    assert low == high == pytest.approx(0.5)


def test_refuses_different_cases() -> None:
    with pytest.raises(ValueError, match="different cases"):
        differences_by_kind({("day", "a"): 1.0}, {("day", "b"): 1.0})


def test_a_question_counts_only_when_every_try_is_right() -> None:
    entries = [
        {"case_id": name, "score": {"right": is_right}}
        for name, is_right in (("a", True), ("a", True), ("b", True), ("b", 0))
    ]
    assert right_every_time(entries, "right") == pytest.approx(0.5)
