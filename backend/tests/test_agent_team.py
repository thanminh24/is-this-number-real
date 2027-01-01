"""Check who may read what, and how findings reach the lead."""

from dataclasses import replace
from pathlib import Path

import pytest
from conftest import BikeCompany
from scripted_model import ScriptedModel, reply_with

from app.core.run import Run
from app.core.sources import Sources
from app.agents.lead import answer_question, explain_change, hire_team
from app.company.company_file import Company, Metric
from app.company.database import Database
from evals.parts import View
from evals.payments.rules_first import answer_with_rules

pytestmark = pytest.mark.usefixtures("engine")

COUNT = {"query": 'SELECT count(*) AS rides FROM "Rides"'}
FACT = {"text": "There are 120 rides.", "evidence": ["E1"]}
FINDINGS = {"findings": [FACT], "not_found": "Why."}
SECOND_FINDINGS = {
    "findings": [FACT | {"evidence": ["E2"]}],
    "not_found": "Why.",
}
REPORT = {
    "verdict": "not_enough_evidence",
    "cause": "unknown",
    "summary": "Nothing explains it.",
    "claims": [FACT],
    "next_step": "Ask the shop.",
}


@pytest.fixture
def sources(bike_company: BikeCompany, tmp_path: Path) -> Sources:
    metric = Metric("rides", "Rides", "Rides", "Started On", "count(*)", ())
    company = Company(
        "Bikes", bike_company.schema, (metric,), (), None, tmp_path
    )
    reader = Database(bike_company.reader_address, bike_company.schema)
    return Sources(company, reader)


def test_nobody_is_hired_without_something_to_read(sources: Sources) -> None:
    names = [person.name for person in hire_team(sources)]
    assert names == ["data_analyst", "researcher"]
    without_documents = replace(sources.company, documents=None)
    alone = hire_team(replace(sources, company=without_documents))
    assert [person.name for person in alone] == ["data_analyst"]


def test_the_lead_sees_findings_but_not_the_data(sources: Sources) -> None:
    model = ScriptedModel(
        reply_with(("ask_data_analyst", {"task": "Count the rides."})),
        reply_with(("query_data", COUNT)),
        reply_with(("report_findings", FINDINGS)),
        reply_with(("submit_report", REPORT)),
    )
    run = Run(model)
    assert explain_change("Why?", sources, run) == REPORT
    lead_tools, analyst_tools = model.requests[0][1], model.requests[1][1]
    assert lead_tools == [
        "measure_change",
        "ask_data_analyst",
        "ask_researcher",
        "submit_report",
    ]
    assert analyst_tools == ["query_data", "report_findings"]
    heard = model.requests[3][0][-1]["content"]
    assert heard == "- There are 120 rides. (E1)\nNot found: Why."
    assert run.evidence["E1"].agent == "data_analyst"


def test_a_specialist_cannot_cite_evidence_it_did_not_gather(
    sources: Sources,
) -> None:
    ask = ("ask_data_analyst", {"task": "Count the rides."})
    model = ScriptedModel(
        reply_with(ask),
        reply_with(("query_data", COUNT)),
        reply_with(("report_findings", FINDINGS)),
        reply_with(ask),
        reply_with(("report_findings", FINDINGS)),
        reply_with(("query_data", COUNT)),
        reply_with(("report_findings", SECOND_FINDINGS)),
        reply_with(("submit_report", REPORT)),
    )
    run = Run(model)
    explain_change("Why?", sources, run)
    refusal = model.requests[5][0][-1]["content"]
    assert "No such evidence: E1" in refusal
    assert sorted(run.evidence) == ["E1", "E2"]


def test_a_specialist_may_say_it_found_nothing(sources: Sources) -> None:
    nothing = {"findings": [], "not_found": "The table has no prices."}
    model = ScriptedModel(
        reply_with(("ask_data_analyst", {"task": "Find the prices."})),
        reply_with(("report_findings", nothing | {"not_found": " "})),
        reply_with(("report_findings", nothing)),
        reply_with(("ask_data_analyst", {"task": "Count the rides."})),
        reply_with(("query_data", COUNT)),
        reply_with(("report_findings", FINDINGS)),
        reply_with(("submit_report", REPORT)),
    )
    explain_change("Why?", sources, Run(model))
    assert "Say what you could not" in model.requests[2][0][-1]["content"]
    heard = model.requests[3][0][-1]["content"]
    assert heard == "Not found: The table has no prices."


def test_nobody_is_hired_when_the_budget_is_gone(sources: Sources) -> None:
    ask = ("ask_data_analyst", {"task": "Count the rides."})
    model = ScriptedModel(
        reply_with(ask),
        reply_with(("query_data", COUNT)),
        reply_with(("report_findings", FINDINGS)),
        reply_with(ask),
        reply_with(("submit_report", REPORT)),
    )
    run = Run(model, token_limit=530)
    explain_change("Why?", sources, run)
    assert "no budget left" in model.requests[4][0][-1]["content"]


def test_everyone_reads_the_rules_before_an_answer(sources: Sources) -> None:
    (sources.company.documents / "rules.md").write_text("A ride costs 7.")
    rule = {"text": "A ride costs 7.", "evidence": ["E1"]}
    answer = {"answer": "840", "claims": [FACT | {"evidence": ["E2"]}]}
    model = ScriptedModel(
        reply_with(("read_document", {"name": "rules.md"})),
        reply_with(("report_findings", {"findings": [rule], "not_found": ""})),
        reply_with(("ask_data_analyst", {"task": "What did all rides cost?"})),
        reply_with(("query_data", COUNT)),
        reply_with(("report_findings", SECOND_FINDINGS)),
        reply_with(("submit_answer", answer)),
    )
    question = "What did all rides cost?"
    assert answer_question(question, sources, Run(model)) == answer
    assert question in model.requests[0][0][-1]["content"]
    for request in (model.requests[2], model.requests[3]):
        assert "- A ride costs 7. (E1)" in request[0][0]["content"]


def test_one_agent_can_be_given_the_same_rules(sources: Sources) -> None:
    """The third system of the comparison reads the rules in the same way."""
    (sources.company.documents / "rules.md").write_text("A ride costs 7.")
    finding = {"text": "A ride costs 7.", "evidence": ["E1"]}
    claim = {"text": "120 rides.", "evidence": ["E2"]}
    model = ScriptedModel(
        reply_with(("read_document", {"name": "rules.md"})),
        reply_with(
            ("report_findings", {"findings": [finding], "not_found": ""})
        ),
        reply_with(("query_data", {"query": 'SELECT count(*) FROM "Rides"'})),
        reply_with(("submit_answer", {"answer": "840", "claims": [claim]})),
    )
    view = View("What did all rides cost?", sources)
    report = answer_with_rules(view, Run(model))
    assert report["answer"] == "840"
    instructions = model.requests[2][0][0]["content"]
    assert "- Rules from the documents:\n- A ride costs 7. (E1)" in instructions


def test_an_answer_needs_no_documents(sources: Sources) -> None:
    alone = replace(sources, company=replace(sources.company, documents=None))
    answer = {"answer": "120", "claims": [FACT]}
    model = ScriptedModel(
        reply_with(("ask_data_analyst", {"task": "Count the rides."})),
        reply_with(("query_data", COUNT)),
        reply_with(("report_findings", FINDINGS)),
        reply_with(("submit_answer", answer)),
    )
    assert answer_question("How many rides?", alone, Run(model)) == answer
