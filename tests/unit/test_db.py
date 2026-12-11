import pytest
from fastapi import FastAPI
from sqlalchemy import Enum
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from sqlalchemy.pool import QueuePool
from starlette.requests import Request

from documind.core.config import Settings
from documind.db.session import create_engine, create_session_factory, get_engine, get_session
from documind.documents.models import (
    Document,
    DocumentStatus,
    DocumentType,
    SourceFormat,
)
from documind.main import create_app


def _request_for(app: FastAPI) -> Request:
    return Request({"type": "http", "app": app})


def test_create_engine_applies_pool_settings() -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://u:p@db.example:6543/app",
        db_pool_size=3,
        db_max_overflow=2,
    )

    engine = create_engine(settings)

    assert engine.url.host == "db.example"
    assert engine.url.port == 6543
    assert engine.url.database == "app"
    assert isinstance(engine.pool, QueuePool)
    assert engine.pool.size() == 3
    assert engine.dialect.driver == "asyncpg"


@pytest.mark.anyio
async def test_session_factory_binds_sessions_to_engine() -> None:
    engine = create_engine(Settings(_env_file=None))
    factory = create_session_factory(engine)

    async with factory() as session:
        assert session.bind is engine


def test_create_app_exposes_engine_and_session_factory() -> None:
    app = create_app(Settings(_env_file=None))

    assert isinstance(app.state.engine, AsyncEngine)
    assert get_engine(_request_for(app)) is app.state.engine


@pytest.mark.anyio
async def test_get_session_yields_session_bound_to_app_engine() -> None:
    app = create_app(Settings(_env_file=None))
    sessions = get_session(_request_for(app))

    session = await anext(sessions)
    assert isinstance(session, AsyncSession)
    assert session.bind is app.state.engine

    with pytest.raises(StopAsyncIteration):
        await anext(sessions)


@pytest.mark.anyio
async def test_lifespan_disposes_engine_on_shutdown(monkeypatch: pytest.MonkeyPatch) -> None:
    disposed: list[AsyncEngine] = []

    async def fake_dispose(self: AsyncEngine, close: bool = True) -> None:
        disposed.append(self)

    monkeypatch.setattr(AsyncEngine, "dispose", fake_dispose)
    app = create_app(Settings(_env_file=None))

    async with app.router.lifespan_context(app):
        assert disposed == []

    assert disposed == [app.state.engine]


def test_enum_columns_store_lowercase_values() -> None:
    columns = Document.__table__.c

    for column, enum_cls in [
        (columns.doc_type, DocumentType),
        (columns.source_format, SourceFormat),
        (columns.status, DocumentStatus),
    ]:
        assert isinstance(column.type, Enum)
        assert column.type.enums == [member.value for member in enum_cls]
    assert columns.source_format.nullable is True
    assert columns.status.server_default is not None
