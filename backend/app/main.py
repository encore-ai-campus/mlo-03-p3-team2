from pathlib import Path
from runpy import run_path
from typing import Literal

from fastapi import FastAPI, Response
from pydantic import BaseModel

from admin.router import router as admin_router
from app.chat.router import router as chat_router
from app.chat.service import ChatService
from app.core.config import DeploymentColor, Settings
from app.db.connection import Database
from app.live.broadcast_router import router as broadcast_router
from app.live.broadcast_service import LiveBroadcastRegistry
from app.live.events import BroadcastEventPublisher
from app.live.repository import LiveBroadcastRepository
from app.live.signaling_router import router as signaling_router
from app.live.signaling_service import MarketSignaling
from app.live.temp_shorts_router import router as temp_shorts_router
from user.application import create_app as create_user_app


class JenkinsTestResponse(BaseModel):
    status: Literal["ok"] = "ok"
    message: str = "젠킨스 SCM 자동 배포 테스트 성공"
    deployment_color: DeploymentColor


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = create_user_app(settings)
    admin_database = Database(
        settings, database_name=settings.admin_db_name, service="admin"
    )
    live_database = (
        Database(settings, database_name=settings.live_db_name, service="live")
        if settings.live_db_name is not None
        else None
    )
    app.state.chat = ChatService()
    app.state.market_signaling = MarketSignaling()
    app.state.studio_rooms = {}
    app.state.admin_database = admin_database
    app.state.live_database = live_database
    app.state.broadcast_events = BroadcastEventPublisher(settings)
    app.state.live_broadcasts = LiveBroadcastRegistry(
        LiveBroadcastRepository(live_database) if live_database is not None else None
    )
    app.include_router(broadcast_router, prefix="/api")
    app.include_router(temp_shorts_router, prefix="/api")
    app.include_router(admin_router, prefix="/api")
    app.include_router(admin_router, include_in_schema=False)
    app.include_router(signaling_router, prefix="/api")
    app.include_router(chat_router, prefix="/api")

    backend_dir = Path(__file__).resolve().parents[1]
    script = Path("tests/load/product_detail_fanout.py")
    bundled_script = backend_dir / script
    script_path = (
        bundled_script if bundled_script.is_file() else backend_dir.parent / script
    )
    if script_path.is_file():
        load_test = run_path(
            str(script_path), run_name="enshora_product_detail_load_test"
        )
        load_test["register_fanout_api"](app, app.state.database)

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
