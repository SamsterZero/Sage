"""Health check endpoint."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse

from sage.api.deps import get_db
from sage.storage.postgres.connection import PostgresDatabaseManager

router = APIRouter(tags=["health"])


@router.get("/health", response_model=None)
def health_check(
    db: Annotated[PostgresDatabaseManager, Depends(get_db)],
) -> dict[str, object] | JSONResponse:
    healthy = db.health_check()
    payload: dict[str, object] = {
        "status": "ok" if healthy else "error",
        "database": "ok" if healthy else "error",
        "backend": "postgresql",
        "foreign_keys": True,
    }
    if not healthy:
        return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=payload)
    return payload
