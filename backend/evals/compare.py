"""Compare two saved sets of runs, case by case.

The range comes from drawing whole kinds again and again, because cases of one
kind tend to succeed or fail together.
"""

import argparse
import json
import random
from pathlib import Path

from evals.parts import MEASURES, average
from app.settings import RUNS

DRAWS = 10_000
SEED = 11
LOW, HIGH = 0.025, 0.975


def load_cases(folder: Path, measure: str) -> dict[tuple[str, str], float]:
    """Average the runs of each case first."""
    scores: dict[tuple[str, str], list[bool]] = {}
    for path in sorted(folder.glob("*-[0-9]*.json")):
        entry = json.loads(path.read_text())
        key = (entry["kind"], entry["case_id"])
        scores.setdefault(key, []).append(entry["score"][measure])
    return {key: average(values) for key, values in scores.items()}


def differences_by_kind(
    first: dict[tuple[str, str], float], second: dict[tuple[str, str], float]
) -> dict[str, list[float]]:
    """Subtract the scores case by case, grouped by kind.

    Raises:
        ValueError: The two sets hold different cases.
    """
    if first.keys() != second.keys():
        raise ValueError("The two sets hold different cases")
    groups: dict[str, list[float]] = {}
    for key, score in second.items():
        groups.setdefault(key[0], []).append(score - first[key])
    return groups


def find_range(groups: dict[str, list[float]]) -> tuple[float, float]:
    """Return the middle 95% of the average difference."""
    chance = random.Random(SEED)
    kinds = list(groups.values())
    draws = sorted(
        average(
            value
            for group in chance.choices(kinds, k=len(kinds))
            for value in group
        )
        for _ in range(DRAWS)
    )
    return draws[int(LOW * DRAWS)], draws[int(HIGH * DRAWS)]


def compare(part: str, first: str, second: str) -> dict:
    """Compare two labels of one part.

    Returns:
        Both scores, their difference with its range, and the difference per
        kind. The difference is clear when its range leaves out zero.
    """
    folder, measure = RUNS / part, MEASURES[part]
    before = load_cases(folder / first, measure)
    after = load_cases(folder / second, measure)
    groups = differences_by_kind(before, after)
    low, high = find_range(groups)
    return {
        first: round(average(before.values()), 3),
        second: round(average(after.values()), 3),
        "difference": round(
            average(after.values()) - average(before.values()), 3
        ),
        "range": [round(low, 3), round(high, 3)],
        "clear": low > 0 or high < 0,
        "by_kind": {
            kind: round(average(values), 2) for kind, values in groups.items()
        },
    }


def main() -> None:
    """Print the comparison of two saved sets of runs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=MEASURES)
    parser.add_argument("first")
    parser.add_argument("second")
    chosen = parser.parse_args()
    result = compare(chosen.part, chosen.first, chosen.second)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
