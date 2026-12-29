from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

import httpx
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from admin.analytics.router import analytics_router, pipeline_router
from admin.auth.router import router as auth_router
from admin.channels.router import router as channels_router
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

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        user_api = httpx.Client(
            base_url=f"{str(settings.admin_user_api_base_url).rstrip('/')}/",
            timeout=3.0,
        )
        app.state.user_api = user_api
        try:
            yield
        finally:
            user_api.close()
            await run_in_threadpool(database.dispose)

    app = FastAPI(title="Enshora Admin API", lifespan=lifespan)
    app.state.settings = settings
    app.state.database = database
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Admin-Signup-Key"],
    )
    register_error_handlers(app)
    app.include_router(auth_router)
    app.include_router(channels_router)
    app.include_router(dashboard_router)
    app.include_router(pipeline_router)
    app.include_router(analytics_router)

    @app.get("/health", response_model=HealthResponse)
    @app.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse()

    @app.get("/api/admin/health", response_model=DeploymentHealthResponse)
    def deployment_health(response: Response) -> DeploymentHealthResponse:
        response.headers["Cache-Control"] = "no-store"
        return DeploymentHealthResponse(deployment_color=settings.deployment_color)

    return app
