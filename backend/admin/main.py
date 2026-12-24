from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from admin.router import router
from app.core.config import DeploymentColor, Settings
from app.core.errors import register_error_handlers
from app.db.connection import Database


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    deployment_color: DeploymentColor


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    database = Database(settings, database_name=settings.admin_db_name, service="admin")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            await run_in_threadpool(database.dispose)

    app = FastAPI(
        title=f"Enshora Admin API [{settings.deployment_color}]", lifespan=lifespan
    )
    app.state.settings = settings
    app.state.database = database
    app.state.admin_database = database
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type", "X-Admin-Signup-Key"],
    )
    register_error_handlers(app)
    app.include_router(router, prefix="/api")
    app.include_router(router, include_in_schema=False)

    @app.get("/api/health", response_model=HealthResponse, summary="배포 상태 확인")
    @app.get("/health", response_model=HealthResponse, summary="배포 상태 확인")
    async def health(response: Response) -> HealthResponse:
        response.headers["Cache-Control"] = "no-store"
        return HealthResponse(deployment_color=settings.deployment_color)

    return app


app = create_app()
