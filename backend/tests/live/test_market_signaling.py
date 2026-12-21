from secrets import token_urlsafe

import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import Settings
from app.main import create_app

PATH = "/api/live/broadcasts/market/signaling"
ORIGIN = "http://localhost:5173"
KEY = token_urlsafe(32)


def test_signaling_rejects_disabled_or_untrusted_connections() -> None:
    with (
        TestClient(create_app(Settings(live_publisher_key=None))) as client,
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect(PATH, headers={"origin": ORIGIN}),
    ):
        pytest.fail("시그널링 설정이 없으면 연결을 거부해야 합니다.")

    settings = Settings(
        live_publisher_key=SecretStr(KEY), cors_allowed_origins=[ORIGIN]
    )
    with TestClient(create_app(settings)) as client:
        with (
            pytest.raises(WebSocketDisconnect),
            client.websocket_connect(PATH, headers={"origin": "https://other.example"}),
        ):
            pytest.fail("허용되지 않은 출처의 연결을 거부해야 합니다.")
        with client.websocket_connect(PATH, headers={"origin": ORIGIN}) as socket:
            socket.send_json({"role": "publisher", "publisher_key": "incorrect"})
            with pytest.raises(WebSocketDisconnect) as error:
                socket.receive_json()
            assert error.value.code == 1008


def test_signaling_routes_to_each_viewer_and_resets_on_broadcast_end() -> None:
    settings = Settings(
        live_publisher_key=SecretStr(KEY), cors_allowed_origins=[ORIGIN]
    )
    headers = {"origin": ORIGIN}
    publisher_join = {"role": "publisher", "publisher_key": KEY}
    with (
        TestClient(create_app(settings)) as client,
        client.websocket_connect(PATH, headers=headers) as first_viewer,
    ):
        first_viewer.send_json({"role": "viewer"})
        assert first_viewer.receive_json() == {"type": "waiting"}

        with client.websocket_connect(PATH, headers=headers) as publisher:
            publisher.send_json(publisher_join)
            assert publisher.receive_json() == {"type": "publishing"}
            first_id = publisher.receive_json()["peer_id"]

            with client.websocket_connect(PATH, headers=headers) as duplicate:
                duplicate.send_json(publisher_join)
                with pytest.raises(WebSocketDisconnect) as error:
                    duplicate.receive_json()
                assert error.value.code == 1008

            with client.websocket_connect(PATH, headers=headers) as second_viewer:
                second_viewer.send_json({"role": "viewer"})
                assert second_viewer.receive_json() == {"type": "waiting"}
                second_id = publisher.receive_json()["peer_id"]
                assert first_id != second_id

                for viewer, peer_id in (
                    (first_viewer, first_id),
                    (second_viewer, second_id),
                ):
                    offer = {
                        "type": "offer",
                        "peer_id": peer_id,
                        "payload": {"sdp": peer_id},
                    }
                    publisher.send_json(offer)
                    assert viewer.receive_json() == offer

                # 다른 시청자의 ID를 보낸 메시지는 송출자에게 전달하지 않습니다.
                first_viewer.send_json(
                    {"type": "answer", "peer_id": second_id, "payload": {}}
                )
                response = {
                    "type": "candidate",
                    "peer_id": first_id,
                    "payload": {"candidate": "a"},
                }
                first_viewer.send_json(response)
                assert publisher.receive_json() == response

            assert publisher.receive_json() == {
                "type": "viewer_left",
                "peer_id": second_id,
            }

        assert first_viewer.receive_json() == {"type": "broadcast_ended"}
        with client.websocket_connect(PATH, headers=headers) as next_publisher:
            next_publisher.send_json(publisher_join)
            assert next_publisher.receive_json() == {"type": "publishing"}
            assert next_publisher.receive_json()["peer_id"] != first_id
