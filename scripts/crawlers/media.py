from hashlib import sha256
from io import BytesIO

import httpx
from minio import Minio
from minio.error import MinioException
from urllib3 import PoolManager, Timeout
from urllib3.exceptions import HTTPError

from .config import CrawlerError, Settings
from .storage import clean_image_url

BUCKET = "enshora-media"
OBJECT_PREFIX = "products/crawler"
MAX_IMAGE_BYTES = 10 * 1024 * 1024
IMAGE_EXTENSIONS = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
    "image/avif": "avif",
}


def open_image_client() -> httpx.Client:
    return httpx.Client(timeout=httpx.Timeout(30, connect=5), trust_env=False)


def open_storage(settings: Settings) -> Minio:
    url = settings.minio_endpoint
    if url is None or not settings.minio_access_key or not settings.minio_secret_key:
        raise CrawlerError("MinIO 주소와 접속 키를 설정해 주세요.")
    return Minio(
        str(url).split("://", 1)[1].rstrip("/"),
        access_key=settings.minio_access_key,
        secret_key=settings.minio_secret_key.get_secret_value(),
        secure=url.scheme == "https",
        http_client=PoolManager(timeout=Timeout(connect=5, read=30), retries=False),
    )


def upload_image(
    client: httpx.Client, storage: Minio, source: str, source_id: str, url: str
) -> str | None:
    if not clean_image_url(url):
        return None
    try:
        with client.stream("GET", url) as response:
            if response.status_code in (404, 410):
                return None
            response.raise_for_status()
            content_type = (
                response.headers.get("content-type", "").split(";", 1)[0].lower()
            )
            if (
                content_type not in IMAGE_EXTENSIONS
                and content_type != "application/octet-stream"
            ):
                return None
            with BytesIO() as image:
                for chunk in response.iter_bytes(chunk_size=65536):
                    image.write(chunk)
                    if image.tell() > MAX_IMAGE_BYTES:
                        return None
                size = image.tell()
                if not size:
                    return None
                if content_type == "application/octet-stream":
                    image.seek(0)
                    if image.read(3) != b"\xff\xd8\xff":
                        return None
                    content_type = "image/jpeg"
                digest = sha256(image.getbuffer()).hexdigest()[:16]
                key = f"{OBJECT_PREFIX}/{source}-{source_id}-{digest}.{IMAGE_EXTENSIONS[content_type]}"
                image.seek(0)
                storage.put_object(BUCKET, key, image, size, content_type=content_type)
    except (httpx.HTTPError, HTTPError, MinioException) as exc:
        raise CrawlerError(f"{source} 상품 {source_id} 이미지 저장 실패") from exc
    return f"/media/{key}"
