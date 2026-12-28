"""FastAPI application factory and lifespan management."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from sage import __version__
from sage.api.v1 import (
    analyses,
    artifacts,
    clients,
    health,
    integrations,
    models,
    problems,
    projects,
    sources,
    workspaces,
)
from sage.core.config import Settings
from sage.core.exceptions import ConflictError, NotFoundError, ProviderError, ValidationError
from sage.core.logging import configure_logging, get_logger
from sage.storage.factory import create_database_manager
from sage.storage.filestore import FileStore


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or Settings()
    if not cfg.is_loopback_host() and not cfg.api_key and not cfg.allow_unauthenticated_remote:
        raise ValidationError("SAGE_API_KEY must be configured when binding to a non-loopback host")
    if not cfg.is_loopback_host() and not cfg.api_key and not cfg.allow_unauthenticated_remote:
        raise ValidationError("SAGE_API_KEY must be configured when binding to a non-loopback host")
    configure_logging(cfg.resolved_log_level(), env=cfg.env)
    logger = get_logger("api")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        cfg.ensure_directories()
        db = create_database_manager(cfg)
        applied = db.migrate()
        db.seed_defaults(cfg)
        app.state.settings = cfg
        app.state.db = db
        app.state.filestore = FileStore(cfg.resolved_files_dir, cfg.resolved_artifacts_dir)
        logger.info("SAGE API initialized", extra={"extra_data": {"applied_migrations": applied}})
        try:
            yield
        finally:
            db.close()

    app = FastAPI(title="SAGE API", version=__version__, lifespan=lifespan)

    origins = [o.strip() for o in cfg.cors_origins.split(",") if o.strip()]
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.exception_handler(NotFoundError)
    async def not_found_handler(_: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)})

    @app.exception_handler(ConflictError)
    async def conflict_handler(_: Request, exc: ConflictError) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": str(exc)})

    @app.exception_handler(ValidationError)
    async def validation_handler(_: Request, exc: ValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": str(exc)},
        )

    @app.exception_handler(ProviderError)
    async def provider_error_handler(_: Request, exc: ProviderError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"detail": str(exc)},
        )

    app.include_router(health.router, prefix="/api/v1")
    app.include_router(workspaces.router, prefix="/api/v1")
    app.include_router(clients.router, prefix="/api/v1")
    app.include_router(projects.router, prefix="/api/v1")
    app.include_router(sources.router, prefix="/api/v1")
    app.include_router(models.router, prefix="/api/v1")
    app.include_router(analyses.router, prefix="/api/v1")
    app.include_router(artifacts.router, prefix="/api/v1")
    app.include_router(problems.router, prefix="/api/v1")
    app.include_router(integrations.router, prefix="/api/v1")
    return app
