from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI

from documind import __version__
from documind.core.config import Settings
from documind.main import create_app


@pytest.fixture
def app() -> FastAPI:
    return create_app(Settings(_env_file=None, app_name="DocuMind Test"))


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


def test_create_app_uses_given_settings(app: FastAPI) -> None:
    assert app.title == "DocuMind Test"
    assert app.version == __version__
    assert app.state.settings.app_name == "DocuMind Test"


def test_create_app_without_arguments_reads_settings_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_NAME", "From Env")

    app = create_app()

    assert app.title == "From Env"
    assert app.state.settings.app_name == "From Env"


@pytest.mark.anyio
async def test_live_returns_ok(client: httpx.AsyncClient) -> None:
    response = await client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.anyio
async def test_openapi_docs_are_served(client: httpx.AsyncClient) -> None:
    response = await client.get("/docs")

    assert response.status_code == 200
