"""Run the claim judge on saved claims.

practice: claims for improving the judge, as written and spoiled on purpose.
test: other claims, for which a person makes the marks.
Every decision is saved. Start again with the same label to continue.
"""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from functools import partial
from pathlib import Path

from app.agents.judge import NO, judge_claim
from app.core.loop import AgentError
from app.core.model_client import ModelClient, ModelError
from app.core.run import Run
from app.settings import RUNS, load_model_settings
from evals.claims.collect import SavedClaim, collect_claims, split_claims
from evals.claims.spoil import spoil_claims
from evals.parts import average

AT_ONCE = 8
AS_WRITTEN = "as written"
FOLDER = RUNS / "claims"


@dataclass(frozen=True)
class Job:
    """One claim to judge, and the group it is counted in."""

    group: str
    claim: SavedClaim

    @property
    def file_name(self) -> str:
        """A name for the saved decision that is safe on disk."""
        return self.claim.name.replace("/", "--").replace(" ", "-") + ".json"


def list_jobs(part: str) -> list[Job]:
    """List the claims of one part. Only practice claims are spoiled."""
    practice, test = split_claims(collect_claims(RUNS / "changes"))
    if part == "test":
        return [Job(AS_WRITTEN, claim) for claim in test]
    groups = {AS_WRITTEN: practice} | spoil_claims(practice)
    return [
        Job(group, claim) for group, some in groups.items() for claim in some
    ]


def judge_job(job: Job, client: ModelClient, folder: Path) -> dict | None:
    """Read the saved decision, or ask the judge and save it.

    Returns:
        The decision with its claim, or None when the model server failed.
    """
    path = folder / job.file_name
    if path.exists():
        return json.loads(path.read_text())
    run = Run(client)
    claim = job.claim
    try:
        decision = judge_claim(claim.question, claim.text, claim.proof, run)
    except AgentError as error:
        decision = {"supported": None, "reason": str(error)}
    except ModelError as error:
        print(f"{claim.name}: model server failed: {error}", flush=True)
        return None
    tokens = run.input_tokens + run.output_tokens
    entry = {"group": job.group, "tokens": tokens} | decision | asdict(claim)
    path.write_text(json.dumps(entry, indent=1) + "\n")
    return entry


def count_refused(entries: list[dict]) -> dict[str, str]:
    """Say for each group how many claims the judge refused."""
    groups: dict[str, list[bool]] = {}
    for entry in entries:
        refused = entry["supported"] == NO
        groups.setdefault(entry["group"], []).append(refused)
    return {
        group: f"{sum(refused)} of {len(refused)} refused"
        for group, refused in groups.items()
    }


def main() -> None:
    """Judge every claim of one part, then print the counts."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=("practice", "test"))
    parser.add_argument("label", help="Name of the folder for the decisions")
    chosen = parser.parse_args()
    folder = FOLDER / chosen.part / chosen.label
    folder.mkdir(parents=True, exist_ok=True)
    client = ModelClient(load_model_settings())
    judge = partial(judge_job, client=client, folder=folder)
    with ThreadPoolExecutor(AT_ONCE) as pool:
        found = list(pool.map(judge, list_jobs(chosen.part)))
    entries = [entry for entry in found if entry is not None]
    print(f"{len(entries)} of {len(found)} judged with {client.model_name}")
    for group, count in count_refused(entries).items():
        print(f"{group}: {count}")
    print(f"average tokens: {average(e['tokens'] for e in entries):.0f}")


if __name__ == "__main__":
    main()
