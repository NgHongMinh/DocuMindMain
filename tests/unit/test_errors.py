import httpx
import pytest
from fastapi import FastAPI
from starlette.requests import Request

from documind.core.errors import (
    AppError,
    ConflictError,
    NotFoundError,
    _handle_app_error,
    register_exception_handlers,
)

pytestmark = pytest.mark.anyio


@pytest.mark.parametrize(
    ("error", "status_code"),
    [(NotFoundError("missing"), 404), (ConflictError("taken"), 409), (AppError("boom"), 500)],
)
async def test_app_errors_are_rendered_with_their_status(error: AppError, status_code: int) -> None:
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/fail")
    async def fail() -> None:
        raise error

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/fail")

    assert response.status_code == status_code
    assert response.json() == {"detail": error.detail}


async def test_handler_reraises_foreign_exceptions() -> None:
    request = Request({"type": "http"})

    with pytest.raises(ValueError, match="not mine"):
        await _handle_app_error(request, ValueError("not mine"))
