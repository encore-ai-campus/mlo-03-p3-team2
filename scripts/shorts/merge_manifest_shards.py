"""샤드별 한국어 메타데이터 JSON(output_*.json)을 manifest.json에 병합·검증하는 스크립트."""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

STR_FIELDS = (
    "title",
    "description",
    "channel_name",
    "product_name",
    "product_emoji",
    "notice",
)
INT_FIELDS = ("product_price", "product_stock")


def merge_and_validate(manifest_path: Path, shard_dir: Path, pattern: str) -> None:
    """샤드 출력을 manifest.json에 병합하고 모든 필수 필드를 검증한다."""
    by_id: dict[int, dict[str, Any]] = {}
    shard_files = sorted(shard_dir.glob(pattern))
    if not shard_files:
        raise RuntimeError(f"샤드 파일을 찾지 못했습니다: {shard_dir}/{pattern}")

    for shard_file in shard_files:
        rows = json.loads(shard_file.read_text(encoding="utf-8"))
        for row in rows:
            by_id[int(row["pixabay_id"])] = row
    logger.info("샤드 %d개에서 %d건 로드 완료", len(shard_files), len(by_id))

    backup_path = manifest_path.with_suffix(".json.bak")
    shutil.copy2(manifest_path, backup_path)

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    items: list[dict[str, Any]] = data["items"]

    updated = 0
    for item in items:
        pid = int(item["pixabay_id"])
        if pid in by_id:
            src = by_id[pid]
            for key in STR_FIELDS:
                item[key] = str(src[key]).strip()
            for key in INT_FIELDS:
                item[key] = int(src[key])
            updated += 1

    missing = 0
    empty = 0
    bad = 0
    for item in items:
        for key in STR_FIELDS:
            val = item.get(key)
            if val is None:
                missing += 1
            elif not isinstance(val, str) or not val.strip():
                empty += 1
        for key in INT_FIELDS:
            val = item.get(key)
            if not isinstance(val, int) or isinstance(val, bool) or val <= 0:
                bad += 1

    logger.info(
        "검증 결과: TOTAL=%d UPDATED=%d MISSING=%d EMPTY=%d BAD=%d",
        len(items),
        updated,
        missing,
        empty,
        bad,
    )
    if missing or empty or bad:
        raise RuntimeError(
            f"메타데이터 검증 실패: missing={missing}, empty={empty}, bad={bad}"
        )

    data["updated_at"] = datetime.now(UTC).isoformat()
    data["total_count"] = len(items)
    tmp_path = manifest_path.with_suffix(".json.tmp")
    tmp_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    tmp_path.replace(manifest_path)
    logger.info("병합 저장 완료: %s (백업: %s)", manifest_path, backup_path.name)


def main() -> int:
    parser = argparse.ArgumentParser(description="쇼츠 메타데이터 샤드 병합 및 검증")
    parser.add_argument("--manifest", required=True, help="대상 manifest.json 경로")
    parser.add_argument(
        "--shard-dir", required=True, help="샤드 output_*.json 디렉터리"
    )
    parser.add_argument(
        "--pattern", default="output_*.json", help="샤드 파일 글롭 패턴"
    )
    args = parser.parse_args()

    merge_and_validate(Path(args.manifest), Path(args.shard_dir), args.pattern)
    return 0


if __name__ == "__main__":
    sys.exit(main())
