from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.db.connection import Database
from app.live.events import BroadcastEventConsumer
from video.router import router as video_router
from video.schemas import HealthResponse

PORT = 8200


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    database = Database(settings, database_name=settings.video_db_name, service="video")
    broadcast_event_consumer = BroadcastEventConsumer(settings, database, "video")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        broadcast_event_consumer.start()
        try:
            yield
        finally:
            broadcast_event_consumer.stop()
            await run_in_threadpool(database.dispose)

    app = FastAPI(title="Enshora Video API", lifespan=lifespan)
    app.state.settings = settings
    app.state.database = database
    app.state.broadcast_event_consumer = broadcast_event_consumer
    app.include_router(video_router, prefix="/api")

    @app.get("/health", response_model=HealthResponse)
    @app.get("/api/video/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse()

    return app


app = create_app()


if __name__ == "__main__":
    uvicorn.run("video.main:app", host="0.0.0.0", port=PORT)
