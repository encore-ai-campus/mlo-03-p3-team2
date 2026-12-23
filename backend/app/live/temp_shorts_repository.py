import json
from pathlib import Path

from app.core.errors import AppError


def read_manifest(manifest_path: Path | None) -> list[dict[str, object]]:
    if manifest_path is None:
        raise AppError(
            503,
            "TEMP_SHORTS_NOT_CONFIGURED",
            "임시 쇼츠 manifest 경로가 설정되지 않았습니다.",
        )

    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        items = payload.get("items") if isinstance(payload, dict) else payload
        if not isinstance(items, list) or not all(
            isinstance(item, dict) for item in items
        ):
            raise ValueError("쇼츠 항목은 객체 배열이어야 합니다.")
        return items
    except (OSError, ValueError) as exc:
        raise AppError(
            503,
            "TEMP_SHORTS_UNAVAILABLE",
            "임시 쇼츠 manifest를 읽을 수 없거나 형식이 잘못되었습니다.",
        ) from exc
