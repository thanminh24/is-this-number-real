from pathlib import Path

import pytest
from conftest import BikeCompany

from app.company.company_file import CompanyError, load_company
from app.company.connect import check_company, write_draft

COMPANY_FILE = """
name = "Bike hire"
schema = "{schema}"

[metrics.income]
description = "Money paid for rides"
table = "Rides"
date = "Started On"
formula = "{formula}"
groups = ["{group}"]
"""


def write_company(folder: Path, schema: str, formula: str, group: str) -> Path:
    path = folder / "company.toml"
    text = COMPANY_FILE.format(schema=schema, formula=formula, group=group)
    path.write_text(text)
    return path


def test_correct_file_is_ready(
    tmp_path: Path, bike_company: BikeCompany
) -> None:
    path = write_company(
        tmp_path, bike_company.schema, "sum(price_paid)", "city"
    )
    assert check_company(path, bike_company.reader_address) == []


def test_wrong_names_are_reported(
    tmp_path: Path, bike_company: BikeCompany
) -> None:
    path = write_company(tmp_path, bike_company.schema, "count(*)", "town")
    problems = check_company(path, bike_company.reader_address)
    assert problems == ["income: no column Rides.town"]


def test_wrong_formula_is_reported(
    tmp_path: Path, bike_company: BikeCompany
) -> None:
    path = write_company(tmp_path, bike_company.schema, "sum(cost)", "city")
    problems = check_company(path, bike_company.reader_address)
    assert len(problems) == 1
    assert "cost" in problems[0]


def test_draft_is_valid_and_can_be_checked(
    tmp_path: Path, bike_company: BikeCompany
) -> None:
    path = tmp_path / "company.toml"
    address = bike_company.reader_address
    write_draft(path, address, bike_company.schema)
    metric = load_company(path).metrics[0]
    assert metric.date_column == "Started On"
    assert metric.formula == 'sum("price_paid")'
    assert check_company(path, address) == []


def test_login_that_can_write_is_refused(
    tmp_path: Path, bike_company: BikeCompany
) -> None:
    path = tmp_path / "company.toml"
    with pytest.raises(CompanyError, match="read-only"):
        write_draft(path, bike_company.owner_address, bike_company.schema)
    assert not path.exists()
