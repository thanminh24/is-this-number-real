"""Check the finished case sets for balance, overlap and leaks."""

import re
from collections import Counter

import pytest

from evals.changes.build import CASES_FOLDER
from capstone.agents.reports import VERDICTS
from evals.changes.cases import Case, load_cases
from evals.changes.kinds import SETS

FILES = {name: CASES_FOLDER / f"{name}.json" for name in SETS}
SIZES = {"development": 24, "locked": 48}
GIVEAWAYS = re.compile(r"\b(plant\w*|verdict|evidence|locked|test case)\b")

pytestmark = pytest.mark.skipif(
    not all(path.exists() for path in FILES.values()),
    reason="run: uv run python -m evals.changes.make development, then locked",
)


@pytest.fixture(scope="module")
def sets() -> dict[str, list[Case]]:
    return {name: load_cases(path) for name, path in FILES.items()}


@pytest.mark.parametrize("name", SETS)
def test_set_is_complete_and_balanced(
    sets: dict[str, list[Case]], name: str
) -> None:
    cases = sets[name]
    verdicts = Counter(case.verdict for case in cases)
    assert len({case.case_id for case in cases}) == SIZES[name]
    assert set(verdicts.values()) == {SIZES[name] // len(VERDICTS)}


def test_sets_share_no_kind_part_or_place(
    sets: dict[str, list[Case]],
) -> None:
    development, locked = sets["development"], sets["locked"]
    for shared in (
        {case.kind for case in development} & {case.kind for case in locked},
        {case.scope for case in development if case.scope.column}
        & {case.scope for case in locked},
        {(case.scope, case.week) for case in development}
        & {(case.scope, case.week) for case in locked},
    ):
        assert shared == set()


@pytest.mark.parametrize("name", SETS)
def test_nothing_shown_gives_the_truth_away(
    sets: dict[str, list[Case]], name: str
) -> None:
    for case in sets[name]:
        shown = " ".join([case.question, *(note.text for note in case.notes)])
        shown = shown.lower()
        assert case.kind not in shown
        assert GIVEAWAYS.search(shown) is None
        assert "{" not in shown


@pytest.mark.parametrize("name", SETS)
def test_change_matches_the_verdict(
    sets: dict[str, list[Case]], name: str
) -> None:
    for case in sets[name]:
        if "change" not in case.facts:
            assert case.kind == "no_week_before"
            continue
        low, high = case.facts["usual_low"], case.facts["usual_high"]
        is_normal = low <= case.facts["change"] <= high
        assert is_normal == (case.verdict == "normal"), case.case_id
