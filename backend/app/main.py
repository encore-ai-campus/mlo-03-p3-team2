from typing import Literal

from fastapi import FastAPI, Response
from pydantic import BaseModel

from app.core.config import DeploymentColor, Settings


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    deployment_color: DeploymentColor


class JenkinsTestResponse(BaseModel):
    status: Literal["ok"] = "ok"
    message: str = "젠킨스 SCM 자동 배포 테스트 성공"
    deployment_color: DeploymentColor


def create_app() -> FastAPI:
    settings = Settings()
    app = FastAPI(title=f"Live Commerce API [{settings.deployment_color}]")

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
