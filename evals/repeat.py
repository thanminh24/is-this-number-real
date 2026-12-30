"""Run each question several times, save every run, and continue later."""

import json
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

from capstone.agents.loop import AgentError
from capstone.agents.run import Run
from capstone.model_client import ModelError

RUNS_FOLDER = Path(__file__).resolve().parents[1] / "runs"
NO_ANSWER = {"error": "no usable answer"}


def run_missing(
    folder: Path, name: str, times: int, answer_once: Callable[[], dict]
) -> Iterator[dict]:
    """Yield saved runs, and make the missing ones.

    When the model server fails, nothing is saved, so the next start tries
    that run again. It is never counted as a wrong answer.
    """
    folder.mkdir(parents=True, exist_ok=True)
    for number in range(1, times + 1):
        path = folder / f"{name}-{number}.json"
        if not path.exists():
            try:
                entry = answer_once()
            except ModelError as error:
                print(f"{path.stem}: model server failed: {error}", flush=True)
                continue
            path.write_text(json.dumps(entry, indent=1, default=str) + "\n")
            print(path.stem, entry["score"], flush=True)
        yield json.loads(path.read_text())


def report_or_nothing(run: Run, answer: Callable[[Run], dict]) -> dict:
    """An agent that gives no answer has answered wrongly."""
    try:
        return answer(run)
    except AgentError as error:
        run.record("runner", "failed", text=str(error))
        return NO_ANSWER


def average(values: Iterable[float]) -> float:
    numbers = list(values)
    return sum(numbers) / len(numbers) if numbers else 0.0


def describe_use(entries: list[dict]) -> dict:
    """Show time and tokens, with the highest use beside the average."""
    traces = [entry["trace"] for entry in entries]
    tokens = sorted(
        trace["input_tokens"] + trace["output_tokens"] for trace in traces
    )
    if not tokens:
        return {}
    return {
        "average_seconds": round(average(item["seconds"] for item in traces)),
        "average_tokens": round(average(tokens)),
        "tokens_90th_percentile": tokens[int(0.9 * (len(tokens) - 1))],
        "most_tokens": tokens[-1],
    }
