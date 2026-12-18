from typing import Literal

from fastapi import FastAPI, Response
from pydantic import BaseModel

from app.core.config import DeploymentColor, Settings


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    deployment_color: DeploymentColor


def create_app() -> FastAPI:
    settings = Settings()
    app = FastAPI(title=f"Live Commerce API [{settings.deployment_color}]")

    @app.get("/api/health", response_model=HealthResponse, summary="배포 상태 확인")
    @app.get("/health", response_model=HealthResponse, summary="배포 상태 확인")
    async def health(response: Response) -> HealthResponse:
        response.headers["Cache-Control"] = "no-store"
        return HealthResponse(deployment_color=settings.deployment_color)

    return app


app = create_app()
