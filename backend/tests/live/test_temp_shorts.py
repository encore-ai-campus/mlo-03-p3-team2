import json
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app

TEMP_SHORTS_PATH = "/api/temp/shorts"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _client(manifest: Path | None) -> AsyncClient:
    settings = Settings(
        temp_shorts_manifest_path=manifest, temp_shorts_media_base_url="/media/"
    )
    return AsyncClient(
        transport=ASGITransport(app=create_app(settings)), base_url="http://testserver"
    )


@pytest.mark.anyio
async def test_list_all_shorts_and_reload_manifest(tmp_path: Path) -> None:
    manifest = tmp_path / "manifest.json"
    items = [{"id": i, "video_file": f"{i}.webm"} for i in range(21)]
    manifest.write_text(json.dumps(items), encoding="utf-8")
    async with _client(manifest) as client:
        response = await client.get(TEMP_SHORTS_PATH)
        assert response.status_code == 200
        assert "x-api-status" not in response.headers
        assert response.json() == [
            {"id": str(i), "video_url": f"/media/{i}.webm", "thumbnail_url": None}
            for i in range(21)
        ]

        item = {
            "pixabay_id": 11620,
            "short_file": "shorts/a#?%.mp4",
            "thumbnail_file": "shorts/b %?#.jpg",
        }
        manifest.write_text(json.dumps({"items": [item]}), encoding="utf-8")
        response = await client.get(TEMP_SHORTS_PATH)
        assert response.json() == [
            {
                "id": "11620",
                "video_url": "/media/a%23%3F%25.mp4",
                "thumbnail_url": "/media/b%20%25%3F%23.jpg",
            }
        ]


@pytest.mark.anyio
async def test_reject_unsafe_paths_and_wrong_extensions(tmp_path: Path) -> None:
    manifest = tmp_path / "manifest.json"
    paths = [
        "../a.mp4",
        "nested/a.mp4",
        "shorts/sub/a.mp4",
        "/a.mp4",
        r"shorts\a.mp4",
        "a.jpg",
    ]
    items = [{"short_file": path} for path in paths]
    items.extend(
        [
            {"id": "a", "short_file": "a.mov", "thumbnail_file": "../a.png"},
            {"id": "b", "short_file": "b.mp4", "thumbnail_file": "b.mp4"},
        ]
    )
    manifest.write_text(json.dumps(items), encoding="utf-8")
    async with _client(manifest) as client:
        response = await client.get(TEMP_SHORTS_PATH)
    assert response.json() == [
        {"id": "a", "video_url": "/media/a.mov", "thumbnail_url": None},
        {"id": "b", "video_url": "/media/b.mp4", "thumbnail_url": None},
    ]


@pytest.mark.anyio
async def test_unconfigured_manifest() -> None:
    async with _client(None) as client:
        response = await client.get(TEMP_SHORTS_PATH)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "TEMP_SHORTS_NOT_CONFIGURED"


@pytest.mark.anyio
@pytest.mark.parametrize("content", [None, "{invalid", "{}", '{"items": {}}', "[null]"])
async def test_missing_or_invalid_manifest(tmp_path: Path, content: str | None) -> None:
    manifest = tmp_path / "manifest.json"
    if content is not None:
        manifest.write_text(content, encoding="utf-8")
    async with _client(manifest) as client:
        response = await client.get(TEMP_SHORTS_PATH)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "TEMP_SHORTS_UNAVAILABLE"


@pytest.mark.parametrize("url", ["", "media", "//other", "/a b", "/a\n", r"/\other"])
def test_invalid_media_base_url(url: str) -> None:
    with pytest.raises(ValidationError, match="temp_shorts_media_base_url"):
        Settings(temp_shorts_media_base_url=url)


def test_temp_shorts_openapi_explicitly_marks_temporary() -> None:
    operation = create_app(Settings()).openapi()["paths"][TEMP_SHORTS_PATH]["get"]
    assert operation["summary"] == "[임시] 쇼츠 파일 목록 조회"
    assert operation["tags"] == ["[임시] 쇼츠"]
    assert "임시 API" in operation["description"]
    assert not operation.get("parameters")
