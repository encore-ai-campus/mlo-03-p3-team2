import pytest
from fastapi.testclient import TestClient

from live.application import create_app
from live.config import Settings

PATH = "/api/internal/crawler-broadcast-products"


def test_legacy_list_and_crawler_disabled_by_default() -> None:
    app = create_app(Settings(_env_file=None))
    with TestClient(app) as disabled:
        assert disabled.get("/api/internal/crawler-broadcasts").status_code == 404


@pytest.mark.parametrize("broadcast_channel", [1, None])
def test_link_waits_for_projection_then_preserves_display_order(
    client: TestClient,
    broadcast_channel: int | None,
) -> None:
    with client.app.state.database.connect() as conn:
        conn.exec_driver_sql(
            "UPDATE broadcasts SET channel_id = ? WHERE id = 101", (broadcast_channel,)
        )
    assert isinstance(client.get("/api/broadcasts?type=live").json(), list)
    assert isinstance(client.get("/api/live/broadcasts").json()["items"], list)
    info = client.get(
        "/api/internal/crawler-broadcasts", params={"broadcast_key": "101"}
    ).json()
    assert info["broadcast_id"] == 101
    assert "channel_id" not in info
    assert info["product_ids"]
    payload = {"broadcast_id": 101, "product_ids": [900]}
    response = client.post(PATH, json=payload)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "PRODUCT_CATALOG_PENDING"
    with client.app.state.database.connect() as conn:
        conn.exec_driver_sql(
            "INSERT INTO product_catalog (id, channel_id, source_partition, is_deleted) VALUES (?, ?, ?, 0)",
            (900, None, 0),
        )
        conn.exec_driver_sql(
            "INSERT INTO product_catalog (id, source_partition, is_deleted) VALUES (901, 0, 1)"
        )
    deleted = client.post(PATH, json=payload | {"product_ids": [901]})
    assert deleted.status_code == 409
    assert deleted.json()["error"]["code"] == "PRODUCT_NOT_LINKABLE"
    saved = client.post(PATH, json=payload)
    assert saved.status_code == 200
    assert saved.json()[0]["product_id"] == 900
    assert saved.json()[0]["display_order"] > 0
    assert client.post(PATH, json=payload).json() == saved.json()
    after = client.get("/api/internal/crawler-broadcasts", params={"broadcast_id": 101})
    assert after.json()["product_ids"] == info["product_ids"] + [900]
    assert (
        client.post(PATH, json=payload | {"product_ids": [900, 900]}).status_code == 422
    )
    client.app.state.settings.db_read_only = True
    assert client.post(PATH, json=payload).status_code == 503
