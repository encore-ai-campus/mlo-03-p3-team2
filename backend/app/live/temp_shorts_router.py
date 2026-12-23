from fastapi import APIRouter, Request

from app.auth.schemas import ErrorResponse
from app.live.schemas import TempShortItem
from app.live.temp_shorts_service import list_shorts

router = APIRouter(tags=["[임시] 쇼츠"])


@router.get(
    "/temp/shorts",
    response_model=list[TempShortItem],
    summary="[임시] 쇼츠 파일 목록 조회",
    description=(
        "DB 연동 전까지 서버의 manifest에서 쇼츠 영상과 썸네일 URL 목록을 반환하는 임시 API입니다. "
        "잘못된 영상 경로는 목록에서 제외하고, 썸네일 경로가 없거나 잘못되면 null을 반환합니다."
    ),
    responses={503: {"model": ErrorResponse}},
)
def list_temp_shorts(request: Request) -> list[TempShortItem]:
    settings = request.app.state.settings
    return list_shorts(
        settings.temp_shorts_manifest_path, settings.temp_shorts_media_base_url
    )
