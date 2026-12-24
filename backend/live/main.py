from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

import uvicorn
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from app.chat.router import router as chat_router
from app.chat.service import ChatService
from app.core.config import DeploymentColor, Settings
from app.core.errors import register_error_handlers
from app.db.connection import Database
from app.live.auth import get_signed_chat_user_id
from app.live.broadcast_router import router as broadcast_router
from app.live.broadcast_service import LiveBroadcastRegistry
from app.live.events import BroadcastEventPublisher
from app.live.repository import LiveBroadcastRepository
from app.live.signaling_router import router as signaling_router
from app.live.signaling_service import MarketSignaling

PORT = 8300


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: Literal["live"] = "live"
    deployment_color: DeploymentColor


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    database = Database(settings, database_name=settings.live_db_name, service="live")
    broadcast_events = BroadcastEventPublisher(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            await run_in_threadpool(database.dispose)
            await run_in_threadpool(broadcast_events.close)

    app = FastAPI(title="Enshora Live API", lifespan=lifespan)
    app.state.settings = settings
    app.state.database = database
    app.state.broadcast_events = broadcast_events
    app.state.live_broadcasts = LiveBroadcastRegistry(LiveBroadcastRepository(database))
    app.state.market_signaling = MarketSignaling()
    app.state.studio_rooms = {}
    app.state.chat = ChatService()
    app.state.chat_identity_resolver = get_signed_chat_user_id
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )
    register_error_handlers(app)
    app.include_router(broadcast_router, prefix="/api")
    app.include_router(signaling_router, prefix="/api")
    app.include_router(chat_router, prefix="/api")

    @app.get("/health", response_model=HealthResponse)
    @app.get("/api/health", response_model=HealthResponse)
    async def health(response: Response) -> HealthResponse:
        response.headers["Cache-Control"] = "no-store"
        return HealthResponse(deployment_color=settings.deployment_color)

    return app


app = create_app()


if __name__ == "__main__":
    uvicorn.run("live.main:app", host="0.0.0.0", port=PORT)
