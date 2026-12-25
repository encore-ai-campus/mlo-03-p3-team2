from typing import Literal

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel

PORT = 8300


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: Literal["live"] = "live"


def create_app() -> FastAPI:
    app = FastAPI(title="Enshora Live API")

    @app.get("/health", response_model=HealthResponse)
    @app.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse()

    return app


app = create_app()

if __name__ == "__main__":
    uvicorn.run("live.main:app", host="0.0.0.0", port=PORT)
