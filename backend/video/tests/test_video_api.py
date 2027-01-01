from collections.abc import Iterator

import httpx
import pytest
from cachetools import TTLCache
from fastapi.testclient import TestClient
from sqlalchemy import text

from video.application import create_app
from video.config import Settings
from video.sync.broadcast_catalog import apply_broadcast_event, apply_like_event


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
                       (broadcast_id, route_key, title, category_id, is_deleted)
                VALUES (11, 'live-a', '과일 방송', 1, 0)
                     , (12, 'live-b', '딸기 방송', 1, 0)
                     , (13, 'live-c', '생활 방송', 2, 0)
                     , (14, 'live-d', '삭제 방송', 2, 1)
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
    assert [item["id"] for item in items] == (
        [6, 4, 1] if kind == "clip" else [7, 5, 2]
    )
    assert [item["route_key"] for item in items] == [f"{kind}-{key}" for key in "cba"]
    assert [item["broadcast_key"] for item in items] == ["live-c", "live-b", "live-a"]
    assert all(item["broadcast_type"] == kind for item in items)
    assert items[1]["like_count"] == 0
    first = client.get(path, params={"limit": 2}).json()
    assert first == {"items": items[:2], "next_after_id": items[1]["id"]}
    last = client.get(path, params={"limit": 2, "after_id": first["next_after_id"]})
    assert last.json() == {"items": items[2:], "next_after_id": None}


def test_shuffled_clips(client: TestClient) -> None:
    with client.app.state.database.get_engine().begin() as conn:
        conn.execute(
            text("""
            UPDATE broadcast_catalog
            SET    started_at = CASE WHEN broadcast_id = 11 THEN '2026-02-01 00:00:00'
                                     ELSE '2026-01-01 00:00:00' END
                 , broadcast_type = CASE WHEN broadcast_id = 13 THEN 'replay'
                                         ELSE 'live' END
        """)
        )
        conn.execute(
            text("""
            INSERT INTO video_assets
                   (id, route_key, asset_type, broadcast_id, title, video_url)
            VALUES (8, 'clip-d', 'clip', 11, '사과', '/8')
                 , (9, 'clip-e', 'clip', NULL, '수건', '/9')
                 , (10, 'clip-f', 'clip', 12, '딸기', '/10')
        """)
        )

    path = "/api/video/clips?shuffle=true&limit=5"
    first = client.get(path).json()
    ids = [item["id"] for item in first["items"]]
    assert ids[:3] == [8, 1, 10]
    keys = [item["broadcast_key"] for item in first["items"]]
    assert keys[:3] == ["live-a", "live-a", "live-b"]
    assert sorted(ids[3:]) == [6, 9]
    assert first["next_after_id"] == 1

    more = client.get(f"{path}&after_id=1").json()
    assert sorted(item["id"] for item in more["items"]) == [6, 9]
    assert more["next_after_id"] is None

    full = client.get("/api/video/clips?shuffle=true&after_id=1&limit=2").json()
    assert full["next_after_id"] == 2
    past = client.get(f"{path}&live_first_limit=0&q=수건").json()
    assert sorted(item["id"] for item in past["items"]) == [6, 9]


@pytest.mark.parametrize("kind", ["clip", "replay"])
@pytest.mark.parametrize(
    ("query", "keys"),
    [
        ("category_id=1", "ba"),
        ("channel_id=1", "cba"),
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
    assert item == client.get(path).json()["items"][-1]
    assert item["route_key"] == f"{kind}-a"
    assert "channel_id" not in item
    assert "channel_name" not in item
    assert item["category_name"] is None
    assert item["like_count"] == 0
    assert item["status"] == "published"
    assert item["broadcast_id"] == 11
    assert item["broadcast_key"] == "live-a"
    assert item["broadcast_title"] == "과일 방송"
    assert item["description"] is None
    assert item["created_at"]


def test_video_likes(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    now = 0
    monkeypatch.setattr(
        "video.auth.recent_likes", TTLCache(10, ttl=1, timer=lambda: now)
    )
    monkeypatch.setattr(
        client.app.state.user_api,
        "get",
        lambda *a, **kw: httpx.Response(
            200, json={"id": 1}, request=httpx.Request("GET", "http://user/api/me")
        ),
    )
    engine = client.app.state.database.get_engine()
    clip = "/api/video/clips/clip-a/likes"
    replay = "/api/video/replays/replay-a/likes"
    assert client.post(clip).status_code == 401
    assert client.get(replay).json() == {"like_count": 0, "is_liked": False}
    client.headers["Authorization"] = "Bearer test"
    assert client.post(replay).status_code == 409

    def source(pos: int) -> dict:
        return {"file": "bin.000001", "pos": pos}

    def event(user: int, pos: int, op: str = "c") -> dict:
        row = {"id": user, "broadcast_id": 11, "user_id": user}
        return {"op": op, "source": source(pos), "before": row, "after": row}

    with engine.begin() as conn:
        apply_like_event(conn, event(2, 10))
        apply_like_event(conn, event(2, 20, "d"))
        apply_like_event(conn, event(3, 30))
        apply_like_event(conn, event(3, 60, "d"))
    assert client.get(replay).json()["like_count"] == 0

    ended = {
        "route_key": "live-a",
        "title": "과일",
        "ended_at": 1767268800000000,
        "final_like_count": 2,
    }
    with engine.begin() as conn:
        update = {"op": "u", "after": ended, "source": source(50)}
        apply_broadcast_event(conn, 11, update, 0, 2)
        # 종료 전 등록이 늦게 도착하거나 중복 수신돼도 한 번만 반영한다.
        apply_like_event(conn, event(1, 40))
        apply_like_event(conn, event(1, 40))
        apply_like_event(conn, event(4, 70))
        apply_broadcast_event(conn, 11, dict(update, source=source(80)), 0, 3)

    with engine.connect() as conn:
        assert conn.scalar(
            text("SELECT final_like_count FROM broadcast_catalog WHERE broadcast_id = 11")
        ) == 2
    now = 1
    assert client.get(replay).json() == {"like_count": 2, "is_liked": True}
    assert client.get(clip).json() == {"like_count": 0, "is_liked": False}
    assert client.post(replay).json() == {"like_count": 1, "is_liked": False}
    assert client.post(clip).json() == {"like_count": 1, "is_liked": True}
    assert client.post(clip).status_code == 429
    now = 2
    assert client.post(clip).json() == {"like_count": 0, "is_liked": False}
    assert client.post(replay).json() == {"like_count": 2, "is_liked": True}
    for kind, count in (("clips", 0), ("replays", 2)):
        items = client.get(f"/api/video/{kind}").json()["items"]
        assert [item["like_count"] for item in items] == [0, 0, count]


def test_replay_views(client: TestClient) -> None:
    path = "/api/video/replays/replay-a"
    for count in (1, 2):
        response = client.post(f"{path}/views")
        assert response.status_code == 200
        assert response.json() == {"view_count": count}
    assert client.get(path).json()["view_count"] == 2


@pytest.mark.parametrize(
    ("key", "status"),
    [
        ("clip-a", "published"),
        ("missing", "published"),
        ("replay-a", "processing"),
        ("replay-a", "archived"),
        ("replay-a", "deleted"),
    ],
)
def test_replay_views_not_found(client: TestClient, key: str, status: str) -> None:
    engine = client.app.state.database.get_engine()
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE video_assets SET status = :status WHERE route_key = :key"),
            {"status": status, "key": key},
        )
    response = client.post(f"/api/video/replays/{key}/views")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT SUM(view_count) FROM video_assets")) == 0


ASSETS = "/api/video/assets"
NEW = {"route_key": "new", "asset_type": "clip", "title": "영상", "video_url": "/new"}


@pytest.mark.parametrize("kind", ["clip", "replay"])
@pytest.mark.parametrize("broadcast_id", [None, 11, 14, 99])
def test_create(client: TestClient, kind: str, broadcast_id: int | None) -> None:
    data = dict(NEW, asset_type=kind, broadcast_id=broadcast_id)
    response = client.post(ASSETS, json=data)
    assert response.status_code == 201
    item = response.json()
    assert item["broadcast_id"] == broadcast_id
    assert item["broadcast_title"] == ("과일 방송" if broadcast_id == 11 else None)
    assert item["duration_sec"] == 0
    assert item["status"] == "published"
    path = f"/api/video/{kind}s"
    asset = client.get(f"{ASSETS}/{item['id']}").json()
    detail = client.get(f"{path}/new").json()
    listed = client.get(path).json()["items"][0]
    for result in (item, asset, detail, listed):
        assert result["broadcast_key"] == ("live-a" if broadcast_id == 11 else None)
        assert "broadcast_route_key" not in result
    assert asset == detail == listed == item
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
