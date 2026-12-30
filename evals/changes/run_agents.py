"""Run an agent system on the development change cases.

Start it again with the same label to continue where it stopped.
"""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

from capstone.agents.briefing import Sources
from capstone.agents.run import Run
from capstone.company import load_company
from capstone.model_client import ModelClient
from capstone.settings import load_model_settings
from evals.agents import AGENT_SYSTEMS, AgentSystem
from evals.changes.build import CASES_FOLDER, CaseView, open_case
from evals.changes.cases import Case, load_cases
from evals.changes.score import Answer, CaseScore, score_case, score_set
from evals.repeat import (
    RUNS_FOLDER,
    describe_use,
    report_or_nothing,
    run_missing,
)
from examples.iowa.load import OWNER_ADDRESS

CASES_AT_ONCE = 4


def answer_once(
    system: AgentSystem, client: ModelClient, case: Case, view: CaseView
) -> dict:
    company = load_company(view.folder / "company.toml")
    sources = Sources(company, view.analyst, view.checker)
    run = Run(client)
    report = report_or_nothing(
        run, lambda run: system.explain_change(view.question, sources, run)
    )
    answer = Answer(report.get("verdict", ""), report.get("cause", ""))
    return {
        "case_id": case.case_id,
        "kind": case.kind,
        "question": view.question,
        "report": report,
        "score": asdict(score_case(case, answer)),
        "trace": run.summary(),
    }


def run_case(
    system: AgentSystem, client: ModelClient, case: Case, options: tuple
) -> list[dict]:
    folder, times = options
    paths = [folder / f"{case.case_id}-{n + 1}.json" for n in range(times)]
    if all(path.exists() for path in paths):
        return [json.loads(path.read_text()) for path in paths]
    with open_case(OWNER_ADDRESS, case) as view:
        return list(
            run_missing(
                folder,
                case.case_id,
                times,
                lambda: answer_once(system, client, case, view),
            )
        )


def to_score(entry: dict) -> CaseScore:
    score = entry["score"]
    return CaseScore(**(score | {"answer": Answer(**score["answer"])}))


def summarize(entries: list[dict]) -> dict:
    """Runs per case are equal, so the plain average weighs cases equally."""
    total = asdict(score_set([to_score(entry) for entry in entries]))
    total["runs"] = total.pop("cases")
    return total | describe_use(entries)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("system", choices=AGENT_SYSTEMS)
    parser.add_argument("label", help="Name of the folder for the runs")
    parser.add_argument("--times", type=int, default=3)
    parser.add_argument("--first", type=int, help="Only the first cases")
    chosen = parser.parse_args()
    system = AGENT_SYSTEMS[chosen.system]
    client = ModelClient(load_model_settings())
    cases = load_cases(CASES_FOLDER / "development.json")[: chosen.first]
    folder: Path = RUNS_FOLDER / "changes" / chosen.label
    options = (folder, chosen.times)
    with ThreadPoolExecutor(CASES_AT_ONCE) as pool:
        groups = pool.map(
            lambda case: run_case(system, client, case, options), cases
        )
        entries = [entry for group in groups for entry in group]
    total = {"expected_runs": len(cases) * chosen.times} | summarize(entries)
    (folder / "total.json").write_text(json.dumps(total, indent=2) + "\n")
    print(json.dumps(total, indent=2))


if __name__ == "__main__":
    main()
