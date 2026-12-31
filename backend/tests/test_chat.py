"""Check who answers a message, and what a chat remembers."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from conftest import BikeCompany
from scripted_model import ScriptedModel, reply_with

from app.agents.lead import NO_RULES
from app.company.company_file import Company
from app.company.database import Database
from app.core.run import Run
from app.core.sources import Sources
from app.server.chat import NO_QUERIES, QUERIES, answer_message, read_turns

COUNT = 'SELECT count(*) AS rides FROM "Rides"'
FACT = {"text": "There are 120 rides.", "evidence": ["E1"]}
REPLY = {"text": "You have 120 rides.", "claims": [FACT], "charts": []}
CHART = {"evidence": "E1", "kind": "ranking"}
WRONG_CHART = CHART | {"evidence": "E9"}
EVIDENCE = [
    {"number": "E1", "tool": "query_data", "request": {"query": COUNT}},
    {"number": "E2", "tool": "query_data", "request": {"query": "SELECT 1"}},
    {"number": "E3", "tool": "read_document", "request": {"name": "a.md"}},
]
TURN = {
    "question": "How many rides?",
    "report": REPLY,
    "trace": {"evidence": EVIDENCE},
}


@pytest.fixture
def sources(bike_company: BikeCompany) -> Sources:
    company = Company("Bikes", bike_company.schema, (), (), None, None)
    reader = Database(bike_company.reader_address, bike_company.schema)
    return Sources(company, reader)


def sort_as(kind: str, question: str = "", reply: str = ""):
    arguments = {"kind": kind, "question": question, "reply": reply}
    return reply_with(("sort_message", arguments))


def test_a_data_question_gets_a_plain_reply(sources: Sources) -> None:
    model = ScriptedModel(
        sort_as("data_question", "How many rides are there?"),
        reply_with(("query_data", {"query": COUNT})),
        reply_with(("submit_reply", REPLY)),
    )
    report = answer_message("run down pls", [], sources, Run(model))
    assert report == REPLY
    asked = model.requests[1][0][-1]["content"]
    assert asked == "How many rides are there?"


def test_a_chart_must_be_a_real_result(sources: Sources) -> None:
    model = ScriptedModel(
        sort_as("data_question", "How many?"),
        reply_with(("query_data", {"query": COUNT})),
        reply_with(("submit_reply", REPLY | {"charts": [WRONG_CHART]})),
        reply_with(("submit_reply", REPLY | {"charts": [CHART]})),
    )
    report = answer_message("How many?", [], sources, Run(model))
    assert report["charts"] == [CHART]
    assert "must name an evidence number" in model.requests[3][0][-1]["content"]


def test_small_talk_needs_no_other_agent(sources: Sources) -> None:
    model = ScriptedModel(sort_as("talk", reply="Hello."))
    report = answer_message("hi", [], sources, Run(model))
    assert report == {"text": "Hello.", "claims": []}


def test_the_query_shows_only_when_asked_for(sources: Sources) -> None:
    ask = sort_as("show_query", "Show me the query.")
    turns = [TURN]
    model = ScriptedModel(ask, ask)
    report = answer_message("the query?", turns, sources, Run(model))
    assert report["text"] == QUERIES
    assert report["queries"] == [{"number": "E1", "text": COUNT}]
    heard = model.requests[0][0][-1]["content"]
    assert "Person: How many rides?\nAnswer: You have 120 rides." in heard
    empty = answer_message("the query?", [], sources, Run(model))
    assert empty["text"] == NO_QUERIES


def test_a_chat_keeps_its_own_turns_and_old_files_work(tmp_path: Path) -> None:
    saved = {
        "1": {"question": "old"},
        "2": {"question": "next", "thread": "1"},
        "3": {"question": "other", "thread": "3"},
    }
    for name, turn in saved.items():
        (tmp_path / f"{name}.json").write_text(json.dumps(turn))
    questions = [turn["question"] for turn in read_turns(tmp_path, "1")]
    assert questions == ["old", "next"]


def test_the_team_answers_a_rule_question_after_reading_the_rules(
    sources: Sources, tmp_path: Path
) -> None:
    (tmp_path / "prices.md").write_text("# Prices\nA ride costs 2 euros.")
    company = replace(sources.company, documents=tmp_path)
    informed = replace(sources, company=company)
    rule = {"text": "A ride costs 2 euros.", "evidence": ["E1"]}
    found = {"findings": [rule], "not_found": "nothing"}
    fact = FACT | {"evidence": ["E2"]}
    counted = {"findings": [fact], "not_found": "nothing"}
    model = ScriptedModel(
        sort_as("rule_question", "What do 120 rides cost?"),
        reply_with(("read_document", {"name": "prices.md"})),
        reply_with(("report_findings", found)),
        reply_with(("ask_data_analyst", {"task": "Cost of 120 rides?"})),
        reply_with(("query_data", {"query": COUNT})),
        reply_with(("report_findings", counted)),
        reply_with(("submit_reply", REPLY | {"claims": [rule]})),
    )
    run = Run(model)
    report = answer_message("cost?", [], informed, run)
    assert report["claims"] == [rule]
    rules = "Rules from the documents:\n- A ride costs 2 euros. (E1)"
    lead_was_told = model.requests[3][0][0]["content"]
    analyst_was_told = model.requests[4][0][0]["content"]
    assert rules in lead_was_told and rules in analyst_was_told


def test_a_rule_question_without_documents_is_still_answered(
    sources: Sources,
) -> None:
    counted = {"findings": [FACT], "not_found": "nothing"}
    model = ScriptedModel(
        sort_as("rule_question", "What do 120 rides cost?"),
        reply_with(("ask_data_analyst", {"task": "Count the rides."})),
        reply_with(("query_data", {"query": COUNT})),
        reply_with(("report_findings", counted)),
        reply_with(("submit_reply", REPLY)),
    )
    report = answer_message("cost?", [], sources, Run(model))
    assert report == REPLY
    assert NO_RULES in model.requests[1][0][0]["content"]
