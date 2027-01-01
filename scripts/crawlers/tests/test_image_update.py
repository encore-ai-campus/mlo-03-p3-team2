from unittest.mock import Mock

import httpx
import pytest

from scripts.crawlers import image_update, media
from scripts.crawlers.config import CrawlerError, Settings

SOURCE = "https://images.test/1.jpg"
SAVED = "/media/products/crawler/new.jpg"


def test_image_update_uploads_only_saved_items(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(image_update, "load_settings", lambda: Settings(_env_file=None))
    monkeypatch.setattr(image_update, "open_api", lambda _: httpx.Client())
    monkeypatch.setattr(
        image_update,
        "stored_products",
        lambda *_: [
            {"source_id": "1", "image_url": None, "category_code": "produce"},
            {"source_id": "2", "image_url": SAVED, "category_code": "produce"},
        ],
    )
    open_storage = Mock()
    monkeypatch.setattr(image_update, "open_storage", open_storage)
    up = Mock(return_value=SAVED)
    monkeypatch.setattr(image_update, "upload_image", up)
    patch = Mock(return_value={"matched_count": 1})
    monkeypatch.setattr(image_update, "request", patch)

    def read_images(code: str, ids: set[str]) -> dict[str, str]:
        assert code == "907"
        assert ids == {"1", "2"}
        return {key: SOURCE for key in ("1", "2", "999")}

    image_update.update_images("kurly", ["907"], read_images, dry_run=True)
    open_storage.assert_not_called()
    patch.assert_not_called()
    image_update.update_images("kurly", ["907"], read_images)
    assert up.call_count == 2
    assert patch.call_args.args[1:] == ("PATCH", "/api/internal/crawler-product-images")
    assert patch.call_args.kwargs["json"] == {
        "source": "kurly",
        "items": [{"source_id": "1", "image_url": SAVED}],
    }


@pytest.mark.parametrize("mime", ["image/jpeg", "application/octet-stream"])
def test_upload_uses_existing_bucket_and_content_address(mime: str) -> None:
    content = b"\xff\xd8\xfftest-jpeg"
    storage = Mock()
    uploaded = {}

    def put(bucket, key, stream, length, *, content_type):
        assert bucket == "enshora-media" and length == len(content)
        assert content_type == "image/jpeg"
        uploaded[key] = stream.read(length)

    storage.put_object.side_effect = put
    transport = httpx.MockTransport(
        lambda _: httpx.Response(200, headers={"content-type": mime}, content=content)
    )
    with httpx.Client(transport=transport) as client:
        first = media.upload_image(client, storage, "kurly", "1", SOURCE)
        second = media.upload_image(client, storage, "kurly", "1", SOURCE)
    assert first == second
    (key,) = uploaded
    assert key.startswith("products/crawler/kurly-1-")
    assert first == "/media/" + key
    assert uploaded[key] == content


@pytest.mark.parametrize(
    "status,mime",
    [(404, "image/jpeg"), (200, "text/html"), (200, "application/octet-stream")],
)
def test_unavailable_image_is_not_uploaded(status: int, mime: str) -> None:
    storage = Mock()
    transport = httpx.MockTransport(
        lambda _: httpx.Response(
            status, headers={"content-type": mime}, content=b"body"
        )
    )
    with httpx.Client(transport=transport) as client:
        assert media.upload_image(client, storage, "kurly", "1", SOURCE) is None
    storage.put_object.assert_not_called()


def test_upload_error_is_reported_without_saving() -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(503))
    with (
        httpx.Client(transport=transport) as client,
        pytest.raises(CrawlerError, match="kurly"),
    ):
        media.upload_image(client, Mock(), "kurly", "1", SOURCE)
