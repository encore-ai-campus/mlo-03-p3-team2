from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from app.core.config import DeploymentColor, Settings
from app.core.errors import register_error_handlers
from app.db.connection import Database
from user.auth.router import router as auth_router
from user.broadcast.router import router as broadcast_router
from user.catalog.router import router as catalog_router
from user.chat.router import router as chat_router
from user.commerce.router import router as commerce_router
from user.product.router import router as product_router
from user.studio.router import router as studio_router


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    deployment_color: DeploymentColor


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    database = Database(settings, database_name=settings.user_db_name, service="user")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            await run_in_threadpool(database.dispose)

    app = FastAPI(title=f"Enshora API [{settings.deployment_color}]", lifespan=lifespan)
    app.state.settings = settings
    app.state.database = database
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Admin-Signup-Key"],
    )
    register_error_handlers(app)
    app.include_router(auth_router, prefix="/api")
    app.include_router(auth_router, include_in_schema=False)
    for router in (
        catalog_router,
        broadcast_router,
        product_router,
        chat_router,
        commerce_router,
        studio_router,
    ):
        app.include_router(router, prefix="/api")

    @app.get("/api/health", response_model=HealthResponse, summary="배포 상태 확인")
    @app.get("/health", response_model=HealthResponse, summary="배포 상태 확인")
    async def health(response: Response) -> HealthResponse:
        response.headers["Cache-Control"] = "no-store"
        return HealthResponse(deployment_color=settings.deployment_color)

    return app
