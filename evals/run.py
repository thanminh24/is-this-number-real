"""Run one system on the development questions of one part.

Every run is saved. Start the same label again to continue where it stopped.
"""

import argparse
import json
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from capstone.agents import single, team
from capstone.agents.loop import AgentError
from capstone.agents.run import Run
from capstone.model_client import ModelClient, ModelError
from capstone.settings import load_model_settings
from evals.changes.baselines import always_unknown, fixed_rules
from evals.changes.part import ChangeCases
from evals.dabstep.part import PaymentQuestions
from evals.parts import System, Task, average

RUNS_FOLDER = Path(__file__).resolve().parents[1] / "runs"
AT_ONCE = 4
PARTS = {"changes": ChangeCases(), "payments": PaymentQuestions()}
SYSTEMS: dict[str, dict[str, System]] = {
    "changes": {
        "always-unknown": always_unknown,
        "fixed-rules": fixed_rules,
        "single": lambda view, run: single.explain_change(
            view.question, view.sources, run
        ),
        "team": lambda view, run: team.explain_change(
            view.question, view.sources, run
        ),
    },
    "payments": {
        "single": lambda view, run: single.answer_question(
            view.question, view.sources, run
        ),
        "team": lambda view, run: team.answer_question(
            view.question, view.sources, run
        ),
    },
}
WITHOUT_MODEL = ("always-unknown", "fixed-rules")


class NoModel:
    """Stands in for the model in systems that never ask one."""

    model_name = "none"


@dataclass(frozen=True)
class Experiment:
    """One system on one part, with the folder that keeps its runs."""

    part: ChangeCases | PaymentQuestions
    system: System
    client: ModelClient | NoModel
    folder: Path
    times: int

    def run_task(self, task: Task) -> list[dict]:
        """Read the saved runs of a task, and make the missing ones."""
        paths = [
            self.folder / f"{task.name}-{number}.json"
            for number in range(1, self.times + 1)
        ]
        missing = [path for path in paths if not path.exists()]
        if missing:
            with self.part.open(task) as view:
                for path in missing:
                    self.save_one(task, view, path)
        return [json.loads(path.read_text()) for path in paths if path.exists()]

    def save_one(self, task: Task, view: object, path: Path) -> None:
        """Save nothing when the model server fails, so it can be repeated.

        An agent that gives no usable answer has answered wrongly.
        """
        run = Run(self.client)
        try:
            report = self.system(view, run)
        except AgentError as error:
            report = {"error": str(error)}
        except ModelError as error:
            print(f"{path.stem}: model server failed: {error}", flush=True)
            return
        entry = {
            "case_id": task.name,
            "kind": task.kind,
            "question": view.question,
            "report": report,
            **self.part.score(task, report),
            "trace": run.summary(),
        }
        path.write_text(json.dumps(entry, indent=1, default=str) + "\n")
        print(path.stem, entry["score"], flush=True)


def describe_use(entries: Iterable[dict]) -> dict:
    """Show time and tokens, with the highest use beside the average."""
    traces = [entry["trace"] for entry in entries]
    tokens = sorted(
        trace["input_tokens"] + trace["output_tokens"] for trace in traces
    )
    return {
        "average_seconds": round(average(item["seconds"] for item in traces)),
        "average_tokens": round(average(tokens)),
        "tokens_90th_percentile": tokens[int(0.9 * (len(tokens) - 1))],
        "most_tokens": tokens[-1],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=PARTS)
    parser.add_argument("system")
    parser.add_argument("label", help="Name of the folder for the runs")
    parser.add_argument("--times", type=int, default=3)
    parser.add_argument("--first", type=int, help="Only the first questions")
    chosen = parser.parse_args()
    if chosen.system not in SYSTEMS[chosen.part]:
        parser.error(f"systems: {', '.join(SYSTEMS[chosen.part])}")
    needs_model = chosen.system not in WITHOUT_MODEL
    folder = RUNS_FOLDER / chosen.part / chosen.label
    folder.mkdir(parents=True, exist_ok=True)
    experiment = Experiment(
        PARTS[chosen.part],
        SYSTEMS[chosen.part][chosen.system],
        ModelClient(load_model_settings()) if needs_model else NoModel(),
        folder,
        chosen.times,
    )
    tasks = experiment.part.load()[: chosen.first]
    with ThreadPoolExecutor(AT_ONCE) as pool:
        groups = list(pool.map(experiment.run_task, tasks))
    entries = [entry for group in groups for entry in group]
    if not entries:
        parser.exit(1, "No run was saved\n")
    total = {"expected_runs": len(tasks) * chosen.times, "runs": len(entries)}
    total |= experiment.part.summarize(entries) | describe_use(entries)
    text = json.dumps(total, indent=2)
    (folder / "total.json").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
