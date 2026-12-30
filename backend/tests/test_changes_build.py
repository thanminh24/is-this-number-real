"""Plant every cause in a small invented company."""

from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from conftest import OWNER_ADDRESS, connect_as_owner

from app.company.database import DatabaseError
from evals.changes import build
from evals.changes.build import open_case
from evals.changes.cases import Case, Scope
from evals.changes.plants import PLANTS

SOURCE = "small_source"
MONDAY = date(2025, 3, 10)
TABLES = f"""
DROP SCHEMA IF EXISTS {SOURCE} CASCADE;
CREATE SCHEMA {SOURCE};
SET search_path = {SOURCE};
CREATE TABLE sales AS
SELECT 'INV-' || day || n AS invoice_id, day::date AS ordered_on,
    n::text AS store_no, 'Store ' || n AS store_name, 'Ames' AS city,
    CASE WHEN n % 2 = 0 THEN 'STORY' ELSE 'POLK' END AS county,
    CASE WHEN n % 3 = 0 THEN '100% RUM' ELSE 'VODKA' END AS category,
    'Supplier 1' AS supplier, n::text AS product_no,
    'BOTTLE ' || n AS product_name, 6 AS bottles, 10.00::numeric(12, 2)
    AS amount
FROM generate_series(date '2024-09-02', date '2025-03-16', '1 day') AS day,
    generate_series(1, 12) AS n;
CREATE TABLE load_records AS
SELECT ordered_on AS sales_day, ordered_on + 1 + time '03:00' AS finished_at,
    count(*)::integer AS rows_expected, count(*)::integer AS rows_loaded
FROM sales GROUP BY ordered_on;
"""
VALUES = {
    "store_no": "2",
    "product": "BOTTLE 2",
    "county": "POLK",
    "factor": 1.5,
    "day": "2025-03-12",
    "days": ["2025-03-13", "2025-03-14"],
    "kept": 0.5,
    "stores": ["2", "4"],
    "returned": 100,
    "from_category": "VODKA",
    "to_category": "100% RUM",
    "gap": 0.1,
    "gap_day": "2025-03-10",
}
WEEK_TOTAL = "SELECT sum(amount) FROM sales WHERE ordered_on >= '2025-03-10'"
UNCHANGED_TOTAL = 840
EXPECTED_TOTALS = {
    "store_stops": 770,
    "stores_hidden": 770,
    "product_out": 770,
    "stores_closed": 700,
    "wrong_unit": 1050,
    "prices_rise": 1050,
    "day_cut": 780,
    "day_cut_no_record": 780,
    "day_cut_no_expected": 780,
    "day_repeated": 960,
    "no_deliveries": 600,
    "days_not_loaded": 600,
    "county_dropped": 420,
    "returns_added": 940,
    "mix_shift": Decimal("793.52"),
}


@pytest.fixture
def small_source(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    with connect_as_owner() as owner:
        owner.execute(TABLES)
        monkeypatch.setattr(build, "SOURCE_SCHEMA", SOURCE)
        yield
        owner.execute(f"DROP SCHEMA {SOURCE} CASCADE")


def case_with(plant: str, case_id: str = "small") -> Case:
    whole = plant in ("county_dropped", "mix_shift")
    scope = Scope() if whole else Scope("county", "STORY")
    values = VALUES
    if plant == "promotion_over":
        values = VALUES | {"first_changed": "2025-02-17"}
    return Case(
        case_id,
        "kind",
        scope,
        MONDAY,
        "data",
        "late_load",
        {"name": plant, "values": values},
    )


@pytest.mark.usefixtures("small_source")
@pytest.mark.parametrize("plant", PLANTS)
def test_plant_changes_the_week_as_planned(plant: str, tmp_path: Path) -> None:
    with open_case(OWNER_ADDRESS, case_with(plant), tmp_path) as view:
        total = view.sources.analyst.query(WEEK_TOTAL).rows[0][0]
    assert total == EXPECTED_TOTALS.get(plant, UNCHANGED_TOTAL)


@pytest.mark.usefixtures("small_source")
def test_each_login_sees_only_its_own_case(tmp_path: Path) -> None:
    first, second = case_with("nothing", "one"), case_with("nothing", "two")
    with (
        open_case(OWNER_ADDRESS, first, tmp_path) as view,
        open_case(OWNER_ADDRESS, second, tmp_path),
    ):
        assert view.sources.checker.query(
            "SELECT 1 FROM load_records LIMIT 1"
        ).rows
        for reader, statement in (
            (view.sources.analyst, "SELECT 1 FROM load_records"),
            (view.sources.analyst, "SELECT 1 FROM case_two.sales"),
            (view.sources.checker, "SELECT 1 FROM case_two.sales"),
            (view.sources.checker, f"SELECT 1 FROM {SOURCE}.sales"),
        ):
            with pytest.raises(DatabaseError, match="permission denied"):
                reader.query(statement)


@pytest.mark.usefixtures("small_source")
def test_nothing_is_left_behind(tmp_path: Path) -> None:
    with open_case(OWNER_ADDRESS, case_with("nothing"), tmp_path):
        pass
    with connect_as_owner() as owner:
        count = owner.execute(
            "SELECT (SELECT count(*) FROM pg_roles WHERE rolname LIKE"
            " 'case_small%') + (SELECT count(*) FROM pg_namespace"
            " WHERE nspname = 'case_small')"
        ).fetchone()[0]
    assert count == 0
