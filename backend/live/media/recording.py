import httpx

from live.errors import AppError


def disable_recording(media_api: httpx.Client, route_key: str) -> None:
    try:
        media_api.post(
            f"/config/paths/replace/media/{route_key}", json={"record": False}
        ).raise_for_status()
    except httpx.HTTPError as exc:
        raise AppError(
            503, "MEDIA_UNAVAILABLE", "녹화 설정을 바꾸지 못했습니다."
        ) from exc
