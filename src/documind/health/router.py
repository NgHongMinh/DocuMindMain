import asyncio
import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from documind.db.session import get_engine

READY_CHECK_TIMEOUT_SECONDS = 3.0

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])

type CheckState = Literal["ok", "unavailable"]


class HealthStatus(BaseModel):
    status: Literal["ok"] = "ok"


class ReadinessChecks(BaseModel):
    database: CheckState


class ReadinessStatus(BaseModel):
    status: CheckState
    checks: ReadinessChecks


async def _check_database(engine: AsyncEngine) -> CheckState:
    try:
        async with asyncio.timeout(READY_CHECK_TIMEOUT_SECONDS), engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except (SQLAlchemyError, OSError, TimeoutError) as exc:
        logger.warning("Database readiness check failed: %s", type(exc).__name__)
        return "unavailable"
    return "ok"


@router.get("/live")
async def live() -> HealthStatus:
    return HealthStatus()


@router.get(
    "/ready",
    response_model=ReadinessStatus,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessStatus}},
)
async def ready(engine: Annotated[AsyncEngine, Depends(get_engine)]) -> JSONResponse:
    database = await _check_database(engine)
    overall: CheckState = "ok" if database == "ok" else "unavailable"
    body = ReadinessStatus(status=overall, checks=ReadinessChecks(database=database))
    return JSONResponse(
        status_code=status.HTTP_200_OK if overall == "ok" else status.HTTP_503_SERVICE_UNAVAILABLE,
        content=body.model_dump(),
    )
