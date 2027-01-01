import logging
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from typing import Literal

import httpx
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from video.asset.router import router as asset_router
from video.config import DeploymentColor, Settings
from video.db import Database
from video.errors import register_error_handlers

logger = logging.getLogger("uvicorn.error")


class HealthResponse(BaseModel):
    service: Literal["video"] = "video"
    status: Literal["ok"] = "ok"
    deployment_color: DeploymentColor


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.database = Database(settings)
        logger.info("영상 서비스 시작 (%s)", settings.deployment_color)
        try:
            with (
                httpx.Client(base_url=settings.live_api_url, timeout=2) as live_api,
                ThreadPoolExecutor(max_workers=8) as pool,
            ):
                app.state.live_api = live_api
                app.state.like_pool = pool
                yield
        finally:
            await run_in_threadpool(app.state.database.dispose)
            logger.info("영상 서비스 종료")

    app = FastAPI(
        title=f"Enshora Video API [{settings.deployment_color}]", lifespan=lifespan
    )
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )
    register_error_handlers(app)
    app.include_router(asset_router, prefix="/api/video")

    @app.get(
        "/api/video/health", response_model=HealthResponse, summary="배포 상태 확인"
    )
    @app.get("/api/health", response_model=HealthResponse, summary="배포 상태 확인")
    @app.get("/health", response_model=HealthResponse, summary="배포 상태 확인")
    async def health(response: Response) -> HealthResponse:
        response.headers["Cache-Control"] = "no-store"
        return HealthResponse(deployment_color=settings.deployment_color)

    return app
