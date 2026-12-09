"""FastAPI application entry point.

Run locally with:  uv run uvicorn edge.main:app --reload
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from edge import __version__
from edge.api.health import router as health_router
from edge.api.market_data import router as market_data_router
from edge.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="EDGE API", version=__version__)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )
    app.include_router(health_router, prefix="/api/v1")
    app.include_router(market_data_router, prefix="/api/v1")
    return app


app = create_app()
