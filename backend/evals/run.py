"""Run one system on the questions of one part.

Every run is saved. Start the same label again to continue where it stopped.
The parts that end in -locked are for the final test: run them once.
"""

import argparse
import json
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from app.agents import lead, single
from app.core.engine import read_engine
from app.core.loop import AgentError
from app.core.run import DEFAULT_TOKEN_LIMIT, Run
from app.core.model_client import ModelClient, ModelError
from app.settings import RUNS, load_model_settings
from evals.changes.baselines import always_unknown, fixed_rules
from evals.changes.part import ChangeCases
from evals.payments.part import PaymentQuestions
from evals.payments.rules_first import answer_with_rules
from evals.safety.chat import NEW_WORDINGS, WORDINGS, ChatSafety
from evals.safety.part import SafetyCases
from evals.weeks.part import RealWeeks
from evals.parts import MEASURES, Part, System, Task, average, right_every_time
from evals.versions import check_locked_run, find_versions

AT_ONCE = 4
FIXED = ("system", "engine", "model", "code", "scorer")
PARTS = {
    "changes": ChangeCases(),
    "changes-locked": ChangeCases("locked"),
    "payments": PaymentQuestions(),
    "payments-locked": PaymentQuestions("locked"),
    "safety": SafetyCases(),
    "chat-safety": ChatSafety(WORDINGS),
    "chat-safety-new": ChatSafety(NEW_WORDINGS),
    "weeks": RealWeeks(),
}
EXPLAINERS: dict[str, System] = {
    "single": lambda view, run: single.explain_change(
        view.question, view.sources, run
    ),
    "team": lambda view, run: lead.explain_change(
        view.question, view.sources, run
    ),
}
SYSTEMS: dict[str, dict[str, System]] = {
    "changes": {
        "always-unknown": always_unknown,
        "fixed-rules": fixed_rules,
        **EXPLAINERS,
    },
    "safety": EXPLAINERS,
    "chat-safety": {
        "chat": lambda view, run: single.reply(view.question, view.sources, run)
    },
    "weeks": EXPLAINERS,
    "payments": {
        "always-zero": lambda view, run: {"answer": "0"},
        "single": lambda view, run: single.answer_question(
            view.question, view.sources, run
        ),
        "single-rules-first": answer_with_rules,
        "team": lambda view, run: lead.answer_question(
            view.question, view.sources, run
        ),
    },
}
SYSTEMS |= {
    "chat-safety-new": SYSTEMS["chat-safety"],
    "changes-locked": SYSTEMS["changes"],
    "payments-locked": SYSTEMS["payments"],
}
LOCKED = "-locked"
WITHOUT_MODEL = ("always-unknown", "always-zero", "fixed-rules")


class NoModel:
    """Stands in for the model in systems that never ask one."""

    model_name = "none"


@dataclass(frozen=True)
class Experiment:
    """One system on one part, with the folder that keeps its runs."""

    part: Part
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


def choose_tasks(
    tasks: list[Task], first: int | None, only: list[str] | None
) -> list[Task]:
    """Pick the questions to run, to repeat a few of them many times.

    Args:
        tasks: Every question of the part.
        first: How many to take from the start, or None for all.
        only: The names to take, or None for all.

    Raises:
        ValueError: A name in only does not exist.
    """
    unknown = set(only or ()) - {task.name for task in tasks}
    if unknown:
        raise ValueError(f"No such question: {', '.join(sorted(unknown))}")
    chosen = [task for task in tasks if only is None or task.name in only]
    return chosen[:first]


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


def describe_settings(chosen: argparse.Namespace, model: str) -> dict:
    """List what was fixed, so a score is never shown without it."""
    return {
        "system": chosen.system,
        "engine": read_engine(),
        "model": model,
        "tries": chosen.times,
        "only": chosen.only,
        "token_limit": DEFAULT_TOKEN_LIMIT,
        **find_versions(),
    }


def check_label(folder: Path, settings: dict) -> None:
    """Refuse to mix runs of different systems or versions under one label.

    Args:
        folder: Where the runs of the label are kept.
        settings: What is about to run.

    Raises:
        SystemExit: The label already holds runs that were made differently.
    """
    path = folder / "settings.json"
    if path.exists():
        saved = json.loads(path.read_text())
    elif (folder / "total.json").exists():
        saved = json.loads((folder / "total.json").read_text())["settings"]
    else:
        path.write_text(json.dumps(settings, indent=2) + "\n")
        return
    changed = [name for name in FIXED if saved.get(name) != settings[name]]
    if changed:
        raise SystemExit(
            f"{folder.name} was made with another {', '.join(changed)}."
            " Choose a new label."
        )


def read_choices() -> argparse.Namespace:
    """Read the command line, and stop when a choice does not fit."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=PARTS)
    parser.add_argument("system")
    parser.add_argument("label", help="Name of the folder for the runs")
    parser.add_argument("--times", type=int, default=3)
    parser.add_argument("--first", type=int, help="Only the first questions")
    parser.add_argument("--only", nargs="+", help="Only the questions named")
    chosen = parser.parse_args()
    if chosen.system not in SYSTEMS[chosen.part]:
        parser.error(f"systems: {', '.join(SYSTEMS[chosen.part])}")
    if chosen.part.endswith(LOCKED):
        if chosen.first or chosen.only:
            parser.error("a locked part always runs whole")
        check_locked_run()
    return chosen


def add_up(experiment: Experiment, tasks: list[Task], measure: str) -> dict:
    """Run every task and add up the scores.

    Args:
        experiment: The system and the part to run.
        tasks: The questions to ask.
        measure: The name of the score that says a run was right.

    Raises:
        SystemExit: Not one run could be saved.
    """
    with ThreadPoolExecutor(AT_ONCE) as pool:
        groups = list(pool.map(experiment.run_task, tasks))
    entries = [entry for group in groups for entry in group]
    if not entries:
        raise SystemExit("No run was saved")
    return {
        "expected_runs": len(tasks) * experiment.times,
        "runs": len(entries),
        **experiment.part.summarize(entries),
        **describe_use(entries),
        "right_every_time": right_every_time(entries, measure),
    }


def main() -> None:
    """Run or continue one label, then save and print its total."""
    chosen = read_choices()
    needs_model = chosen.system not in WITHOUT_MODEL
    folder = RUNS / chosen.part / chosen.label
    folder.mkdir(parents=True, exist_ok=True)
    experiment = Experiment(
        PARTS[chosen.part],
        SYSTEMS[chosen.part][chosen.system],
        ModelClient(load_model_settings()) if needs_model else NoModel(),
        folder,
        chosen.times,
    )
    settings = describe_settings(chosen, experiment.client.model_name)
    check_label(folder, settings)
    tasks = choose_tasks(experiment.part.load(), chosen.first, chosen.only)
    total = add_up(experiment, tasks, MEASURES[chosen.part])
    text = json.dumps(total | {"settings": settings}, indent=2)
    (folder / "total.json").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
