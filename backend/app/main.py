from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from runpy import run_path
from typing import Literal

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from app.auth.router import router as auth_router
from app.chat.router import router as chat_router
from app.chat.service import ChatService
from app.core.config import DeploymentColor, Settings
from app.core.errors import register_error_handlers
from app.db.connection import Database
from app.live.broadcast_router import router as broadcast_router
from app.live.broadcast_service import LiveBroadcastRegistry
from app.live.elasticsearch_repository import ElasticsearchProductRepository
from app.live.product_events import ProductEventPublisher
from app.live.router import router as live_router
from app.live.search_router import router as search_router
from app.live.signaling_router import router as signaling_router
from app.live.signaling_service import MarketSignaling
from app.live.temp_shorts_router import router as temp_shorts_router


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    deployment_color: DeploymentColor


class JenkinsTestResponse(BaseModel):
    status: Literal["ok"] = "ok"
    message: str = "젠킨스 SCM 자동 배포 테스트 성공"
    deployment_color: DeploymentColor


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    database = Database(settings)
    elasticsearch_products = ElasticsearchProductRepository(settings)
    product_events = ProductEventPublisher(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            await run_in_threadpool(database.dispose)
            await run_in_threadpool(elasticsearch_products.close)
            await run_in_threadpool(product_events.close)

    app = FastAPI(title=f"Enshora API [{settings.deployment_color}]", lifespan=lifespan)
    app.state.settings = settings
    app.state.database = database
    app.state.chat = ChatService()
    app.state.elasticsearch_products = elasticsearch_products
    app.state.product_events = product_events
    app.state.market_signaling = MarketSignaling()
    app.state.studio_rooms = {}
    app.state.live_broadcasts = LiveBroadcastRegistry()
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
    app.include_router(live_router, prefix="/api")
    app.include_router(broadcast_router, prefix="/api")
    app.include_router(search_router, prefix="/api")
    app.include_router(signaling_router, prefix="/api")
    app.include_router(temp_shorts_router, prefix="/api")
    app.include_router(chat_router, prefix="/api")

    backend_dir = Path(__file__).resolve().parents[1]
    script = Path("tests/load/product_detail_fanout.py")
    bundled_script = backend_dir / script
    script_path = bundled_script if bundled_script.is_file() else backend_dir.parent / script
    if script_path.is_file():
        load_test = run_path(str(script_path), run_name="enshora_product_detail_load_test")
        load_test["register_fanout_api"](app, database)

    @app.get("/api/health", response_model=HealthResponse, summary="배포 상태 확인")
    @app.get("/health", response_model=HealthResponse, summary="배포 상태 확인")
    async def health(response: Response) -> HealthResponse:
        response.headers["Cache-Control"] = "no-store"
        return HealthResponse(deployment_color=settings.deployment_color)

    @app.get(
        "/api/jenkins-test",
        response_model=JenkinsTestResponse,
        summary="젠킨스 배포 테스트",
    )
    async def jenkins_test(response: Response) -> JenkinsTestResponse:
        response.headers["Cache-Control"] = "no-store"
        return JenkinsTestResponse(deployment_color=settings.deployment_color)

    return app


app = create_app()
