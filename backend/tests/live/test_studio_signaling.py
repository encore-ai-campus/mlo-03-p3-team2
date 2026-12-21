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
