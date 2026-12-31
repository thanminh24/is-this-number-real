"""Upload a small shop's sales, then read them as an agent would."""

import io
import os
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import psycopg
import pytest
from conftest import OWNER_ADDRESS, BikeCompany, connect_as_owner, open_page
from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.agents.lead import hire_team
from app.company.company_file import find_problems
from app.company.database import DatabaseError
from app.company.table_file import FileError, read_table
from app.company.uploads import Uploads, read_note
from app.server.api import Folders, create_app

SALES = """Order Date,Shop,Amount,Amount
03/02/2025,"Hue, centre","$1,200.50",1
04/02/2025,Hanoi,-20,2
,Hanoi,,3
"""
SETUP = {
    "name": 'My "shop"',
    "date": "order_date",
    "date_order": "day-month-year",
    "amount": "amount",
}
UNUSABLE, NOT_FOUND = 422, 404


@pytest.fixture
def uploads(tmp_path: Path) -> Iterator[Uploads]:
    connect_as_owner().close()
    uploads = Uploads(tmp_path / "uploads", OWNER_ADDRESS)
    yield uploads
    for place in uploads.folder.glob("*"):
        uploads.remove(place.name)


@pytest.fixture
def client(uploads: Uploads, tmp_path: Path) -> TestClient:
    folders = Folders(page=tmp_path / "page", chats=tmp_path / "chats")
    return open_page(create_app(folders, uploads=uploads))


def send(client: TestClient, path: str, name: str, content: bytes) -> dict:
    headers = {"Content-Type": "application/octet-stream"}
    reply = client.post(
        path, params={"file_name": name}, content=content, headers=headers
    )
    assert reply.is_success, reply.text
    return reply.json()


def load_sales(client: TestClient) -> str:
    found = send(client, "/api/uploads", "sales.csv", SALES.encode())
    path = f"/api/uploads/{found['upload_id']}/setup"
    assert client.post(path, json=SETUP).is_success
    return found["upload_id"]


def test_describes_columns_and_unclear_dates() -> None:
    table = read_table("sales.csv", SALES.encode())
    date, shop, amount, second = table.columns
    assert date.date_orders == ("day-month-year", "month-day-year")
    assert [shop.kind, amount.kind] == ["text", "number"]
    assert second.name == "amount_4"


def test_reads_excel_dates_and_empty_cells() -> None:
    book = Workbook()
    book.active.append(["Day", "Sold"])
    book.active.append([datetime(2025, 3, 1), 2.5])
    book.active.append([None, 4])
    file = io.BytesIO()
    book.save(file)
    table = read_table("sales.xlsx", file.getvalue())
    assert table.rows == [["2025-03-01", "2.5"], ["", "4"]]
    assert [column.kind for column in table.columns] == ["date", "number"]


@pytest.mark.parametrize(
    ("name", "content"),
    [("a.csv", b""), ("a.csv", b"a,b\n1,2,3\n"), ("a.xlsx", b"not excel")],
)
def test_refuses_a_file_it_cannot_read(name: str, content: bytes) -> None:
    with pytest.raises(FileError):
        read_table(name, content)


def test_uploaded_sales_can_be_queried(
    client: TestClient, uploads: Uploads
) -> None:
    sources = uploads.open(load_sales(client))
    assert find_problems(sources.company, sources.analyst.read_tables()) == []
    result = sources.analyst.query(
        "SELECT order_date::text, shop, amount::text FROM records ORDER BY 1"
    )
    assert result.rows == (
        ("2025-02-03", "Hue, centre", "1200.50"),
        ("2025-02-04", "Hanoi", "-20"),
        (None, "Hanoi", None),
    )
    assert not sources.analyst.can_write()


def test_one_upload_cannot_read_other_data(
    client: TestClient, uploads: Uploads, bike_company: BikeCompany
) -> None:
    first, second = load_sales(client), load_sales(client)
    reader = uploads.open(first).analyst
    for other in (f"upload_{second}.records", f'{bike_company.schema}."Rides"'):
        with pytest.raises(DatabaseError, match="permission denied"):
            reader.query(f"SELECT * FROM {other}")


def test_notes_reach_the_researcher(
    client: TestClient, uploads: Uploads
) -> None:
    upload_id = load_sales(client)
    path = f"/api/uploads/{upload_id}/notes"
    found = send(client, path, "../price list.txt", b"Prices rose in March")
    assert found["notes"] == ["price-list.md"]
    team = {
        person.name: person for person in hire_team(uploads.open(upload_id))
    }
    search = team["researcher"].tools[0]
    assert "Prices rose" in search.run({"words": "prices March"})


def test_a_wrong_date_order_is_refused(client: TestClient) -> None:
    found = send(client, "/api/uploads", "sales.csv", SALES.encode())
    path = f"/api/uploads/{found['upload_id']}/setup"
    reply = client.post(path, json=SETUP | {"date_order": "year-month-day"})
    assert reply.status_code == UNUSABLE
    assert client.get("/api/uploads").json() == []


def test_an_abandoned_file_is_deleted_after_a_day(
    client: TestClient, uploads: Uploads
) -> None:
    found = send(client, "/api/uploads", "sales.csv", SALES.encode())
    place = uploads.folder / found["upload_id"]
    os.utime(place, (0, 0))
    send(client, "/api/uploads", "sales.csv", SALES.encode())
    assert not place.exists()


def test_removing_data_leaves_nothing(client: TestClient) -> None:
    upload_id = load_sales(client)
    assert client.delete(f"/api/uploads/{upload_id}").json() == []
    with psycopg.connect(OWNER_ADDRESS) as owner:
        left = owner.execute(
            "SELECT count(*) FROM pg_roles WHERE rolname = %s",
            (f"upload_{upload_id}",),
        ).fetchone()
    assert left == (0,)
    question = {"text": "Why did it fall?", "upload_id": upload_id}
    assert client.post("/api/live", json=question).status_code == NOT_FOUND


def test_a_doubled_quote_late_in_the_file_is_read() -> None:
    lines = ["Item,Sold", *(f"Pipe {number},1" for number in range(4000))]
    text = "\n".join([*lines, '"Pipe 6"", steel", 5'])
    rows = read_table("a.csv", text.encode()).rows
    assert rows[-1] == ['Pipe 6", steel', "5"]


def write_pdf(text: str) -> bytes:
    """Write the smallest PDF with one line of real text."""
    drawing = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET"
    parts = (
        "<</Type/Catalog/Pages 2 0 R>>",
        "<</Type/Pages/Kids[3 0 R]/Count 1>>",
        "<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]/Contents 4 0 R"
        "/Resources<</Font<</F1 5 0 R>>>>>>",
        f"<</Length {len(drawing)}>>stream\n{drawing}\nendstream",
        "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    )
    body, places = "%PDF-1.4\n", []
    for number, part in enumerate(parts, start=1):
        places.append(f"{len(body):010d} 00000 n \n")
        body += f"{number} 0 obj{part}endobj\n"
    index = f"xref\n0 6\n0000000000 65535 f \n{''.join(places)}"
    end = f"trailer<</Root 1 0 R/Size 6>>\nstartxref\n{len(body)}\n%%EOF"
    return f"{body}{index}{end}".encode()


def test_the_text_of_a_pdf_note_is_read() -> None:
    assert "Closed on Monday" in read_note(
        ".pdf", write_pdf("Closed on Monday")
    )
    with pytest.raises(FileError, match="cannot be read"):
        read_note(".pdf", b"not a pdf")
