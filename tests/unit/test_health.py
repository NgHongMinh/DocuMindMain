import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.exc import OperationalError

from documind import __version__
from documind.core.config import Settings
from documind.db.session import get_engine
from documind.health import router as health_module
from documind.main import create_app


class FakeConnection:
    def __init__(self, delay: float = 0.0) -> None:
        self.delay = delay
        self.statements: list[str] = []

    async def execute(self, statement: Any) -> None:
        await asyncio.sleep(self.delay)
        self.statements.append(str(statement))


class FakeEngine:
    def __init__(self, connection: FakeConnection | None = None, error: Exception | None = None):
        self.connection = connection or FakeConnection()
        self.error = error

    @asynccontextmanager
    async def connect(self) -> AsyncIterator[FakeConnection]:
        if self.error is not None:
            raise self.error
        yield self.connection


@pytest.fixture
def app() -> FastAPI:
    return create_app(Settings(_env_file=None, app_name="DocuMind Test"))


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


def use_engine(app: FastAPI, engine: FakeEngine) -> None:
    app.dependency_overrides[get_engine] = lambda: engine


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
async def test_live_does_not_touch_database(app: FastAPI, client: httpx.AsyncClient) -> None:
    use_engine(app, FakeEngine(error=OSError("connection refused")))

    response = await client.get("/health/live")

    assert response.status_code == 200


@pytest.mark.anyio
async def test_ready_returns_ok_when_database_answers(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    engine = FakeEngine()
    use_engine(app, engine)

    response = await client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"database": "ok"}}
    assert engine.connection.statements == ["SELECT 1"]


@pytest.mark.anyio
@pytest.mark.parametrize(
    "error",
    [
        OSError("connection refused"),
        OperationalError("SELECT 1", {}, Exception("password authentication failed")),
    ],
)
async def test_ready_returns_503_when_database_fails(
    app: FastAPI, client: httpx.AsyncClient, error: Exception
) -> None:
    use_engine(app, FakeEngine(error=error))

    response = await client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "checks": {"database": "unavailable"}}


@pytest.mark.anyio
async def test_ready_returns_503_when_database_is_too_slow(
    app: FastAPI, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(health_module, "READY_CHECK_TIMEOUT_SECONDS", 0.01)
    use_engine(app, FakeEngine(connection=FakeConnection(delay=1.0)))

    response = await client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["checks"] == {"database": "unavailable"}


@pytest.mark.anyio
async def test_ready_failure_log_does_not_leak_error_details(
    app: FastAPI, client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    use_engine(app, FakeEngine(error=OSError("postgres://u:s3cret@db")))

    await client.get("/health/ready")

    assert "OSError" in caplog.text
    assert "s3cret" not in caplog.text


@pytest.mark.anyio
async def test_openapi_docs_are_served(client: httpx.AsyncClient) -> None:
    response = await client.get("/docs")

    assert response.status_code == 200
