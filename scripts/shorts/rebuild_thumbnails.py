"""원본 MP4를 읽어 쇼츠 썸네일을 재생성하고 선택적으로 MinIO에 올린다."""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import statistics
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from PIL import Image

logger = logging.getLogger(__name__)

CROP = (
    r"crop=trunc(min(iw\,ih*9/16)/2)*2:trunc(min(ih\,iw*16/9)/2)*2:"
    "(iw-ow)/2:(ih-oh)/2"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--keys-file", type=Path, help="처리할 stem 또는 key의 JSON 목록"
    )
    parser.add_argument("--width", type=int, default=540)
    parser.add_argument("--height", type=int, default=960)
    parser.add_argument("--quality", type=int, default=78)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--skip-existing", action="store_true")
    parser.add_argument("--upload-minio", action="store_true")
    parser.add_argument("--minio-endpoint", default="http://192.168.0.161:9000")
    parser.add_argument("--minio-bucket", default="enshora-media")
    parser.add_argument("--minio-prefix", default="clips/")
    parser.add_argument("--upload-workers", type=int, default=8)
    parser.add_argument(
        "--dry-run", action="store_true", help="파일 생성과 업로드 없이 대상만 확인"
    )
    args = parser.parse_args()
    args.raw_dir = args.raw_dir.resolve()
    args.output_dir = args.output_dir.resolve()
    if not args.raw_dir.is_dir():
        parser.error("원본 디렉터리가 없습니다.")
    if args.output_dir.is_relative_to(args.raw_dir):
        parser.error("출력 디렉터리는 원본 디렉터리 밖에 있어야 합니다.")
    if min(args.width, args.height, args.workers, args.upload_workers) < 1:
        parser.error("크기와 작업자 수는 양수여야 합니다.")
    if not 1 <= args.quality <= 100:
        parser.error("품질은 1~100 사이여야 합니다.")
    return args


def read_stems(path: Path) -> set[str]:
    items = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(items, list):
        raise TypeError("키 파일은 JSON 배열이어야 합니다.")
    stems = set()
    for item in items:
        if isinstance(item, dict):
            item = item.get("stem") or item.get("key")
        if not isinstance(item, str) or not item.strip():
            raise ValueError("각 항목에는 문자열 또는 stem, key 중 하나가 필요합니다.")
        name = Path(item).name
        stems.add(Path(name).stem if name.lower().endswith((".mp4", ".jpg")) else name)
    return stems


def generate(video: Path, args: argparse.Namespace) -> Path:
    target = args.output_dir / f"{video.stem}.jpg"
    frame = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-i",
            str(video),
            "-frames:v",
            "1",
            "-vf",
            f"{CROP},scale={args.width}:{args.height}:flags=lanczos",
            "-f",
            "image2pipe",
            "-vcodec",
            "png",
            "-",
        ],
        capture_output=True,
        check=True,
    )
    # 같은 디렉터리에서 임시 파일을 닫은 후 교체해 Windows에서도 원자성을 유지한다.
    with NamedTemporaryFile(dir=args.output_dir, suffix=".tmp", delete=False) as stream:
        temp = Path(stream.name)
    try:
        with Image.open(BytesIO(frame.stdout)) as image:
            image.convert("RGB").save(
                temp,
                format="JPEG",
                quality=args.quality,
                optimize=True,
                progressive=True,
            )
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)
    return target


def minio_client(args: argparse.Namespace) -> Any:
    for key in ("MINIO_ACCESS_KEY", "MINIO_SECRET_KEY"):
        if not os.environ.get(key):
            raise SystemExit(f"MinIO 업로드에 필요한 환경변수가 없습니다: {key}")

    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=args.minio_endpoint,
        aws_access_key_id=os.environ["MINIO_ACCESS_KEY"],
        aws_secret_access_key=os.environ["MINIO_SECRET_KEY"],
        config=Config(max_pool_connections=args.upload_workers * 2),
    )


def upload(client: Any, path: Path, args: argparse.Namespace) -> None:
    client.put_object(
        Bucket=args.minio_bucket,
        Key=f"{args.minio_prefix}{path.name}",
        Body=path.read_bytes(),
        ContentType="image/jpeg",
        CacheControl="public, max-age=86400",
    )


def print_sizes(sizes: list[int]) -> None:
    kb = sorted(size / 1024 for size in sizes) or [0]
    print(
        f"합계 {sum(sizes) / 1024**2:.2f} MB | 평균 {statistics.mean(kb):.1f} KB | "
        f"중앙값 {statistics.median(kb):.1f} KB | "
        f"p95 {kb[math.ceil(len(kb) * 0.95) - 1]:.1f} KB | 최대 {kb[-1]:.1f} KB"
    )


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    stems = read_stems(args.keys_file) if args.keys_file else None
    videos = []
    skipped = 0
    for video in sorted(args.raw_dir.iterdir()):
        if video.suffix.lower() != ".mp4" or not video.is_file():
            continue
        if stems is not None and video.stem not in stems:
            continue
        if args.skip_existing and (args.output_dir / f"{video.stem}.jpg").is_file():
            skipped += 1
            continue
        videos.append(video)

    if args.dry_run:
        print(f"생성 예정 {len(videos)}건, 건너뜀 {skipped}건")
        if args.upload_minio:
            print(f"업로드 예정 {len(videos)}건")
            for video in videos[:5]:
                print(f"{args.minio_prefix}{video.stem}.jpg")
        return 0

    client = minio_client(args) if args.upload_minio else None
    args.output_dir.mkdir(parents=True, exist_ok=True)
    sizes = []
    uploads = {}
    upload_failed = 0
    with (
        ThreadPoolExecutor(args.upload_workers) as uploader,
        ThreadPoolExecutor(args.workers) as pool,
    ):
        jobs = {pool.submit(generate, video, args): video for video in videos}
        for count, job in enumerate(as_completed(jobs), 1):
            try:
                path = job.result()
                sizes.append(path.stat().st_size)
                if client is not None:
                    uploads[uploader.submit(upload, client, path, args)] = path
            except (OSError, subprocess.CalledProcessError, ValueError) as exc:
                logger.error("생성 실패 %s: %s", jobs[job], exc)
            if count % 200 == 0:
                logger.info("생성 진행 %d/%d", count, len(jobs))

        for count, job in enumerate(as_completed(uploads), 1):
            if exc := job.exception():
                upload_failed += 1
                logger.error("업로드 실패 %s: %s", uploads[job], type(exc).__name__)
            if count % 200 == 0:
                logger.info("업로드 진행 %d/%d", count, len(uploads))

    failed = len(videos) - len(sizes)
    print(f"생성 성공 {len(sizes)}건, 건너뜀 {skipped}건, 실패 {failed}건")
    print_sizes(sizes)
    if client is not None:
        print(f"업로드 성공 {len(uploads) - upload_failed}건, 실패 {upload_failed}건")
    return int(failed + upload_failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
