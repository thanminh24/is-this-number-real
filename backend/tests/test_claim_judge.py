"""The claim judge, the claims to test it on, and the comparison."""

from dataclasses import replace

import pytest

from app.agents.judge import judge_claim
from app.core.run import Evidence, Run
from evals.claims.collect import SavedClaim, split_claims
from evals.claims.marks import SHEET_SIZE, choose_claims, compare_marks
from evals.claims.spoil import change_number, spoil_claims, turn_direction
from scripted_model import ScriptedModel, reply_with

PROOF = Evidence("E1", "analyst", "query_data", {"query": "SELECT 1"}, "n\n80")
CLAIM = SavedClaim("a/1/1", "price", "a", "Why?", "Sales fell to 80", [PROOF])


def make_decision(number: int, supported: str) -> dict:
    return {
        "name": f"claim-{number}",
        "question": "Why?",
        "text": f"Fact {number}",
        "proof": [],
        "reason": "Checked",
        "supported": supported,
    }


def test_a_judge_that_contradicts_itself_must_decide_again() -> None:
    decision = {"reason": "Yes", "wrong_part": "None.", "supported": "yes"}
    broken = decision | {"wrong_part": "80"}
    model = ScriptedModel(
        reply_with(("give_judgement", broken)),
        reply_with(("give_judgement", decision)),
    )
    found = judge_claim(CLAIM.question, CLAIM.text, CLAIM.proof, Run(model))
    assert found == decision
    task = model.requests[0][0][1]["content"]
    for part in ("Sales fell to 80", "SELECT 1", "n\n80"):
        assert part in task


@pytest.mark.parametrize(
    ("text", "changed"),
    [
        ("Sales on 2024-07-30 were $1,000.50", "$1,300.65"),
        ("In 2024 it fell 15.5% on 4 May", "20.2%"),
        ("Nothing happened on 4 May 2024", None),
    ],
)
def test_only_a_real_amount_is_changed(text: str, changed: str | None) -> None:
    found = change_number(replace(CLAIM, text=text), [])
    assert found is None if changed is None else changed in found


def test_every_spoiled_claim_differs_from_the_original() -> None:
    other = replace(CLAIM, name="b/1/1", case_id="b", text="Prices rose")
    assert turn_direction(CLAIM, []) == "Sales rose to 80"
    spoiled = spoil_claims([CLAIM, other])
    assert [len(claims) for claims in spoiled.values()] == [1, 2, 2]
    assert all(
        claim.text not in (CLAIM.text, other.text)
        for way in ("changed number", "turned direction")
        for claim in spoiled[way]
    )


def test_no_case_is_used_for_improving_and_for_the_test() -> None:
    cases = [replace(CLAIM, case_id=name) for name in ("c", "a", "b", "a")]
    practice, test = split_claims(cases)
    assert {claim.case_id for claim in practice} == {"a"}
    assert [claim.case_id for claim in test] == ["c", "b"]


def test_the_sheet_hides_what_the_judge_said() -> None:
    refused = [make_decision(number, "no") for number in range(5)]
    accepted = [make_decision(number, "yes") for number in range(5, 90)]
    sheet = choose_claims([*refused, *accepted, accepted[0]])
    names = {claim["name"] for claim in sheet}
    assert len(names) == len(sheet) == SHEET_SIZE
    assert names >= {entry["name"] for entry in refused}
    assert all("supported" not in c and "reason" not in c for c in sheet)


def test_agreement_is_weighed_back_to_all_claims() -> None:
    refused = [make_decision(number, "no") for number in range(2)]
    accepted = [make_decision(number, "yes") for number in range(2, 10)]
    marks = {"claim-0": "no", "claim-1": "yes", "claim-2": "yes"}
    found = compare_marks([*refused, *accepted], marks | {"claim-3": "unsure"})
    assert found == {
        "unsure": 1,
        "judge refused": 2,
        "judge refused, person agrees": 1,
        "judge accepted": 1,
        "judge accepted, person agrees": 1,
        "agreement over all claims": 0.9,
    }
    assert compare_marks(refused, {})["agreement over all claims"] is None
