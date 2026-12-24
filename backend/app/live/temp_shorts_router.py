from typing import Annotated

from fastapi import APIRouter, Query, Request, Response

from app.live.schemas import TempShortItem
from app.live.temp_shorts_service import list_shorts
from user.auth.schemas import ErrorResponse

router = APIRouter(tags=["[임시] 쇼츠"])


@router.get(
    "/temp/shorts",
    response_model=list[TempShortItem],
    summary="[임시] 쇼츠 파일 목록 조회",
    description=(
        "DB 연동 전까지 서버의 manifest에서 쇼츠 영상과 썸네일 URL 목록을 반환하는 임시 API입니다. "
        "잘못된 영상 경로는 목록에서 제외하고, 썸네일 경로가 없거나 잘못되면 null을 반환합니다. "
        "shuffle=true와 limit를 조합하면 매 요청마다 무작위 쇼츠 목록을 내려줍니다."
    ),
    responses={503: {"model": ErrorResponse}},
)
def list_temp_shorts(
    request: Request,
    response: Response,
    shuffle: Annotated[
        bool, Query(description="쇼츠 목록을 무작위로 섞어 반환합니다.")
    ] = False,
    limit: Annotated[
        int | None, Query(ge=1, le=200, description="반환할 최대 쇼츠 개수입니다.")
    ] = None,
) -> list[TempShortItem]:
    response.headers["Cache-Control"] = "no-store"
    settings = request.app.state.settings
    return list_shorts(
        settings.temp_shorts_manifest_path,
        settings.temp_shorts_media_base_url,
        shuffle=shuffle,
        limit=limit,
    )
