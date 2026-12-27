"""Health check endpoint."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from sage.api.deps import get_db
from sage.storage.sqlite.connection import DatabaseManager

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(db: Annotated[DatabaseManager, Depends(get_db)]) -> dict[str, object]:
    with db.session() as conn:
        fk_enabled = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
    return {"status": "ok", "database": "ok", "foreign_keys": bool(fk_enabled)}
