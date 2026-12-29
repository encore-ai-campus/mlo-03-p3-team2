from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from live.db import Conn, require_writable
from live.errors import AppError
from live.studio import repository


def require_local(request: Request) -> None:
    # MediaMTX는 Live와 같은 VM에서 호출한다.
    if request.client is None or request.client.host != "127.0.0.1":
        raise AppError(403, "LOCAL_ONLY", "같은 서버에서만 호출할 수 있습니다.")


router = APIRouter(
    prefix="/api/internal/media",
    include_in_schema=False,
    dependencies=[Depends(require_local), Depends(require_writable)],
)


@router.post("/online", status_code=204)
def online(
    route_key: Annotated[str, Query(min_length=1, max_length=50)], conn: Conn
) -> None:
    repository.publish(conn, route_key)
