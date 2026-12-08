from collections.abc import Callable
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel

from edge import __version__
from edge.database.session import check_database

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "unavailable"]
    version: str


def database_checker() -> Callable[[], bool]:
    """Dependency wrapper so tests can replace the real database check."""
    return check_database


@router.get("/health", response_model=HealthResponse)
def health(
    response: Response, check: Annotated[Callable[[], bool], Depends(database_checker)]
) -> HealthResponse:
    db_ok = check()
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        database="ok" if db_ok else "unavailable",
        version=__version__,
    )
