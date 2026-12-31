"""Answer only this computer's own page, never another website.

The server has no login, because it listens on this computer only. A website
that is open in the same browser could still send requests to it.
"""

from collections.abc import Awaitable, Callable
from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

OWN_NAMES = ("127.0.0.1", "localhost")
REFUSED = 403


def is_from_elsewhere(request: Request) -> bool:
    """Say whether the browser names another site as the sender."""
    origin = request.headers.get("origin")
    if origin is None:
        return False
    return urlsplit(origin).netloc != request.headers.get("host")


def refuse_other_sites(app: FastAPI) -> None:
    """Refuse foreign host names, and requests sent by other pages."""

    @app.middleware("http")
    async def check(
        request: Request, answer: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if is_from_elsewhere(request):
            detail = "Requests from other websites are refused."
            return JSONResponse({"detail": detail}, REFUSED)
        return await answer(request)

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(OWN_NAMES))
