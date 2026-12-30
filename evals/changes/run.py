"""Run a system on the development cases and save its answers."""

import argparse
import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from evals.changes.baselines import always_unknown, fixed_rules
from evals.changes.build import CASES_FOLDER, CaseView, open_case
from evals.changes.cases import Case, load_cases
from evals.changes.score import (
    Answer,
    CaseScore,
    SetScore,
    score_case,
    score_set,
)
from examples.iowa.load import OWNER_ADDRESS

RUNS_FOLDER = Path(__file__).resolve().parents[2] / "runs" / "changes"
CASES_AT_ONCE = 3
System = Callable[[CaseView], Answer]
SYSTEMS: dict[str, System] = {
    "always-unknown": always_unknown,
    "fixed-rules": fixed_rules,
}


def answer_case(system: System, case: Case) -> CaseScore:
    with open_case(OWNER_ADDRESS, case) as view:
        return score_case(case, system(view))


def run_set(system: System, cases: list[Case]) -> list[CaseScore]:
    with ThreadPoolExecutor(CASES_AT_ONCE) as pool:
        return list(pool.map(lambda case: answer_case(system, case), cases))


def save_run(name: str, scores: list[CaseScore], total: SetScore) -> Path:
    RUNS_FOLDER.mkdir(parents=True, exist_ok=True)
    path = RUNS_FOLDER / f"{datetime.now():%Y%m%d-%H%M%S}-{name}.json"
    entry = {
        "system": name,
        "set": "development",
        "total": asdict(total),
        "cases": [asdict(score) for score in scores],
    }
    path.write_text(json.dumps(entry, indent=2) + "\n")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("system", choices=SYSTEMS)
    name = parser.parse_args().system
    cases = load_cases(CASES_FOLDER / "development.json")
    scores = run_set(SYSTEMS[name], cases)
    total = score_set(scores)
    print(json.dumps(asdict(total), indent=2))
    print(save_run(name, scores, total))


if __name__ == "__main__":
    main()
