"""Check the server without a model: live runs use a scripted one."""

import json
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import BikeCompany, open_page
from fastapi.testclient import TestClient
from scripted_model import ScriptedModel, reply_with

from app.core.model_client import ModelError
from app.core.sources import Sources
from app.server.api import Folders, create_app
from app.company.company_file import Company
from app.company.database import Database
from app.server.live import LiveRunner, NotReadyError
from app.settings import KEY_NAME

FAKE_KEY = "nvapi-test-key-value"
OK, BAD_REQUEST, REFUSED = 200, 400, 403
CONFLICT, NOT_FOUND = 409, 404
QUESTION = {"text": "Why did rides fall?"}
SORTED = {"kind": "why_changed", "question": "Why?", "reply": ""}
QUERY = {"query": 'SELECT count(*) AS rides FROM "Rides"'}
REPORT = {
    "verdict": "normal",
    "cause": "none",
    "summary": "It moves this much.",
    "claims": [{"text": "120 rides.", "evidence": ["E1"]}],
    "next_step": "Nothing.",
}
FINDINGS = {"findings": REPORT["claims"], "not_found": "nothing"}
SAVED = {
    "kind": "small_fall",
    "question": "Why?",
    "report": REPORT,
    "score": {"right_verdict": False},
    "trace": {"seconds": 3.0},
}


@pytest.fixture
def folders(tmp_path: Path) -> Folders:
    run = tmp_path / "runs" / "changes" / "first" / "abc-1.json"
    run.parent.mkdir(parents=True)
    run.write_text(json.dumps(SAVED))
    (tmp_path / "secret-1.json").write_text(json.dumps(SAVED))
    return Folders(
        page=tmp_path / "page",
        examples=tmp_path / "examples",
        chats=tmp_path / "chats",
        tests=tmp_path / "runs",
        scores=tmp_path / "scores.json",
    )


def wait_for_end(client: TestClient, run_id: str) -> dict:
    for _ in range(100):
        state = client.get(f"/api/live/{run_id}").json()
        if state["result"] or state["error"]:
            return state
        time.sleep(0.02)
    raise AssertionError("The run did not end")


def test_health_never_shows_the_key(
    monkeypatch: pytest.MonkeyPatch, folders: Folders
) -> None:
    client = open_page(create_app(folders))
    monkeypatch.setenv(KEY_NAME, FAKE_KEY)
    reply = client.get("/api/health")
    assert reply.json()["model_key_set"] is True
    assert FAKE_KEY not in reply.text


def test_page_does_not_hide_the_api(folders: Folders) -> None:
    folders.page.mkdir()
    (folders.page / "index.html").write_text("<h1>page</h1>")
    client = open_page(create_app(folders))
    assert "page" in client.get("/").text
    assert client.get("/api/scores").json() == {"parts": []}


def test_a_customer_sees_no_test_pages(folders: Folders) -> None:
    client = open_page(create_app(replace(folders, tests=None)))
    assert client.get("/api/health").json()["shows_tests"] is False
    for group in ("runs", "labels", "scores", "claims"):
        assert client.get(f"/api/{group}").status_code == NOT_FOUND
    assert client.get("/api/chats").json() == []


def test_other_websites_are_refused(folders: Folders) -> None:
    client = open_page(create_app(folders))
    own = {"Origin": "http://127.0.0.1"}
    assert client.get("/api/chats", headers=own).status_code == OK
    foreign = {"Origin": "http://evil.example"}
    path = "/api/uploads?file_name=a.csv"
    refused = client.post(path, content=b"a,b", headers=foreign)
    assert refused.status_code == REFUSED
    renamed = client.get("/api/chats", headers={"Host": "evil.example"})
    assert renamed.status_code == BAD_REQUEST


def test_live_question_streams_steps_then_the_report(
    folders: Folders, bike_company: BikeCompany
) -> None:
    company = Company("Bikes", bike_company.schema, (), (), None, None)
    reader = Database(bike_company.reader_address, bike_company.schema)
    model = ScriptedModel(
        reply_with(("sort_message", SORTED)),
        reply_with(("ask_data_analyst", {"task": "Count the rides."})),
        reply_with(("query_data", QUERY)),
        reply_with(("report_findings", FINDINGS)),
        reply_with(("submit_report", REPORT)),
    )
    chats = folders.chats
    runner = LiveRunner(lambda: Sources(company, reader), lambda: model, chats)
    client = open_page(create_app(folders, runner))
    run_id = client.post("/api/live", json=QUESTION).json()["run_id"]
    state = wait_for_end(client, run_id)
    assert state["result"]["report"] == REPORT
    assert state["result"]["trace"]["evidence"][0]["result"] == "rides\n120"
    kinds = [event["kind"] for event in state["events"]]
    assert sorted(kinds) == ["called"] * 5 + ["got"] * 5
    later = client.get(f"/api/live/{run_id}", params={"after": 5}).json()
    assert later["events"] == state["events"][5:]
    assert client.get("/api/live").json() is None
    saved = client.get(f"/api/chats/{run_id}").json()
    assert (saved["report"], saved["company"]) == (REPORT, "Bikes")


def test_a_stopped_question_stays_in_the_chat(
    folders: Folders, bike_company: BikeCompany
) -> None:
    def refuse(messages: list[dict], tools: list[dict]) -> None:
        raise ModelError("The model server is busy")

    company = Company("Bikes", bike_company.schema, (), (), None, None)
    reader = Database(bike_company.reader_address, bike_company.schema)
    model = ScriptedModel()
    model.chat = refuse
    chats = folders.chats
    runner = LiveRunner(lambda: Sources(company, reader), lambda: model, chats)
    client = open_page(create_app(folders, runner))
    run_id = client.post("/api/live", json=QUESTION).json()["run_id"]
    state = wait_for_end(client, run_id)
    assert state["error"] == "The model server is busy"
    saved = client.get(f"/api/chats/{run_id}").json()
    assert saved["report"] == {"error": "The model server is busy"}


def test_live_says_what_is_missing_and_can_try_again(folders: Folders) -> None:
    def fail() -> Sources:
        raise NotReadyError("Cannot reach the database")

    client = open_page(create_app(folders, LiveRunner(fail)))
    for _ in range(2):
        reply = client.post("/api/live", json=QUESTION)
        assert reply.status_code == CONFLICT
        assert reply.json()["detail"] == "Cannot reach the database"


def test_saved_runs_and_notes(folders: Folders) -> None:
    client = open_page(create_app(folders))
    listed = client.get("/api/runs").json()
    name = listed[0]["name"]
    assert (name, listed[0]["right"]) == ("changes/first/abc-1", False)
    assert client.get(f"/api/runs/{name}").json()["report"] == REPORT
    label = {"name": name, "text": "Stopped too early"}
    assert client.post("/api/labels", json=label).json() == {
        name: "Stopped too early"
    }
    assert client.get("/api/labels").json()[name] == "Stopped too early"


@pytest.mark.parametrize("name", ["../secret-1", "%2e%2e/secret-1", "nothing"])
def test_only_runs_inside_the_folder_open(folders: Folders, name: str) -> None:
    client = open_page(create_app(folders))
    assert client.get(f"/api/runs/{name}").status_code == NOT_FOUND
    label = {"name": name.replace("%2e", "."), "text": "x"}
    assert client.post("/api/labels", json=label).status_code == NOT_FOUND


def test_a_person_marks_the_claims_on_the_sheet(folders: Folders) -> None:
    claim = {"name": "a/1", "question": "Why?", "text": "It fell", "proof": []}
    folder = folders.tests / "claims"
    folder.mkdir()
    (folder / "sheet.json").write_text(json.dumps([claim]))
    client = open_page(create_app(folders))
    mark = {"name": "a/1", "supported": "no"}
    assert client.post("/api/claims", json=mark).json() == {"a/1": "no"}
    shown = client.get("/api/claims").json()
    assert shown == {"claims": [claim], "marks": {"a/1": "no"}}
    unknown = mark | {"name": "../secret"}
    refused = client.post("/api/claims", json=unknown)
    assert refused.status_code == NOT_FOUND


def save_chat(folder: Path, name: str, thread: str) -> None:
    folder.mkdir(exist_ok=True)
    entry = SAVED | {"thread": thread, "title": "Old name"}
    (folder / f"{name}.json").write_text(json.dumps(entry))


def test_a_chat_can_be_renamed(folders: Folders) -> None:
    save_chat(folders.chats, "20260101-1", "20260101-1")
    save_chat(folders.chats, "20260101-2", "20260101-1")
    client = open_page(create_app(folders))
    reply = client.patch("/api/chats/20260101-1", json={"title": "Rides"})
    assert [run["title"] for run in reply.json()] == ["Rides", "Old name"]
    empty = client.patch("/api/chats/20260101-1", json={"title": ""})
    assert empty.is_client_error


def test_deleting_a_chat_leaves_the_others(folders: Folders) -> None:
    save_chat(folders.chats, "20260101-1", "20260101-1")
    save_chat(folders.chats, "20260101-2", "20260101-1")
    save_chat(folders.chats, "20260101-3", "20260101-3")
    client = open_page(create_app(folders))
    left = client.delete("/api/chats/20260101-1").json()
    assert [run["name"] for run in left] == ["20260101-3"]
    assert client.delete("/api/chats/20260101-1").status_code == NOT_FOUND
    outside = client.delete("/api/chats/..%2Fsecret-1")
    assert outside.is_client_error
    assert (folders.chats.parent / "secret-1.json").exists()


def test_a_working_chat_cannot_be_deleted(folders: Folders) -> None:
    save_chat(folders.chats, "20260101-1", "20260101-1")

    class Working(LiveRunner):
        def current(self) -> SimpleNamespace:
            return SimpleNamespace(thread="20260101-1")

    client = open_page(create_app(folders, Working()))
    assert client.delete("/api/chats/20260101-1").status_code == CONFLICT
    assert (folders.chats / "20260101-1.json").exists()
