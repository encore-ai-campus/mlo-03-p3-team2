import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from starlette.testclient import WebSocketTestSession
from starlette.websockets import WebSocketDisconnect

from live.auth.dependencies import Member, get_current_user
from live.broadcast import repository
from live.chat.router import Room

BASE = "/api/live/broadcasts"
STUDIO = "/api/live/studio"
CHAT = BASE + "/101/chat"
LIKES = BASE + "/101/likes"
NOTICE = BASE + "/101/notice"


def test_health(client: TestClient) -> None:
    for url in ("/health", "/api/health", "/api/live/health"):
        response = client.get(url)
        assert response.status_code == 200
        assert response.json()["service"] == "live"
        assert response.json()["status"] == "ok"
    assert client.get("/api/broadcasts").status_code == 200


def test_broadcasts(client: TestClient) -> None:
    items = client.get(BASE).json()["items"]
    assert len(items) == 17 and all(row["broadcast_type"] == "live" for row in items)
    path = BASE + "?type=live&category=food&featured=true&limit=1"
    assert client.get(path).json()["items"][0]["route_key"] == "106"
    card = client.get(path + "&offset=1").json()["items"][0]
    assert card["route_key"] == "102"
    assert card["tags"] == ["산지직송", "한정수량"]
    detail = client.get(BASE + "/102").json()
    assert detail["products"][0] == card["representative_product"]
    for item in (card, detail, detail["products"][0]):
        assert not {"channel", "channel_id"} & item.keys()
    assert client.get(BASE + "/missing").status_code == 404


def test_latest_broadcasts(client: TestClient) -> None:
    items = client.get(BASE, params={"sort": "latest"}).json()["items"]
    ids = [item["id"] for item in items]
    assert ids == sorted(ids, reverse=True)


def test_search(client: TestClient) -> None:
    url = BASE + "/search"
    params = {"q": "한우", "limit": 1}
    first = client.get(url, params=params).json()
    assert first["next_after_id"] == first["items"][0]["id"]
    second = client.get(
        url, params={**params, "after_id": first["next_after_id"]}
    ).json()
    assert second["items"][0]["id"] > first["next_after_id"]
    assert second["items"][0]["playback_type"] in ("live", "replay")
    assert second["total_count"] == first["total_count"]
    assert client.get(url).status_code == 422


def test_search_excludes_loops(client: TestClient) -> None:
    add_broadcast(client, "search-studio", started_at="2026-01-01 12:00:00")
    add_broadcast(client, "search-loop", video_url="/media/live-loops/a.mp4")
    result = client.get(BASE + "/search", params={"q": "조회 search"}).json()
    assert result["total_count"] == 1
    assert [item["route_key"] for item in result["items"]] == ["search-studio"]


def test_search_matches_connected_products(client: TestClient) -> None:
    start, end = "2026-01-01 12:00:00", "2026-01-01 13:00:00"
    add_broadcast(client, "product-live", started_at=start)
    add_broadcast(client, "product-replay", started_at=start, ended_at=end)
    add_broadcast(client, "product-deleted", started_at=start)
    add_broadcast(client, "product-unrecorded", started_at=start, ended_at=end)
    add_broadcast(client, "product-loop", video_url="/media/live-loops/a.mp4")
    with client.app.state.database.connect() as conn:
        conn.execute(
            text("""
            UPDATE broadcasts SET broadcast_type = 'replay'
            WHERE route_key = 'product-replay'
        """)
        )
        conn.execute(
            text("""
            UPDATE broadcasts SET is_recording_enabled = 0
            WHERE route_key = 'product-unrecorded'
        """)
        )
        conn.execute(
            text("""
            INSERT INTO product_catalog (id, name, is_deleted, source_partition)
            VALUES (9001, '회귀용 고구마 1kg', 0, 0)
                 , (9002, '회귀용 고구마 2kg', 0, 0)
                 , (9003, '회귀용 고구마 품절', 1, 0)
        """)
        )
        conn.execute(
            text("""
                INSERT INTO broadcast_products (broadcast_id, product_id, display_order)
                SELECT id, :product_id, :display_order
                FROM broadcasts
                WHERE route_key = :key
            """),
            [
                {"key": "product-live", "product_id": 9001, "display_order": 1},
                {"key": "product-live", "product_id": 9002, "display_order": 2},
                {"key": "product-replay", "product_id": 9001, "display_order": 1},
                {"key": "product-deleted", "product_id": 9003, "display_order": 1},
                {"key": "product-unrecorded", "product_id": 9001, "display_order": 1},
                {"key": "product-loop", "product_id": 9001, "display_order": 1},
            ],
        )

    url = BASE + "/search"
    params = {"q": "회귀용 고구마", "limit": 1}
    first = client.get(url, params=params).json()
    assert first["total_count"] == 2
    (live,) = first["items"]
    assert (live["route_key"], live["playback_type"]) == ("product-live", "live")
    assert first["next_after_id"] == live["id"]

    by_cursor = client.get(url, params={**params, "after_id": live["id"]}).json()
    by_offset = client.get(url, params={**params, "offset": 1}).json()
    assert by_cursor == by_offset
    assert by_cursor["total_count"] == 2
    assert by_cursor["next_after_id"] is None
    (replay,) = by_cursor["items"]
    assert (replay["route_key"], replay["playback_type"]) == (
        "product-replay",
        "replay",
    )

    with client.app.state.database.connect() as conn:
        conn.execute(
            text("DELETE FROM broadcast_products WHERE broadcast_id = :id"),
            {"id": replay["id"]},
        )
    remaining = client.get(url, params=params).json()
    assert remaining == {"items": [live], "next_after_id": None, "total_count": 1}


def test_search_offset(client: TestClient) -> None:
    url = BASE + "/search"
    params = {"q": "한우", "limit": 1}
    total_count = client.get(url, params=params).json()["total_count"]
    assert total_count > 1
    items = []
    for offset in range(total_count):
        result = client.get(url, params={**params, "offset": offset}).json()
        assert result["total_count"] == total_count
        items.extend(result["items"])
    ids = [item["id"] for item in items]
    assert len(ids) == len(set(ids)) == total_count
    assert ids == sorted(ids)
    for item in items:
        assert item["video_title"]
        assert item["broadcast_title"] == item["title"]
        assert item["broadcast_key"] == item["route_key"]
        assert item["viewer_count"] == 0
        assert {"thumbnail_url", "representative_product"} <= item.keys()
    card = next(item for item in items if item["route_key"] == "106")
    assert card["thumbnail_url"]
    assert card["representative_product"]["name"]
    for offset in (total_count + 1, 10**20):
        end = client.get(url, params={**params, "offset": offset}).json()
        assert end == {"items": [], "next_after_id": None, "total_count": total_count}


def test_admin_required(client: TestClient, admin_api: MagicMock) -> None:
    calls = [
        ("POST", BASE),
        ("DELETE", BASE + "/101"),
        ("POST", BASE + "/101/products"),
        ("DELETE", BASE + "/101/products/1"),
        ("PUT", BASE + "/101/products/1/representative"),
        ("PUT", NOTICE),
        ("DELETE", NOTICE),
        ("POST", STUDIO + "/101/sessions/start"),
        ("PATCH", STUDIO + "/sessions/1"),
        ("POST", STUDIO + "/sessions/1/end"),
    ]
    payload = {
        "title": "신규 방송",
        "category_id": 2,
        "body": "공지",
        "product_ids": [1],
    }

    def statuses() -> set[int]:
        return {client.request(m, url, json=payload).status_code for m, url in calls}

    assert statuses() == {401}
    admin_api.assert_not_called()
    client.headers["Authorization"] = "Bearer user-token"
    admin_api.return_value.status_code = 401
    assert statuses() == {401}
    admin_api.assert_called_with("me", headers={"Authorization": "Bearer user-token"})
    admin_api.side_effect = httpx.ConnectError("연결 실패")
    assert statuses() == {503}


@pytest.mark.usefixtures("admin")
def test_create(client: TestClient) -> None:
    payload = {"title": " 신규 방송 ", "category_id": 2}
    response = client.get(f"{BASE}/options")
    assert response.status_code == 200
    options = response.json()
    assert options.keys() == {"categories"}
    assert payload["category_id"] in {row["id"] for row in options["categories"]}
    for field in payload:
        assert (
            client.post(
                BASE, json={k: v for k, v in payload.items() if k != field}
            ).status_code
            == 422
        )
    assert client.post(BASE, json={**payload, "category_id": 99999}).status_code == 409
    response = client.post(BASE, json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "신규 방송" and data["started_at"] is None
    key = UUID(data["route_key"])
    assert key.version == 4 and key.hex == data["route_key"]
    assert data == client.get(f"{BASE}/{key.hex}").json()
    assert client.get(f"{BASE}/{key.hex}/chat").json() == []
    session = client.post(f"{STUDIO}/{key.hex}/sessions/start")
    assert session.json()["broadcast_id"] == data["id"]
    second = client.post(BASE, json=payload).json()
    assert second["id"] != data["id"]
    assert second["route_key"] != data["route_key"]
    results = client.get(BASE + "/search", params={"q": "신규 방송"}).json()
    assert [item["broadcast_key"] for item in results["items"]] == [
        data["route_key"],
        second["route_key"],
    ]


@pytest.mark.usefixtures("admin")
def test_add_products(client: TestClient) -> None:
    thumbnail = "https://example.com/cover.jpg"
    payload = {"title": "상품 방송", "category_id": 2, "thumbnail_url": thumbnail}
    room = client.post(BASE, json=payload).json()
    assert room["thumbnail_url"] == thumbnail
    url = f"{BASE}/{room['route_key']}"
    products = client.get(BASE + "/102").json()["products"]
    first = products[0]["id"]
    with client.app.state.database.connect() as conn:
        second = conn.execute(
            text("SELECT MAX(id) FROM product_catalog WHERE is_deleted = 0")
        ).scalar_one()
    assert first != second
    links = [
        {"product_id": first, "display_order": 0},
        {"product_id": second, "display_order": 1},
    ]
    # 상품을 하나씩 등록해도 처음 연결한 상품이 대표이고, 다시 보내도 늘지 않는다.
    for link in (*links, links[0]):
        response = client.post(
            url + "/products", json={"product_ids": [link["product_id"]]}
        )
        assert response.status_code == 200 and response.json() == [link]
    detail = client.get(url).json()
    assert [item["id"] for item in detail["products"]] == [first, second]
    assert detail["representative_product"]["id"] == first
    pending = client.post(url + "/products", json={"product_ids": [999999]})
    assert pending.status_code == 503
    assert pending.json()["error"]["code"] == "PRODUCT_CATALOG_PENDING"
    body = {"product_ids": [first]}
    assert client.post(BASE + "/missing/products", json=body).status_code == 404
    session = client.post(f"{STUDIO}/{room['route_key']}/sessions/start").json()
    client.post(f"{STUDIO}/sessions/{session['id']}/end")
    ended = client.post(url + "/products", json=body)
    assert ended.status_code == 409
    assert ended.json()["error"]["code"] == "BROADCAST_ENDED"
    for response in (
        client.delete(f"{url}/products/{first}"),
        client.put(f"{url}/products/{second}/representative"),
    ):
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "BROADCAST_ENDED"


@pytest.mark.usefixtures("admin")
def test_product_reads(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    room = client.post(BASE, json={"title": "상품 조회", "category_id": 2}).json()
    url = f"{BASE}/{room['route_key']}"
    chat = url + "/chat"
    read = MagicMock(wraps=repository.attach_products)
    monkeypatch.setattr(repository, "attach_products", read)
    added = client.post(url + "/products", json={"product_ids": [1, 2]})
    assert added.status_code == 200
    read.assert_not_called()

    with client.websocket_connect(chat) as one, client.websocket_connect(chat) as two:
        for ws in (one, two):
            ws.send_json({"access_token": None})
            assert ws.receive_json()["type"] == "ready"
        assert client.delete(url + "/products/1").status_code == 204
        read.assert_called_once()
        assert one.receive_json() == two.receive_json()


@pytest.fixture
def check_event_commit(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    with client.app.state.database.connect() as conn:
        sqlite = conn.connection.driver_connection
    send_all = Room.send_all

    async def check_commit(self: Room, event: dict) -> None:
        if event["type"] in ("products", "ended"):
            assert not sqlite.in_transaction
        await send_all(self, event)

    monkeypatch.setattr(Room, "send_all", check_commit)


@pytest.mark.usefixtures("admin", "check_event_commit")
def test_manage_products(client: TestClient) -> None:
    room = client.post(BASE, json={"title": "상품 변경", "category_id": 2}).json()
    url = f"{BASE}/{room['route_key']}"
    products = url + "/products"

    def check_products() -> dict:
        detail = client.get(url).json()
        assert ws.receive_json() == {"type": "products", "products": detail["products"]}
        return detail

    with client.websocket_connect(url + "/chat") as ws:
        ws.send_json({"access_token": None})
        assert ws.receive_json()["type"] == "ready"
        assert client.post(products, json={"product_ids": [1, 2, 3]}).status_code == 200
        check_products()
        assert client.put(products + "/3/representative").status_code == 204
        detail = check_products()
        assert [p["id"] for p in detail["products"]] == [3, 2, 1]
        assert detail["representative_product"]["id"] == 3
        assert client.put(products + "/3/representative").status_code == 204
        for product_id, remaining in [(3, [2, 1]), (1, [2]), (2, [])]:
            assert client.delete(f"{products}/{product_id}").status_code == 204
            detail = check_products()
            assert [p["id"] for p in detail["products"]] == remaining
            first = detail["products"][0] if remaining else None
            assert detail["representative_product"] == first

    for response in (
        client.delete(products + "/1"),
        client.put(products + "/1/representative"),
    ):
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.usefixtures("admin")
def test_product_gap_and_deleted_catalog_item(client: TestClient) -> None:
    room = client.post(BASE, json={"title": "대표 변경", "category_id": 2}).json()
    url = f"{BASE}/{room['route_key']}"
    client.post(url + "/products", json={"product_ids": [1, 2, 3]})
    with client.app.state.database.connect() as conn:
        conn.execute(text("UPDATE product_catalog SET is_deleted = 1 WHERE id = 2"))
        sql = """
            UPDATE   broadcast_products
            SET      display_order = 4
            WHERE    broadcast_id  = :id
            AND      display_order = 0
        """
        conn.execute(text(sql), {"id": room["id"]})
    assert client.put(url + "/products/1/representative").status_code == 204
    assert client.get(url).json()["representative_product"]["id"] == 1
    assert client.delete(url + "/products/1").status_code == 204
    assert client.get(url).json()["representative_product"]["id"] == 3


def check_join_events(ws: WebSocketTestSession, viewers: int) -> None:
    events = [ws.receive_json(), ws.receive_json()]
    assert {"type": "viewers", "count": viewers} in events
    assert {"type": "like", "like_count": 0, "client_ids": []} in events


def test_like_and_cancel_reach_guest_and_member(client: TestClient, token: str) -> None:
    with (
        client.websocket_connect(CHAT) as guest,
        client.websocket_connect(CHAT) as member,
    ):
        guest.send_json({"access_token": None})
        member.send_json({"access_token": token})
        for ws in (guest, member):
            assert ws.receive_json()["like_count"] == 0
            check_join_events(ws, 2)

        client.headers["Authorization"] = "Bearer " + token
        for count, ids in [(1, ["screen"]), (0, [])]:
            assert client.post(LIKES, json={"client_id": "screen"}).status_code == 200
            expected = {"type": "like", "like_count": count, "client_ids": ids}
            assert guest.receive_json() == member.receive_json() == expected


def test_like_without_body_and_reconnect(client: TestClient, token: str) -> None:
    client.headers["Authorization"] = "Bearer " + token
    with client.websocket_connect(CHAT) as ws:
        ws.send_json({"access_token": None})
        assert ws.receive_json()["like_count"] == 0
        check_join_events(ws, 1)
        assert client.post(LIKES).json() == {"is_liked": True, "like_count": 1}
        assert ws.receive_json() == {"type": "like", "like_count": 1, "client_ids": []}
    with client.websocket_connect(CHAT) as ws:
        ws.send_json({"access_token": None})
        assert ws.receive_json()["like_count"] == 1


def test_likes_in_one_second_exclude_cancelled_client(client: TestClient) -> None:
    def current_user() -> Member:
        return Member(user_id, "reader")

    client.app.dependency_overrides[get_current_user] = current_user
    with client.websocket_connect(CHAT) as ws:
        ws.send_json({"access_token": None})
        assert ws.receive_json()["type"] == "ready"
        check_join_events(ws, 1)
        for user_id in (1, 2, 3, 2):
            assert (
                client.post(LIKES, json={"client_id": str(user_id)}).status_code == 200
            )
        assert client.get(LIKES).json()["like_count"] == 2
        assert ws.receive_json() == {
            "type": "like",
            "like_count": 2,
            "client_ids": ["1", "3"],
        }
        # 다음 변경보다 먼저 중복 이벤트가 오지 않아야 한다.
        assert client.post(LIKES).json()["like_count"] == 3
        assert ws.receive_json() == {"type": "like", "like_count": 3, "client_ids": []}


def test_like_without_room(client: TestClient, token: str) -> None:
    client.headers["Authorization"] = "Bearer " + token
    for value in ("", "a" * 65):
        assert client.post(LIKES, json={"client_id": value}).status_code == 422
    assert client.post(LIKES, json={"client_id": "a" * 64}).json() == {
        "is_liked": True,
        "like_count": 1,
    }
    assert client.post("/api/broadcasts/101/likes").json() == {
        "is_liked": False,
        "like_count": 0,
    }
    assert client.app.state.rooms == {}


def test_like_auth(client: TestClient, token: str, user_api: MagicMock) -> None:
    path = BASE + "/101/likes"
    # 예전 누적 행도 한 명으로 센다.
    with client.app.state.database.connect() as conn:
        conn.execute(
            text("""
                INSERT INTO broadcast_likes (broadcast_id, user_id, tap_count)
                SELECT id, 2, 5 FROM broadcasts WHERE route_key = '101'
            """)
        )
    guest = client.get(path)
    assert guest.json() == {"is_liked": False, "like_count": 1}
    assert guest.headers["Cache-Control"] == "private, no-store"
    assert client.get(BASE + "/missing/likes").status_code == 404
    assert client.post(path).status_code == 401
    client.headers["Authorization"] = "Bearer invalid"
    assert client.get(path).status_code == 401
    assert client.post(path).status_code == 401
    client.headers["Authorization"] = "Bearer " + token
    for is_liked, count in ((True, 2), (False, 1), (True, 2)):
        expected = {"is_liked": is_liked, "like_count": count}
        assert client.post(path).json() == expected
        assert client.get(path).json() == expected
        assert client.get(BASE + "/101").json()["like_count"] == count
    user_api.return_value.status_code = 401
    assert client.get(path).status_code == 401
    assert client.post(path).status_code == 401


def test_read_only(client: TestClient, token: str) -> None:
    client.app.state.settings.db_read_only = True
    client.headers["Authorization"] = "Bearer " + token
    assert client.get(BASE).status_code == 200
    assert client.get(BASE + "/101/likes").status_code == 200
    for url in [
        BASE,
        BASE + "/101/likes",
        CHAT,
        STUDIO + "/101/sessions/start",
        STUDIO + "/sessions/1/end",
    ]:
        assert client.post(url, json={"body": "메시지"}).status_code == 503
    assert client.patch(STUDIO + "/sessions/1", json={}).status_code == 503
    assert client.put(NOTICE, json={"body": "공지"}).status_code == 503
    assert client.delete(NOTICE).status_code == 503
    with client.websocket_connect(CHAT) as ws:
        ws.send_json({"access_token": token})
        assert not ws.receive_json()["can_send"]
        ws.send_json({"body": "금지"})
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()
    assert client.get(CHAT).json() == []


def test_chat(client: TestClient, token: str) -> None:
    assert client.post(CHAT, json={"body": "안녕"}).status_code == 401
    client.headers["Authorization"] = "Bearer " + token
    for body in [" ", "a" * 61]:
        assert client.post(CHAT, json={"body": body}).status_code == 422
    with (
        client.websocket_connect(CHAT) as guest,
        client.websocket_connect(CHAT) as member,
    ):
        notice = client.get(BASE + "/101").json()["notice_text"]
        ready = {"type": "ready", "notice": notice, "like_count": 0}
        guest.send_json({"access_token": None})
        assert guest.receive_json() == {**ready, "can_send": False}
        member.send_json({"access_token": token})
        assert member.receive_json() == {**ready, "can_send": True}
        client.post(BASE + "/102/chat", json={"body": "다른 방"})
        member.send_json({"body": " 안녕 "})
        first = guest.receive_json()
        assert first == member.receive_json()
        assert first["body"] == "안녕" and first["login_id"] == "reader"
        second = client.post(CHAT, json={"body": "반가워요"}).json()
        assert (
            guest.receive_json()
            == member.receive_json()
            == {"type": "message", **second}
        )
        assert client.get(CHAT).json() == [
            {k: v for k, v in first.items() if k != "type"},
            second,
        ]
        for after_id, expected in ((0, 2), (first["id"], 1), (second["id"], 0)):
            page = client.get(CHAT, params={"after_id": after_id}).json()
            assert page == client.get(CHAT).json()[2 - expected :]
    assert client.app.state.rooms == {}


@pytest.mark.usefixtures("admin")
def test_notice(client: TestClient) -> None:
    for body in [" ", "a" * 61]:
        assert client.put(NOTICE, json={"body": body}).status_code == 422
    for key in ("missing", "301"):
        assert client.delete(f"{BASE}/{key}/notice").status_code == 404
    with client.websocket_connect(CHAT) as ws:
        ws.send_json({"access_token": None})
        ws.receive_json()
        response = client.put(NOTICE, json={"body": " 무료배송 "})
        assert response.json() == {"body": "무료배송"}
        assert ws.receive_json() == {"type": "notice", "body": "무료배송"}
        with client.websocket_connect(CHAT) as late:
            late.send_json({"access_token": None})
            assert late.receive_json()["notice"] == "무료배송"
        assert client.delete(NOTICE).status_code == 204
        assert ws.receive_json() == {"type": "notice", "body": None}
    assert client.get(BASE + "/101").json()["notice_text"] is None
    assert client.get(CHAT).json() == []


def test_viewer_count(client: TestClient) -> None:
    def listed() -> int:
        items = client.get(BASE).json()["items"]
        return next(x["viewer_count"] for x in items if x["route_key"] == "101")

    def searched() -> int:
        items = client.get(BASE + "/search", params={"q": "수분크림"}).json()["items"]
        return next(x["viewer_count"] for x in items if x["route_key"] == "101")

    assert listed() == 0
    with client.websocket_connect(CHAT) as admin:
        admin.send_json({"access_token": None, "is_viewer": False})
        assert admin.receive_json()["type"] == "ready"
        with client.websocket_connect(CHAT) as viewer:
            viewer.send_json({"access_token": None})
            assert viewer.receive_json()["type"] == "ready"
            check_join_events(viewer, 1)
            check_join_events(admin, 1)
            assert listed() == searched() == 1
        assert admin.receive_json() == {"type": "viewers", "count": 0}
        assert listed() == searched() == 0


@pytest.mark.parametrize(
    ("url", "token", "code"),
    [(CHAT, "invalid", 4401), (BASE + "/301/chat", None, 1008)],
)
def test_chat_rejected(
    client: TestClient, url: str, token: str | None, code: int
) -> None:
    with client.websocket_connect(url) as ws:
        ws.send_json({"access_token": token})
        with pytest.raises(WebSocketDisconnect) as error:
            ws.receive_json()
        assert error.value.code == code


def test_guest_cannot_send(client: TestClient) -> None:
    with client.websocket_connect(CHAT) as ws:
        ws.send_json({"access_token": None})
        assert not ws.receive_json()["can_send"]
        ws.send_json({"body": "비회원 메시지"})
        with pytest.raises(WebSocketDisconnect) as error:
            ws.receive_json()
        assert error.value.code == 1008
    assert client.get(CHAT).json() == []


def test_chat_rechecks_inactive_user(
    client: TestClient, token: str, user_api: MagicMock
) -> None:
    with client.websocket_connect(CHAT) as ws:
        ws.send_json({"access_token": token})
        assert ws.receive_json()["can_send"]
        user_api.return_value.status_code = 401
        ws.send_json({"body": "계정 비활성화 이후"})
        with pytest.raises(WebSocketDisconnect) as error:
            ws.receive_json()
        assert error.value.code == 4401
    assert client.get(CHAT).json() == []


def online(client: TestClient, route_key: str, host: str = "127.0.0.1") -> int:
    # MediaMTX 훅처럼 같은 서버에서 호출한다.
    media = TestClient(client.app, client=(host, 50000))
    return media.post(
        "/api/internal/media/online", params={"route_key": route_key}
    ).status_code


@pytest.mark.usefixtures("admin")
def test_search_hides_ended_broadcast_without_recording(client: TestClient) -> None:
    keys = {}
    for is_enabled in (True, False):
        payload = {"title": "녹화 선택", "category_id": 2}
        payload["is_recording_enabled"] = is_enabled
        keys[is_enabled] = client.post(BASE, json=payload).json()["route_key"]

    def found() -> set[str]:
        result = client.get(BASE + "/search", params={"q": "녹화 선택"}).json()
        assert result["total_count"] == len(result["items"])
        return {item["route_key"] for item in result["items"]}

    assert found() == set(keys.values())
    with client.app.state.database.connect() as conn:
        conn.execute(
            text(
                "UPDATE broadcasts SET ended_at = CURRENT_TIMESTAMP WHERE title = :title"
            ),
            {"title": "녹화 선택"},
        )
    assert found() == {keys[True]}


@pytest.mark.usefixtures("admin")
def test_saves_captured_thumbnail_only_when_empty(client: TestClient) -> None:
    media = TestClient(client.app, client=("127.0.0.1", 50000))
    cover = "https://example.com/cover.jpg"
    for thumbnail_url in (None, cover):
        payload = {"title": "방송", "category_id": 2, "thumbnail_url": thumbnail_url}
        key = client.post(BASE, json=payload).json()["route_key"]
        url = "/api/internal/media/thumbnail"
        assert media.post(url, params={"route_key": key}).status_code == 204
        saved = client.get(f"{BASE}/{key}").json()["thumbnail_url"]
        assert saved == (thumbnail_url or f"/media/replays/{key}.jpg")


@pytest.mark.usefixtures("admin")
def test_viewer_count_records_peak_only_while_publishing(client: TestClient) -> None:
    started = client.post(STUDIO + "/101/sessions/start")
    assert started.status_code == 201
    session_id = started.json()["id"]
    db = client.app.state.database
    with db.connect() as conn:
        room_id = conn.execute(
            text("SELECT broadcast_id FROM studio_sessions WHERE id = :id"),
            {"id": session_id},
        ).scalar_one()

    def peak() -> int:
        with db.connect() as conn:
            return conn.execute(
                text(
                    "SELECT peak_viewer_connections FROM studio_sessions WHERE id = :id"
                ),
                {"id": session_id},
            ).scalar_one()

    room = Room()
    listener = MagicMock(send_json=AsyncMock())
    first_viewer, second_viewer = MagicMock(), MagicMock()
    room.clients.add(listener)
    room.viewers.add(first_viewer)
    asyncio.run(room.send_viewer_count(db, room_id))
    assert peak() == 0

    assert online(client, "101") == 204
    room.viewers.add(second_viewer)
    asyncio.run(room.send_viewer_count(db, room_id))
    listener.send_json.assert_awaited_with({"type": "viewers", "count": 2})
    assert peak() == 2

    room.viewers.remove(second_viewer)
    asyncio.run(room.send_viewer_count(db, room_id))
    listener.send_json.assert_awaited_with({"type": "viewers", "count": 1})
    assert peak() == 2


@pytest.mark.usefixtures("admin")
def test_studio(client: TestClient) -> None:
    live = client.get(STUDIO + "/broadcasts").json()
    assert len(live) == 17 and all(b["broadcast_type"] == "live" for b in live)
    assert client.post(STUDIO + "/301/sessions/start").status_code == 404
    started = client.post(STUDIO + "/101/sessions/start")
    assert started.status_code == 201
    assert started.json()["stream_status"] == "idle"
    assert started.json()["started_at"] is None
    assert online(client, "101") == 204
    path = f"{STUDIO}/sessions/{started.json()['id']}"
    changes = {"is_muted": True, "peak_viewer_connections": 10}
    assert client.patch(path, json=changes).json()["is_muted"]
    assert (
        client.patch(path, json={"peak_viewer_connections": 2}).json()[
            "peak_viewer_connections"
        ]
        == 10
    )
    ended = client.post(path + "/end").json()
    assert ended["stream_status"] == "ended" and ended["ended_at"]


def new_broadcast(client: TestClient) -> str:
    payload = {"title": "송출 시험", "category_id": 2}
    return client.post(BASE, json=payload).json()["route_key"]


@pytest.mark.usefixtures("admin")
def test_remove(client: TestClient) -> None:
    key = new_broadcast(client)
    room = client.post(f"{STUDIO}/{key}/sessions/start").json()["broadcast_id"]
    with client.app.state.database.connect() as conn:
        for sql in (
            "INSERT INTO broadcast_tags (broadcast_id, tag_name) VALUES (:id, '태그')",
            "INSERT INTO broadcast_products (broadcast_id, product_id) VALUES (:id, 1)",
            "INSERT INTO broadcast_likes (broadcast_id, user_id) VALUES (:id, 1)",
            "INSERT INTO chat_messages (broadcast_id, user_id, body) VALUES (:id, 1, 'a')",
        ):
            conn.execute(text(sql), {"id": room})
    assert client.delete(f"{BASE}/{key}").status_code == 204
    assert client.get(f"{BASE}/{key}").status_code == 404
    assert client.delete(f"{BASE}/{key}").status_code == 404

    started = new_broadcast(client)
    client.post(f"{STUDIO}/{started}/sessions/start")
    assert online(client, started) == 204
    assert client.delete(f"{BASE}/{started}").status_code == 409
    assert client.get(f"{BASE}/{started}").status_code == 200


@pytest.mark.usefixtures("admin")
def test_studio_resumes_until_ended(client: TestClient) -> None:
    first, second = new_broadcast(client), new_broadcast(client)
    start = f"{STUDIO}/{first}/sessions/start"
    assert online(client, first) == 404
    created = client.post(start).json()
    assert client.get(f"{BASE}/{first}").json()["started_at"] is None

    # 영상이 들어온 뒤 끊겼다가 다시 연결돼도 같은 세션과 시작 시각을 유지한다.
    assert online(client, first) == 204
    resumed = client.post(start).json()
    assert resumed["id"] == created["id"]
    assert resumed["stream_status"] == "publishing" and resumed["started_at"]
    started_at = client.get(f"{BASE}/{first}").json()["started_at"]
    assert started_at
    assert online(client, first) == 204
    assert client.post(start).json() == resumed
    assert client.get(f"{BASE}/{first}").json()["started_at"] == started_at

    # 다른 방송은 별도 세션으로 진행한다.
    other = client.post(f"{STUDIO}/{second}/sessions/start").json()
    assert other["id"] != created["id"] and other["stream_status"] == "idle"

    end = f"{STUDIO}/sessions/{created['id']}/end"
    ended = client.post(end).json()
    assert ended["stream_status"] == "ended"
    assert client.post(end).json() == ended
    assert client.get(f"{BASE}/{first}").json()["ended_at"]
    response = client.post(start)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "BROADCAST_ENDED"
    assert online(client, first) == 404
    assert client.get(f"{BASE}/{second}").json()["ended_at"] is None
    assert client.post(f"{STUDIO}/{second}/sessions/start").json() == other


@pytest.mark.usefixtures("admin", "check_event_commit")
def test_studio_end_notifies_chat_after_commit(client: TestClient) -> None:
    key = new_broadcast(client)
    session = client.post(f"{STUDIO}/{key}/sessions/start").json()
    assert online(client, key) == 204
    with client.websocket_connect(f"{BASE}/{key}/chat") as ws:
        ws.send_json({"access_token": None})
        assert ws.receive_json()["type"] == "ready"
        assert client.post(f"{STUDIO}/sessions/{session['id']}/end").json()["ended_at"]
        assert ws.receive_json() == {"type": "ended"}


@pytest.mark.usefixtures("admin")
def test_studio_ends_before_video(client: TestClient) -> None:
    key = new_broadcast(client)
    created = client.post(f"{STUDIO}/{key}/sessions/start").json()
    ended = client.post(f"{STUDIO}/sessions/{created['id']}/end").json()
    assert ended["stream_status"] == "ended" and ended["started_at"] is None
    assert client.post(f"{STUDIO}/{key}/sessions/start").status_code == 409


@pytest.mark.usefixtures("admin")
def test_disables_recording(client: TestClient) -> None:
    def media_api(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.path, request.content))
        return httpx.Response(status)

    calls, status = [], 500
    client.app.state.media_api = httpx.Client(
        base_url="http://media/v3", transport=httpx.MockTransport(media_api)
    )
    recorded = new_broadcast(client)
    assert client.get(f"{BASE}/{recorded}").json()["is_recording_enabled"] is True
    assert client.post(f"{STUDIO}/{recorded}/sessions/start").status_code == 201
    assert online(client, recorded) == 204
    assert calls == []

    payload = {"title": "상시 방송", "category_id": 2, "is_recording_enabled": False}
    created = client.post(BASE, json=payload).json()
    key, start = created["route_key"], f"{STUDIO}/{created['route_key']}/sessions/start"
    assert created["is_recording_enabled"] is False
    # 녹화를 끄지 못하면 송출을 시작하지 않는다.
    assert client.post(start).status_code == 503
    assert online(client, key) == 404
    status = 200
    assert client.post(start).status_code == 201
    assert calls[-1] == (
        f"/v3/config/paths/replace/media/{key}",
        b'{"record":false}',
    )

    # 알림에서 실패하면 방송 시작은 저장하고 다시 알리도록 503을 반환한다.
    status = 500
    assert online(client, f"media/{key}") == 503
    started_at = client.get(f"{BASE}/{key}").json()["started_at"]
    assert started_at
    # 송출 중에는 MediaMTX가 응답하지 않아도 세션을 받아 종료할 수 있다.
    assert client.post(start).status_code == 201
    status, count = 200, len(calls)
    assert online(client, f"media/{key}") == 204
    assert len(calls) == count + 1
    assert client.get(f"{BASE}/{key}").json()["started_at"] == started_at


def test_media_online_is_local_only(client: TestClient) -> None:
    assert online(client, "101", host="192.168.0.20") == 403
    assert online(client, "missing") == 404
    client.app.state.settings.db_read_only = True
    assert online(client, "101") == 503


@pytest.mark.usefixtures("admin")
def test_times_are_utc(client: TestClient, token: str) -> None:
    # 시간대 표시가 없으면 브라우저가 현지 시각으로 읽어 9시간 어긋난다.
    key = new_broadcast(client)
    session = client.post(f"{STUDIO}/{key}/sessions/start").json()
    assert online(client, key) == 204
    ended = client.post(f"{STUDIO}/sessions/{session['id']}/end").json()
    detail = client.get(f"{BASE}/{key}").json()
    with client.websocket_connect(CHAT) as ws:
        ws.send_json({"access_token": token})
        ws.receive_json()
        ws.send_json({"body": "시각 확인"})
        message = ws.receive_json()
    times = [message["sent_at"], client.get(CHAT).json()[-1]["sent_at"]]
    times += [
        row[name] for row in (ended, detail) for name in ("started_at", "ended_at")
    ]
    assert times[0] == times[1]
    for value in times:
        parsed = datetime.fromisoformat(value)
        assert parsed.tzinfo is not None
        assert abs((datetime.now(UTC) - parsed).total_seconds()) < 60, value


def add_broadcast(client: TestClient, key: str, **values: str) -> None:
    row = {"started_at": None, "ended_at": None, "video_url": None} | values
    with client.app.state.database.connect() as conn:
        conn.execute(
            text("""
                INSERT INTO broadcasts (route_key, category_id, broadcast_type, title
                                      , started_at, ended_at, video_url)
                VALUES (:key, 2, 'live', :title, :started_at, :ended_at, :video_url)
            """),
            {"key": key, "title": f"조회 {key}"} | row,
        )


def test_active_broadcasts(client: TestClient) -> None:
    start = "2026-01-01 12:00:00"
    add_broadcast(client, "waiting")
    add_broadcast(client, "active", started_at=start)
    add_broadcast(client, "ended", started_at=start, ended_at="2026-01-01 13:00:00")
    add_broadcast(client, "loop", started_at=start, video_url="/media/live-loops/a.mp4")
    items = client.get(BASE + "?is_live=true").json()["items"]
    assert [item["route_key"] for item in items] == ["active"]
    items = client.get(BASE + "?limit=100").json()["items"]
    keys = {item["route_key"] for item in items}
    assert {"waiting", "active", "ended", "loop"} <= keys


def test_active_filter_before_limit(client: TestClient) -> None:
    start, end = "2026-01-01 12:00:00", "2026-01-01 13:00:00"
    for i in range(101):
        add_broadcast(client, f"ended-{i}", started_at=start, ended_at=end)
    with client.app.state.database.connect() as conn:
        sql = "UPDATE broadcasts SET view_count = 1 WHERE ended_at IS NOT NULL"
        conn.execute(text(sql))
    add_broadcast(client, "new", started_at=start)
    items = client.get(BASE + "?is_live=true&limit=100").json()["items"]
    assert [item["route_key"] for item in items] == ["new"]


def test_no_active_items(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("attach_tags", "attach_products"):
        mock = MagicMock(side_effect=AssertionError(name))
        monkeypatch.setattr(repository, name, mock)
    assert client.get(BASE + "?is_live=true").json() == {"items": []}


def test_history(client: TestClient) -> None:
    # KST로 1월 1일의 처음과 마지막, 1월 2일의 처음에 시작한 방송이다.
    add_broadcast(client, "first", started_at="2020-12-31 15:00:00")
    add_broadcast(
        client,
        "last",
        started_at="2021-01-01 14:59:59",
        ended_at="2021-01-01 16:00:00",
    )
    add_broadcast(client, "next", started_at="2021-01-01 15:00:00")
    add_broadcast(client, "waiting")
    add_broadcast(
        client,
        "loop",
        started_at="2021-01-01 01:00:00",
        video_url="/media/live-loops/a.mp4",
    )

    def find(**params: str | int) -> tuple[int, list[str]]:
        response = client.get(BASE + "/history", params={"title": "조회", **params})
        assert response.status_code == 200
        data = response.json()
        return data["total"], [item["route_key"] for item in data["items"]]

    new_year = {"start_date": "2021-01-01", "end_date": "2021-01-01"}
    assert find() == (3, ["next", "last", "first"])
    assert find(**new_year) == (2, ["last", "first"])
    assert find(start_date="2021-01-02") == (1, ["next"])
    assert find(end_date="2020-12-31") == (0, [])
    assert find(limit=1, offset=1) == (3, ["last"])
    assert find(title="조회 first") == (1, ["first"])
    data = client.get(BASE + "/history", params=new_year).json()
    assert data["items"][0] == {
        "id": data["items"][0]["id"],
        "route_key": "last",
        "title": "조회 last",
        "started_at": "2021-01-01T14:59:59Z",
        "ended_at": "2021-01-01T16:00:00Z",
    }
    for params in (
        {"start_date": "2021-01-02", "end_date": "2021-01-01"},
        {"start_date": "0001-01-01"},
        {"end_date": "9999-12-31"},
        {"title": "가" * 201},
    ):
        assert client.get(BASE + "/history", params=params).status_code == 422


def test_history_title_is_literal(client: TestClient) -> None:
    titles = ["50% 할인!", "500원 특가", "상품_A", "상품BA", "가" * 200]
    for number, title in enumerate(titles):
        add_broadcast(
            client, f"title-{number}", title=title, started_at="2021-01-01 00:00:00"
        )
    for keyword, title in (
        ("50%", "50% 할인!"),
        ("할인!", "50% 할인!"),
        ("품_A", "상품_A"),
        ("가" * 200, "가" * 200),
    ):
        data = client.get(BASE + "/history", params={"title": keyword}).json()
        assert [item["title"] for item in data["items"]] == [title]


def test_watch(client: TestClient) -> None:
    started = "2021-01-01 00:00:00"
    add_broadcast(client, "air", started_at=started)
    add_broadcast(client, "waiting")
    add_broadcast(client, "ended", started_at=started, ended_at="2021-01-01 01:00:00")
    add_broadcast(
        client, "loop", started_at=started, video_url="/media/live-loops/a.mp4"
    )
    browser_id = str(uuid4())

    def watch(key: str, browser: str = browser_id) -> int:
        url = f"{BASE}/{key}/watches"
        assert client.post(url, json={"browser_id": browser}).status_code == 204
        with client.app.state.database.connect() as conn:
            return conn.execute(text("SELECT COUNT(*) FROM broadcast_watches")).scalar()

    def move_back(minutes: int) -> None:
        with client.app.state.database.connect() as conn:
            conn.execute(
                text("""
                    UPDATE broadcast_watches
                    SET    watched_at = datetime(watched_at, :minutes)
                """),
                {"minutes": f"-{minutes} minutes"},
            )

    assert [watch(key) for key in ("waiting", "ended", "loop")] == [0, 0, 0]
    assert watch("air") == 1
    move_back(4)
    assert watch("air") == 1
    assert watch("air", str(uuid4())) == 2
    # 제외된 접속은 5분을 다시 시작하지 않는다.
    move_back(2)
    assert watch("air") == 3
    url = BASE + "/{}/watches"
    body = {"browser_id": browser_id}
    assert client.post(url.format("missing"), json=body).status_code == 404
    assert client.post(url.format("air"), json={"browser_id": "a"}).status_code == 422
    client.app.state.settings.db_read_only = True
    assert client.post(url.format("air"), json=body).status_code == 503
