"""Small server: a health check, plus the built web page if there is one."""

import os
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from capstone.settings import KEY_NAME

HOST = "127.0.0.1"
PORT = 8010
WEB_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"


def create_app(web_dist: Path = WEB_DIST) -> FastAPI:
    app = FastAPI(title="Capstone")

    @app.get("/api/health")
    def health() -> dict[str, str | bool]:
        """Say only whether a key is set, never the key itself."""
        return {
            "status": "ok",
            "agent": "not built",
            "model_key_set": bool(os.environ.get(KEY_NAME)),
        }

    if web_dist.is_dir():
        app.mount("/", StaticFiles(directory=web_dist, html=True), name="web")
    return app


def main() -> None:
    uvicorn.run(create_app(), host=HOST, port=PORT)
