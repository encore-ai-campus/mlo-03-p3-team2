import uvicorn
from fastapi import FastAPI

from app.core.config import Settings
from app.db.connection import Database
from video.router import router as video_router
from video.schemas import HealthResponse

PORT = 8200


def create_app(settings: Settings | None = None) -> FastAPI:
    app = FastAPI(title="Enshora Video API")
    app.state.database = Database(settings or Settings())
    app.include_router(video_router, prefix="/api")

    @app.get("/health", response_model=HealthResponse)
    @app.get("/api/video/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse()

    return app


app = create_app()


if __name__ == "__main__":
    uvicorn.run("video.main:app", host="0.0.0.0", port=PORT)
