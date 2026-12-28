from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from admin.auth.router import router as auth_router
from admin.config import DeploymentColor, Settings
from admin.dashboard.router import router as dashboard_router
from admin.db import Database
from admin.errors import register_error_handlers


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: Literal["admin"] = "admin"


class DeploymentHealthResponse(HealthResponse):
    deployment_color: DeploymentColor


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    database = Database(settings)
    source_database = (
        Database(settings, is_source=True)
        if settings.admin_source_database_url is not None
        else None
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            await run_in_threadpool(database.dispose)
            if source_database is not None:
                await run_in_threadpool(source_database.dispose)

    app = FastAPI(title="Enshora Admin API", lifespan=lifespan)
    app.state.settings = settings
    app.state.database = database
    app.state.source_database = source_database
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type", "X-Admin-Signup-Key"],
    )
    register_error_handlers(app)
    app.include_router(auth_router)
    app.include_router(dashboard_router)

    @app.get("/health", response_model=HealthResponse)
    @app.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse()

    @app.get("/api/admin/health", response_model=DeploymentHealthResponse)
    def deployment_health(response: Response) -> DeploymentHealthResponse:
        response.headers["Cache-Control"] = "no-store"
        return DeploymentHealthResponse(deployment_color=settings.deployment_color)

    return app
