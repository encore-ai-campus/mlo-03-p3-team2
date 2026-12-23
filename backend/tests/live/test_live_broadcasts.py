from collections.abc import Iterator
from datetime import timedelta

import pytest
from fastapi import FastAPI, WebSocketDisconnect
from fastapi.testclient import TestClient

from app.auth.dependencies import require_admin
from app.core.config import Settings
from app.live.broadcast_service import PENDING_TTL, LiveBroadcastRegistry
from app.main import create_app

PATH = "/api/live/broadcasts"
HEADERS = {"origin": "https://testserver"}


@pytest.fixture
def app() -> FastAPI:
    app = create_app(Settings())
    app.dependency_overrides[require_admin] = lambda: None
    return app


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as client:
        yield client


def test_broadcast_is_listed_only_while_publishing(client: TestClient) -> None:
    first = client.post(PATH, json={"title": "  첫 방송  "})
    second = client.post(PATH, json={"title": "둘째 방송"})
    assert first.status_code == 201
    assert (first.json()["id"], first.json()["title"]) == (1, "첫 방송")
    assert second.json()["id"] == 2
    assert client.get(PATH).json() == {"items": []}

    with client.websocket_connect(f"{PATH}/1/signaling", headers=HEADERS) as publisher:
        publisher.send_json(
            {"role": "publisher", "publisher_key": first.json()["publisher_key"]}
        )
        assert publisher.receive_json() == {"type": "publishing"}
        with client.websocket_connect(f"{PATH}/1/signaling", headers=HEADERS) as viewer:
            viewer.send_json({"role": "viewer"})
            assert viewer.receive_json() == {"type": "waiting"}
            response = client.get(PATH)
            assert response.headers["cache-control"] == "no-store"
            [item] = response.json()["items"]
            assert item.pop("started_at")
            assert item == {"id": 1, "title": "첫 방송", "viewer_count": 1}
            with client.websocket_connect(
                f"{PATH}/1/signaling", headers=HEADERS
            ) as preview:
                preview.send_json({"role": "viewer", "is_preview": True})
                assert preview.receive_json() == {"type": "waiting"}
                [item] = client.get(PATH).json()["items"]
                assert item["viewer_count"] == 1
    assert client.get(PATH).json() == {"items": []}
    assert client.post(PATH, json={"title": "셋째 방송"}).json()["id"] == 3


@pytest.mark.parametrize("broadcast_id", [1, 103])
def test_publishing_requires_the_issued_key(
    client: TestClient, broadcast_id: int
) -> None:
    client.post(PATH, json={"title": "방송"})
    with client.websocket_connect(
        f"{PATH}/{broadcast_id}/signaling", headers=HEADERS
    ) as publisher:
        publisher.send_json({"role": "publisher", "publisher_key": "wrong"})
        with pytest.raises(WebSocketDisconnect) as error:
            publisher.receive_json()
    assert error.value.code == 1008
    assert client.get(PATH).json() == {"items": []}


def test_only_admin_can_create_broadcast(app: FastAPI, client: TestClient) -> None:
    app.dependency_overrides.clear()
    # DB 설정이 없는 환경에서도 로그인 정보가 없으면 방송을 만들지 않습니다.
    assert client.post(PATH, json={"title": "방송"}).status_code in (401, 503)


@pytest.mark.parametrize("title", ["", "   ", "가" * 101])
def test_broadcast_title_is_validated(client: TestClient, title: str) -> None:
    assert client.post(PATH, json={"title": title}).status_code == 422


def test_registry_skips_demo_ids_and_discards_unused_broadcasts() -> None:
    registry = LiveBroadcastRegistry()
    ids = [registry.create("방송").id for _ in range(101)]
    assert ids == [*range(1, 101), 500]

    unused = registry.create("방송")
    unused.created_at -= PENDING_TTL + timedelta(seconds=1)
    registry.create("방송")
    assert not registry.can_publish(unused.id, unused.publisher_key)
