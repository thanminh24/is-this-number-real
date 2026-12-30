"""Let the page upload data and notes."""

from typing import Annotated

import psycopg
from fastapi import Body, FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.company.table_file import FileError
from app.company.uploads import Choice, MissingUploadError, Uploads

LARGEST_FILE = 50_000_000
LONGEST_NAME = 80
UNUSABLE, NOT_FOUND, NO_DATABASE = 422, 404, 503
Content = Annotated[bytes, Body(media_type="application/octet-stream")]


class Setup(BaseModel):
    """The person's choice of columns, as the page sends it."""

    name: str = Field(min_length=1, max_length=LONGEST_NAME)
    date: str
    date_order: str
    amount: str


def check_size(content: bytes) -> None:
    """Refuse a file that is too large to read into memory."""
    if len(content) > LARGEST_FILE:
        raise FileError("The file is larger than 50 MB.")


def add_problems(app: FastAPI) -> None:
    """Turn each known error into a clear answer for the page."""

    @app.exception_handler(FileError)
    def explain(request: Request, error: FileError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, UNUSABLE)

    @app.exception_handler(MissingUploadError)
    def report_missing(request: Request, error: Exception) -> JSONResponse:
        return JSONResponse({"detail": "This data was removed."}, NOT_FOUND)

    @app.exception_handler(psycopg.OperationalError)
    def report_no_database(request: Request, error: Exception) -> JSONResponse:
        detail = "The database cannot be reached. Start it, then try again."
        return JSONResponse({"detail": detail}, NO_DATABASE)


def add_uploads(app: FastAPI, uploads: Uploads) -> None:
    """Add uploading, choosing columns, adding notes and removing."""
    add_problems(app)

    @app.get("/api/uploads")
    def listed() -> list[dict]:
        return uploads.listed()

    @app.post("/api/uploads")
    def add_table(file_name: str, content: Content) -> dict:
        check_size(content)
        return uploads.add_table(file_name, content)

    @app.post("/api/uploads/{upload_id}/setup")
    def finish(upload_id: str, setup: Setup) -> dict:
        return uploads.finish(upload_id, Choice(**setup.model_dump()))

    @app.post("/api/uploads/{upload_id}/notes")
    def add_note(upload_id: str, file_name: str, content: Content) -> dict:
        check_size(content)
        return uploads.add_note(upload_id, file_name, content)

    @app.delete("/api/uploads/{upload_id}")
    def remove(upload_id: str) -> list[dict]:
        uploads.remove(upload_id)
        return uploads.listed()
