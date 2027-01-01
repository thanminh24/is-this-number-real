"""Build a small company whose tables look nothing like the example data."""

import os
import uuid
from collections.abc import Iterator
from dataclasses import dataclass

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo

from app.core.engine import ENGINE_CHOICE, ENGINES

LOCAL_OWNER = "postgresql://owner:local-only@127.0.0.1:5440/company"
OWNER_ADDRESS = os.environ.get("TEST_DATABASE_URL", LOCAL_OWNER)
IS_CI = "CI" in os.environ

BIKE_TABLES = """
CREATE TABLE "Rides" (
    ride_id bigint, "Started On" date, city text, price_paid numeric(8, 2)
);
INSERT INTO "Rides"
SELECT n, date '2025-01-01' + n, CASE WHEN n % 2 = 0 THEN 'Hue' ELSE 'Hanoi'
    END, 2.5
FROM generate_series(1, 120) AS n;
CREATE TABLE load_log (day date, rows_loaded integer);
"""


@dataclass(frozen=True)
class BikeCompany:
    schema: str
    owner_address: str
    reader_address: str


def connect_as_owner() -> psycopg.Connection:
    try:
        return psycopg.connect(OWNER_ADDRESS, autocommit=True)
    except psycopg.OperationalError:
        if IS_CI:
            raise
        pytest.skip("run: docker compose up -d --wait")


@pytest.fixture(scope="session")
def bike_company() -> Iterator[BikeCompany]:
    name = f"bikes_{uuid.uuid4().hex[:8]}"
    with connect_as_owner() as owner:
        owner.execute(f"CREATE SCHEMA {name}")
        owner.execute(f"SET search_path = {name}")
        owner.execute(BIKE_TABLES)
        owner.execute(f"CREATE ROLE {name} LOGIN PASSWORD 'reader'")
        owner.execute(f"GRANT USAGE ON SCHEMA {name} TO {name}")
        owner.execute(f'GRANT SELECT ON "Rides" TO {name}')
        reader = make_conninfo(OWNER_ADDRESS, user=name, password="reader")
        try:
            yield BikeCompany(name, OWNER_ADDRESS, reader)
        finally:
            owner.execute(f"DROP SCHEMA {name} CASCADE")
            owner.execute(f"DROP ROLE {name}")


def open_page(app: FastAPI) -> TestClient:
    """Open the server under the address that the real page uses."""
    return TestClient(app, base_url="http://127.0.0.1")


@pytest.fixture(params=ENGINES)
def engine(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> str:
    """Run the test once on the plain loop and once on LangGraph."""
    monkeypatch.setenv(ENGINE_CHOICE, request.param)
    return request.param
