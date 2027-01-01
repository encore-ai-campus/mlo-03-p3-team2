import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

import httpx
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from live.broadcast.crawler_router import router as crawler_router
from live.broadcast.router import legacy_router
from live.broadcast.router import router as broadcast_router
from live.chat.router import router as chat_router
from live.config import DeploymentColor, Settings
from live.db import Database
from live.errors import register_error_handlers
from live.media.router import router as media_router
from live.studio.router import router as studio_router

logger = logging.getLogger("uvicorn.error")


class HealthResponse(BaseModel):
    service: Literal["live"] = "live"
    status: Literal["ok"] = "ok"
    deployment_color: DeploymentColor


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.database = Database(settings)
        app.state.db_slots = asyncio.Semaphore(10)
        logger.info("라이브 서비스 시작 (%s)", settings.deployment_color)
        with (
            httpx.Client(base_url=settings.user_api_base_url) as user_api,
            httpx.Client(base_url=settings.admin_api_base_url) as admin_api,
            httpx.Client(base_url=settings.media_api_base_url) as media_api,
        ):
            app.state.user_api = user_api
            app.state.admin_api = admin_api
            app.state.media_api = media_api
            try:
                yield
            finally:
                await run_in_threadpool(app.state.database.dispose)
                logger.info("라이브 서비스 종료")

    app = FastAPI(
        title=f"Enshora Live API [{settings.deployment_color}]", lifespan=lifespan
    )
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    register_error_handlers(app)
    app.state.rooms = {}
    for router in (broadcast_router, chat_router, studio_router):
        app.include_router(router, prefix="/api/live")
    for router in (legacy_router, chat_router, studio_router):
        app.include_router(router, prefix="/api", include_in_schema=False)
    app.include_router(media_router)
    if settings.crawler_api_enabled:
        url = settings.get_database_url()
        if url.get_backend_name() != "sqlite" and url.database != "enshora_live":
            raise ValueError(
                "크롤러 방송 연결은 enshora_live에서만 사용할 수 있습니다."
            )
        app.include_router(crawler_router)

    @app.get(
        "/api/live/health", response_model=HealthResponse, summary="배포 상태 확인"
    )
    @app.get("/api/health", response_model=HealthResponse, summary="배포 상태 확인")
    @app.get("/health", response_model=HealthResponse, summary="배포 상태 확인")
    async def health(response: Response) -> HealthResponse:
        response.headers["Cache-Control"] = "no-store"
        return HealthResponse(deployment_color=settings.deployment_color)

    return app
