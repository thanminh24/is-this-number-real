"""Let the page show the overview of the example or of an upload."""

import threading
import time
from collections.abc import Callable
from functools import partial

from fastapi import FastAPI, HTTPException

from app.company.database import DatabaseError
from app.company.uploads import Uploads
from app.core.sources import Sources
from app.overview.build import NoNumberError, build_overview
from app.server.live import NotReadyError

MINUTES_KEPT = 10
SECONDS_KEPT = MINUTES_KEPT * 60
NOT_FOUND, NOT_READY, NO_DATABASE = 404, 409, 503
Key = tuple[str | None, str | None]


class OverviewDesk:
    """Remembers each overview for a while, because a large table is slow."""

    def __init__(self) -> None:
        """Start with nothing remembered."""
        self._kept: dict[Key, tuple[float, dict]] = {}
        self._one_at_a_time = threading.Lock()

    def show(self, key: Key, open_sources: Callable[[], Sources]) -> dict:
        """Return an overview, and work it out only when it is not at hand.

        Args:
            key: The upload, or None for the example, and the number.
            open_sources: Opens the data.
        """
        with self._one_at_a_time:
            made, overview = self._kept.get(key, (0.0, {}))
            if overview and time.monotonic() - made < SECONDS_KEPT:
                return overview
            overview = build_overview(open_sources(), key[1])
            self._kept[key] = (time.monotonic(), overview)
            return overview


def add_overview(
    app: FastAPI, open_sources: Callable[[], Sources], uploads: Uploads
) -> None:
    """Add the one address that the overview page reads."""
    desk = OverviewDesk()

    @app.get("/api/overview")
    def overview(
        upload_id: str | None = None, metric: str | None = None
    ) -> dict:
        source = partial(uploads.open, upload_id) if upload_id else open_sources
        try:
            return desk.show((upload_id, metric), source)
        except NoNumberError as error:
            raise HTTPException(NOT_FOUND, str(error)) from None
        except NotReadyError as error:
            raise HTTPException(NOT_READY, str(error)) from None
        except DatabaseError as error:
            raise HTTPException(NO_DATABASE, str(error)) from None
