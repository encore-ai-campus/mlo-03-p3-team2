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
from app.live.events import BroadcastEventConsumer
from user.auth.router import router as auth_router
from user.product.elasticsearch_repository import ElasticsearchProductRepository
from user.product.fanout_router import router as fanout_router
from user.product.product_events import ProductEventPublisher
from user.product.router import router as product_router
from user.product.search_router import router as search_router


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    deployment_color: DeploymentColor


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    database = Database(settings, database_name=settings.user_db_name, service="user")
    elasticsearch_products = ElasticsearchProductRepository(settings)
    product_events = ProductEventPublisher(settings)
    broadcast_event_consumer = BroadcastEventConsumer(settings, database, "user")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        broadcast_event_consumer.start()
        try:
            yield
        finally:
            broadcast_event_consumer.stop()
            await run_in_threadpool(database.dispose)
            for state_name in ("admin_database", "live_database"):
                service_database = getattr(app.state, state_name, None)
                if service_database is not None:
                    await run_in_threadpool(service_database.dispose)
            broadcast_event_publisher = getattr(app.state, "broadcast_events", None)
            if broadcast_event_publisher is not None:
                await run_in_threadpool(broadcast_event_publisher.close)
            await run_in_threadpool(elasticsearch_products.close)
            await run_in_threadpool(product_events.close)

    app = FastAPI(title=f"Enshora API [{settings.deployment_color}]", lifespan=lifespan)
    app.state.settings = settings
    app.state.database = database
    app.state.elasticsearch_products = elasticsearch_products
    app.state.product_events = product_events
    app.state.broadcast_event_consumer = broadcast_event_consumer
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["Authorization", "Content-Type", "X-Admin-Signup-Key"],
    )
    register_error_handlers(app)
    app.include_router(auth_router, prefix="/api")
    app.include_router(auth_router, include_in_schema=False)
    app.include_router(product_router, prefix="/api")
    app.include_router(search_router, prefix="/api")
    app.include_router(fanout_router, prefix="/api")

    @app.get("/api/health", response_model=HealthResponse, summary="배포 상태 확인")
    @app.get("/health", response_model=HealthResponse, summary="배포 상태 확인")
    async def health(response: Response) -> HealthResponse:
        response.headers["Cache-Control"] = "no-store"
        return HealthResponse(deployment_color=settings.deployment_color)

    return app
