from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from video.application import create_app
from video.config import Settings


@pytest.fixture
def client(schema: str) -> Iterator[TestClient]:
    settings = Settings(database_url="sqlite:///:memory:", deployment_color="green")
    app = create_app(settings)
    with TestClient(app) as client:
        with app.state.database.get_engine().begin() as conn:
            for statement in schema.strip().rstrip(";").split(";"):
                conn.execute(text(statement))
            conn.execute(
                text("""
                INSERT INTO broadcast_catalog
                       (broadcast_id, route_key, title, channel_id, category_id, is_deleted)
                VALUES (11, 'live-a', '과일 방송', 1, 1, 0)
                     , (12, 'live-b', '딸기 방송', 2, 1, 0)
                     , (13, 'live-c', '생활 방송', 1, 2, 0)
                     , (14, 'live-d', '삭제 방송', 1, 2, 1)
            """)
            )
            conn.execute(
                text("""
                INSERT INTO video_assets
                       (id, route_key, asset_type, broadcast_id, title, video_title, video_url)
                VALUES (1, 'clip-a',   'clip',   11, '사과', '아침', '/1')
                     , (2, 'replay-a', 'replay', 11, '사과', '아침', '/2')
                     , (4, 'clip-b',   'clip',   12, '딸기', NULL, '/4')
                     , (5, 'replay-b', 'replay', 12, '딸기', NULL, '/5')
                     , (6, 'clip-c',   'clip',   13, '수건', NULL, '/6')
                     , (7, 'replay-c', 'replay', 13, '수건', NULL, '/7')
            """)
            )
        yield client


@pytest.mark.parametrize("path", ["/health", "/api/health", "/api/video/health"])
def test_health(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "video",
        "deployment_color": "green",
    }
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("kind", ["clip", "replay"])
def test_list_and_cursor(client: TestClient, kind: str) -> None:
    path = f"/api/video/{kind}s"
    response = client.get(path)
    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["route_key"] for item in items] == [f"{kind}-{key}" for key in "abc"]
    assert all(item["broadcast_type"] == kind for item in items)
    assert items[1]["like_count"] == 0
    first = client.get(path, params={"limit": 2}).json()
    assert first == {"items": items[:2], "next_after_id": items[1]["id"]}
    last = client.get(path, params={"limit": 2, "after_id": first["next_after_id"]})
    assert last.json() == {"items": items[2:], "next_after_id": None}


@pytest.mark.parametrize("kind", ["clip", "replay"])
@pytest.mark.parametrize(
    ("query", "keys"),
    [
        ("category_id=1", "ab"),
        ("channel_id=1", "abc"),
        ("q=사과", "a"),
        ("q=아침", "a"),
        ("category_id=1&q=딸기", "b"),
        ("category_id=2&q=딸기", ""),
    ],
)
def test_filters(client: TestClient, kind: str, query: str, keys: str) -> None:
    response = client.get(f"/api/video/{kind}s?{query}")
    assert response.status_code == 200
    assert [item["route_key"] for item in response.json()["items"]] == [
        f"{kind}-{key}" for key in keys
    ]


@pytest.mark.parametrize("kind", ["clip", "replay"])
@pytest.mark.parametrize("query", ["limit=101", "limit=0", "after_id=-1", "q= "])
def test_invalid_query(client: TestClient, kind: str, query: str) -> None:
    response = client.get(f"/api/video/{kind}s?{query}")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(("kind", "other"), [("clip", "replay"), ("replay", "clip")])
def test_missing_or_wrong_type(client: TestClient, kind: str, other: str) -> None:
    for key in ("missing", "live-a", f"{other}-a"):
        response = client.get(f"/api/video/{kind}s/{key}")
        assert response.status_code == 404
        assert response.json() == {
            "error": {
                "code": "NOT_FOUND",
                "message": "요청한 데이터를 찾을 수 없습니다.",
            }
        }


@pytest.mark.parametrize("kind", ["clip", "replay"])
def test_detail(client: TestClient, kind: str) -> None:
    path = f"/api/video/{kind}s"
    response = client.get(f"{path}/{kind}-a")
    assert response.status_code == 200
    item = response.json()
    assert item == client.get(path).json()["items"][0]
    assert item["route_key"] == f"{kind}-a"
    assert "channel_id" not in item
    assert "channel_name" not in item
    assert item["category_name"] is None
    assert item["like_count"] == 0
    assert item["status"] == "published"
    assert item["broadcast_id"] == 11
    assert item["broadcast_title"] == "과일 방송"
    assert item["description"] is None
    assert item["created_at"]


ASSETS = "/api/video/assets"
NEW = {"route_key": "new", "asset_type": "clip", "title": "영상", "video_url": "/new"}


@pytest.mark.parametrize("broadcast_id", [None, 11, 14, 99])
def test_create(client: TestClient, broadcast_id: int | None) -> None:
    data = dict(NEW, broadcast_id=broadcast_id)
    response = client.post(ASSETS, json=data)
    assert response.status_code == 201
    item = response.json()
    assert item["broadcast_id"] == broadcast_id
    assert item["broadcast_route_key"] == ("live-a" if broadcast_id == 11 else None)
    assert item["broadcast_title"] == ("과일 방송" if broadcast_id == 11 else None)
    assert item["duration_sec"] == 0
    assert item["status"] == "published"
    assert client.get(f"{ASSETS}/{item['id']}").json() == item
    assert client.get("/api/video/clips/new").json() == item
    assert client.post(ASSETS, json=data).status_code == 409
    assert client.get(f"{ASSETS}/999").status_code == 404


@pytest.mark.parametrize("status", ["processing", "archived", "deleted"])
@pytest.mark.parametrize("kind", ["clip", "replay"])
def test_visibility(client: TestClient, status: str, kind: str) -> None:
    response = client.post(ASSETS, json=dict(NEW, status=status, asset_type=kind))
    assert response.status_code == 201
    item = response.json()
    path = f"/api/video/{kind}s"
    assert item not in client.get(path).json()["items"]
    assert client.get(f"{path}/new").status_code == 404
    result = client.get(f"{ASSETS}/{item['id']}")
    assert result.status_code == (404 if status == "deleted" else 200)
