from fastapi import FastAPI

from documind import __version__
from documind.core.config import Settings, get_settings
from documind.health.router import router as health_router


def create_app(settings: Settings | None = None) -> FastAPI:
    if settings is None:
        settings = get_settings()

    app = FastAPI(title=settings.app_name, version=__version__)
    app.state.settings = settings
    app.include_router(health_router)

    return app
