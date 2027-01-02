from collections.abc import AsyncIterator
from contextlib import ExitStack, asynccontextmanager
from typing import Literal

import httpx
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from user.auth.router import router as auth_router
from user.catalog.router import router as catalog_router
from user.catalog.search_events import SearchEventPublisher
from user.commerce.router import router as commerce_router
from user.config import DeploymentColor, Settings
from user.db import Database
from user.errors import register_error_handlers
from user.product.crawler_router import router as crawler_router
from user.product.router import router as product_router
from user.product.router import view_router as product_view_router
from user.product.search import create_search_client


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    deployment_color: DeploymentColor


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    database = Database(settings)
    search_events = SearchEventPublisher(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            with ExitStack() as clients:
                app.state.admin_api = clients.enter_context(
                    httpx.Client(base_url=settings.admin_api_base_url, timeout=3.0)
                )
                if settings.product_search_backend == "elasticsearch":
                    app.state.product_search_es = clients.enter_context(
                        create_search_client(settings)
                    )
                yield
        finally:
            await run_in_threadpool(search_events.close)
            await run_in_threadpool(database.dispose)

    app = FastAPI(title=f"Enshora API [{settings.deployment_color}]", lifespan=lifespan)
    app.state.settings = settings
    app.state.database = database
    app.state.search_events = search_events
    app.state.product_search_es = None
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    register_error_handlers(app)
    app.include_router(auth_router, prefix="/api")
    app.include_router(auth_router, include_in_schema=False)
    for router in (
        catalog_router,
        product_router,
        product_view_router,
        commerce_router,
    ):
        app.include_router(router, prefix="/api")
    if settings.crawler_api_enabled:
        app.include_router(crawler_router, prefix="/api")

    @app.get("/api/health", response_model=HealthResponse, summary="배포 상태 확인")
    @app.get("/health", response_model=HealthResponse, summary="배포 상태 확인")
    async def health(response: Response) -> HealthResponse:
        response.headers["Cache-Control"] = "no-store"
        return HealthResponse(deployment_color=settings.deployment_color)

    return app
