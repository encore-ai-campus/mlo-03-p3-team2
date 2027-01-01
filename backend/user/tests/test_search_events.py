import json
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from kafka.errors import KafkaTimeoutError

from user.application import create_app
from user.config import Settings


def test_search_event_publication() -> None:
    event_id = str(uuid4())
    app = create_app(Settings(_env_file=None, search_events_enabled=True))
    with patch("user.catalog.search_events.KafkaProducer") as factory:
        producer = factory.return_value
        with TestClient(app) as client:
            response = client.post(
                "/api/search-events",
                json={"event_id": event_id, "keyword": "  Apple\t사과  "},
            )
            assert response.status_code == 204
            assert not response.content
            factory.assert_called_once()
            producer.send.return_value.get.assert_called_once_with(timeout=3)
            args, kwargs = producer.send.call_args
            assert args == ("enshora.catalog.search-event.v1",)
            assert kwargs["key"] == event_id.encode()
            payload = json.loads(kwargs["value"])
            assert payload.keys() == {"event_id", "keyword", "received_at"}
            assert payload["event_id"] == event_id
            assert payload["keyword"] == "apple 사과"
            assert (
                datetime.fromisoformat(payload["received_at"]).utcoffset()
                == timedelta()
            )

            producer.send.return_value.get.side_effect = KafkaTimeoutError()
            response = client.post(
                "/api/search-events", json={"event_id": event_id, "keyword": "사과"}
            )
            assert response.status_code == 503
            assert response.json()["error"]["code"] == "SEARCH_EVENT_UNAVAILABLE"
            factory.assert_called_once()
        producer.close.assert_called_once_with(timeout=1)


@pytest.mark.parametrize("keyword", ["  \t ", "사" * 81])
def test_invalid_search_is_not_published(keyword: str) -> None:
    app = create_app(Settings(_env_file=None, search_events_enabled=True))
    app.state.search_events = MagicMock()
    with TestClient(app) as client:
        response = client.post(
            "/api/search-events", json={"event_id": str(uuid4()), "keyword": keyword}
        )
        assert response.status_code == 422
        app.state.search_events.publish.assert_not_called()


def test_search_events_are_disabled_by_default() -> None:
    with patch("user.catalog.search_events.KafkaProducer") as factory:
        with TestClient(create_app(Settings(_env_file=None))) as client:
            assert (
                client.post(
                    "/api/search-events",
                    json={"event_id": str(uuid4()), "keyword": "사과"},
                ).status_code
                == 204
            )
        factory.assert_not_called()
