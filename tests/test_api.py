from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from capstone.api import create_app
from capstone.settings import KEY_NAME

FAKE_KEY = "test-key-value"


def test_health_reports_key_presence_without_the_key(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv(KEY_NAME, FAKE_KEY)
    reply = TestClient(create_app(tmp_path / "missing")).get("/api/health")
    assert reply.json()["model_key_set"] is True
    assert FAKE_KEY not in reply.text


def test_health_says_when_the_key_is_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv(KEY_NAME, raising=False)
    reply = TestClient(create_app(tmp_path / "missing")).get("/api/health")
    assert reply.json() == {
        "status": "ok",
        "agent": "not built",
        "model_key_set": False,
    }


def test_built_page_is_served_and_does_not_hide_the_api(
    tmp_path: Path,
) -> None:
    (tmp_path / "index.html").write_text("<h1>page</h1>")
    client = TestClient(create_app(tmp_path))
    assert "page" in client.get("/").text
    assert client.get("/api/health").json()["status"] == "ok"
