import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

URL = "ws://enshora.example.test/api/live/broadcasts/103/signaling"
ORIGIN = "https://enshora.example.test"


def test_studio_accepts_keyless_publishing_and_viewing_behind_tls_proxy() -> None:
    settings = Settings(cors_allowed_origins=[], live_publisher_key=None)
    headers = {"origin": ORIGIN}
    with (
        TestClient(create_app(settings)) as client,
        client.websocket_connect(URL, headers=headers) as viewer,
    ):
        viewer.send_json({"role": "viewer"})
        assert viewer.receive_json() == {"type": "waiting"}
        with client.websocket_connect(URL, headers=headers) as publisher:
            publisher.send_json({"role": "publisher"})
            assert publisher.receive_json() == {"type": "publishing"}
            peer_id = publisher.receive_json()["peer_id"]
            with client.websocket_connect(URL, headers=headers) as duplicate:
                duplicate.send_json({"role": "publisher"})
                with pytest.raises(WebSocketDisconnect) as error:
                    duplicate.receive_json()
                assert error.value.code == 1008
            offer = {"type": "offer", "peer_id": peer_id, "payload": {"sdp": "demo"}}
            publisher.send_json(offer)
            assert viewer.receive_json() == offer
        assert viewer.receive_json() == {"type": "broadcast_ended"}


def test_studio_rejects_unrelated_browser_origin() -> None:
    with (
        TestClient(create_app(Settings())) as client,
        pytest.raises(WebSocketDisconnect) as error,
        client.websocket_connect(URL, headers={"origin": "https://other.example.test"}),
    ):
        pytest.fail("서비스 주소와 허용된 Origin에서만 연결할 수 있어야 합니다.")
    assert error.value.code == 1008


def test_studio_broadcasts_isolate_publishing_signals_and_end_notifications() -> None:
    app = create_app(Settings())
    other_url = URL.replace("/103/", "/104/")
    headers = {"origin": ORIGIN}
    with (
        TestClient(app) as client,
        client.websocket_connect(other_url, headers=headers) as other_viewer,
        client.websocket_connect(other_url, headers=headers) as other_publisher,
        client.websocket_connect(URL, headers=headers) as viewer,
    ):
        other_viewer.send_json({"role": "viewer"})
        assert other_viewer.receive_json() == {"type": "waiting"}
        other_publisher.send_json({"role": "publisher"})
        assert other_publisher.receive_json() == {"type": "publishing"}
        other_peer_id = other_publisher.receive_json()["peer_id"]
        viewer.send_json({"role": "viewer"})
        assert viewer.receive_json() == {"type": "waiting"}

        with client.websocket_connect(URL, headers=headers) as publisher:
            publisher.send_json({"role": "publisher"})
            assert publisher.receive_json() == {"type": "publishing"}
            peer_id = publisher.receive_json()["peer_id"]
            assert peer_id != other_peer_id
            for room_url in (URL, other_url):
                with client.websocket_connect(room_url, headers=headers) as duplicate:
                    duplicate.send_json({"role": "publisher"})
                    with pytest.raises(WebSocketDisconnect) as error:
                        duplicate.receive_json()
                    assert error.value.code == 1008

            publisher.send_json(
                {
                    "type": "offer",
                    "peer_id": other_peer_id,
                    "payload": {"sdp": "다른 방"},
                }
            )
            offer = {"type": "offer", "peer_id": peer_id, "payload": {"sdp": "103번"}}
            publisher.send_json(offer)
            assert viewer.receive_json() == offer

        assert viewer.receive_json() == {"type": "broadcast_ended"}
        other_offer = {
            "type": "offer",
            "peer_id": other_peer_id,
            "payload": {"sdp": "104번"},
        }
        other_publisher.send_json(other_offer)
        assert other_viewer.receive_json() == other_offer
        answer = {
            "type": "answer",
            "peer_id": other_peer_id,
            "payload": {"sdp": "응답"},
        }
        other_viewer.send_json(answer)
        assert other_publisher.receive_json() == answer

    assert app.state.studio_rooms == {}


def test_studio_keeps_rooms_only_while_participants_are_connected() -> None:
    app = create_app(Settings())
    broadcast_id = 9001
    url = URL.replace("/103/", f"/{broadcast_id}/")
    headers = {"origin": ORIGIN}
    with TestClient(app) as client:
        with client.websocket_connect(url, headers=headers):
            assert app.state.studio_rooms == {}
        with client.websocket_connect(url, headers=headers) as invalid:
            invalid.send_json({"role": "invalid"})
            with pytest.raises(WebSocketDisconnect) as error:
                invalid.receive_json()
            assert error.value.code == 1008
        assert app.state.studio_rooms == {}

        with client.websocket_connect(url, headers=headers) as viewer:
            viewer.send_json({"role": "viewer"})
            assert viewer.receive_json() == {"type": "waiting"}
            room = app.state.studio_rooms[broadcast_id]
            with client.websocket_connect(url, headers=headers) as publisher:
                publisher.send_json({"role": "publisher"})
                assert publisher.receive_json() == {"type": "publishing"}
            assert viewer.receive_json() == {"type": "broadcast_ended"}
            assert app.state.studio_rooms[broadcast_id] is room
        assert app.state.studio_rooms == {}

        with client.websocket_connect(url, headers=headers) as viewer:
            viewer.send_json({"role": "viewer"})
            assert viewer.receive_json() == {"type": "waiting"}
            assert app.state.studio_rooms[broadcast_id] is not room
        assert app.state.studio_rooms == {}


@pytest.mark.parametrize("broadcast_id", ["0", "abc", "1.5", "-1"])
def test_studio_rejects_invalid_broadcast_ids(broadcast_id: str) -> None:
    app = create_app(Settings())
    with TestClient(app) as client:
        with (
            pytest.raises(WebSocketDisconnect),
            client.websocket_connect(
                URL.replace("/103/", f"/{broadcast_id}/"), headers={"origin": ORIGIN}
            ),
        ):
            pytest.fail("방송 ID는 1 이상의 정수여야 합니다.")
        assert app.state.studio_rooms == {}
