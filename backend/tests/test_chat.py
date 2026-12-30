"""Check who answers a message, and what a chat remembers."""

import json
from pathlib import Path

import pytest
from conftest import BikeCompany
from scripted_model import ScriptedModel, reply_with

from app.company.company_file import Company
from app.company.database import Database
from app.core.run import Run
from app.core.sources import Sources
from app.server.chat import NO_QUERIES, QUERIES, answer_message, read_turns

COUNT = 'SELECT count(*) AS rides FROM "Rides"'
FACT = {"text": "There are 120 rides.", "evidence": ["E1"]}
REPLY = {"text": "You have 120 rides.", "claims": [FACT], "chart": "none"}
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
    report = answer_message("run down pls", "team", [], sources, Run(model))
    assert report == REPLY
    asked = model.requests[1][0][-1]["content"]
    assert asked == "How many rides are there?"


def test_a_chart_must_be_a_real_result(sources: Sources) -> None:
    model = ScriptedModel(
        sort_as("data_question", "How many?"),
        reply_with(("query_data", {"query": COUNT})),
        reply_with(("submit_reply", REPLY | {"chart": "E9"})),
        reply_with(("submit_reply", REPLY | {"chart": "E1"})),
    )
    report = answer_message("How many?", "single", [], sources, Run(model))
    assert report["chart"] == "E1"
    assert "chart must be" in model.requests[3][0][-1]["content"]


def test_small_talk_needs_no_other_agent(sources: Sources) -> None:
    model = ScriptedModel(sort_as("talk", reply="Hello."))
    report = answer_message("hi", "team", [], sources, Run(model))
    assert report == {"text": "Hello.", "claims": []}


def test_the_query_shows_only_when_asked_for(sources: Sources) -> None:
    ask = sort_as("show_query", "Show me the query.")
    turns = [TURN]
    model = ScriptedModel(ask, ask)
    report = answer_message("the query?", "team", turns, sources, Run(model))
    assert report["text"] == QUERIES
    assert report["queries"] == [{"number": "E1", "text": COUNT}]
    heard = model.requests[0][0][-1]["content"]
    assert "Person: How many rides?\nAnswer: You have 120 rides." in heard
    empty = answer_message("the query?", "team", [], sources, Run(model))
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
