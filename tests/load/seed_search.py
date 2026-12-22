"""MariaDB와 Elasticsearch 검색 비교용 데이터를 누적 생성합니다."""

import argparse
import logging
import os
import random
import re
from datetime import datetime

from sqlalchemy import Connection, create_engine, make_url, text

logger = logging.getLogger(__name__)
BATCH_SIZE = 1_000
PREFIX = "search-bench-p-"
BROADCAST_TOPICS = ("산지 직송", "오늘의 식탁", "신선식품 특집", "우리집 장보기")
COMMON = ("유기농 채소", "한우 구이 세트", "파스타 밀키트")
REGULAR = ("제철 사과", "방울토마토", "손질 오징어", "생들기름", "통밀 식빵")
OPTIONS = ("실속 구성", "가족 세트", "대용량", "산지 직송", "소포장")
VIDEO_TYPES = {3: ("live",), 4: ("replay", "recorded")}
VIDEO_STATUSES = {"live": "active", "replay": "published", "recorded": "recorded"}

INSERT_BROADCAST = text("""
    INSERT INTO live_broadcasts (broadcast_key, title)
    VALUES (:broadcast_key, :title)
    ON DUPLICATE KEY UPDATE id = LAST_INSERT_ID(id)
""")
INSERT_VIDEO = text("""
    INSERT INTO live_videos (broadcast_id, title, playback_type, status, published_at)
    SELECT :broadcast_id, :title, :playback_type, :status, :published_at
    WHERE NOT EXISTS (
        SELECT 1 FROM live_videos
        WHERE broadcast_id = :broadcast_id AND playback_type = :playback_type
    )
""")
INSERT_PRODUCT = text("""
    INSERT INTO live_products (product_key, broadcast_key, broadcast_id, name, price)
    VALUES (:product_key, :broadcast_key, :broadcast_id, :name, :price)
    ON DUPLICATE KEY UPDATE id = id
""")
SELECT_PRODUCTS = text("""
    SELECT p.id, p.product_key, b.broadcast_key, p.name AS product_name,
           b.title AS broadcast_title, p.price
    FROM live_products AS p
    JOIN live_broadcasts AS b ON b.id = p.broadcast_id
    WHERE p.id > :after_id
    ORDER BY p.id
    LIMIT :batch_size
""")


def add_batch(conn: Connection, start: int, end: int) -> None:
    broadcast_ids = {}
    products = []
    for number in range(start, end):
        block, slot = divmod(number - 1, BATCH_SIZE)
        # 블록마다 상품의 94.8%는 영상 없이, 4.8%는 라이브, 0.4%는 다시보기로 연결합니다.
        if slot < 948:
            group = slot // 316
        else:
            group = 3 if slot < 996 else 4
        broadcast_key = f"search-bench-b-{block:010d}-{group}"
        if group not in broadcast_ids:
            title = f"{BROADCAST_TOPICS[(block + group) % len(BROADCAST_TOPICS)]} {block + 1}회"
            result = conn.execute(
                INSERT_BROADCAST, {"broadcast_key": broadcast_key, "title": title}
            )
            broadcast_id = result.lastrowid
            broadcast_ids[group] = broadcast_id
            for playback_type in VIDEO_TYPES.get(group, ()):
                conn.execute(
                    INSERT_VIDEO,
                    {
                        "broadcast_id": broadcast_id,
                        "title": f"{title} {playback_type}",
                        "playback_type": playback_type,
                        "status": VIDEO_STATUSES[playback_type],
                        "published_at": datetime(2026, 1, 1)
                        if playback_type == "replay"
                        else None,
                    },
                )

        rng = random.Random(number)
        position = number % BATCH_SIZE
        if position == 0:
            name = "양송이 버섯"
        elif number % 3_000 == 999:
            name = "적양배추"
        elif position < 180:
            name = rng.choice(COMMON)
        else:
            name = rng.choice(REGULAR)

        products.append(
            {
                "product_key": f"{PREFIX}{number:010d}",
                "broadcast_key": broadcast_key,
                "broadcast_id": broadcast_ids[group],
                "name": f"{name} {rng.choice(OPTIONS)}",
                "price": rng.randrange(49, 800) * 100,
            }
        )
    conn.execute(INSERT_PRODUCT, products)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--total", type=int, required=True, help="벤치마크 상품 누적 목표 건수"
    )
    args = parser.parse_args()
    if not 1 <= args.total <= 2_000_000_000:
        parser.error("--total은 1~2,000,000,000 범위여야 합니다.")

    db_url = os.getenv("SEARCH_BENCH_DATABASE_URL", "")
    es_url = os.getenv("SEARCH_BENCH_ES_URL", "")
    if not db_url or not es_url:
        parser.error("SEARCH_BENCH_DATABASE_URL과 SEARCH_BENCH_ES_URL을 설정하세요.")

    url = make_url(db_url)
    if not re.fullmatch(r"search_bench_[a-z0-9_]{1,40}", url.database or ""):
        parser.error("MariaDB에 search_bench_로 시작하는 전용 스키마를 지정하세요.")

    from elasticsearch import Elasticsearch, helpers

    index = url.database
    auth = None
    if username := os.getenv("SEARCH_BENCH_ES_USER"):
        auth = (username, os.environ["SEARCH_BENCH_ES_PASSWORD"])

    engine = create_engine(url, pool_pre_ping=True, hide_parameters=True)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        with (
            engine.connect() as lock,
            Elasticsearch(
                es_url, basic_auth=auth, ca_certs=os.getenv("SEARCH_BENCH_ES_CA_CERT")
            ) as es,
        ):
            if lock.scalar(text("SELECT GET_LOCK(:name, 0)"), {"name": index}) != 1:
                parser.error("같은 스키마에서 데이터 생성이 이미 진행 중입니다.")
            try:
                last_key = lock.scalar(
                    text(
                        "SELECT MAX(product_key) FROM live_products WHERE product_key LIKE :key"
                    ),
                    {"key": f"{PREFIX}%"},
                )
                if last_key and int(last_key.removeprefix(PREFIX)) > args.total:
                    parser.error("기존 생성 건수 이상의 --total을 지정하세요.")

                if not es.indices.exists(index=index):
                    es.indices.create(
                        index=index,
                        settings={"number_of_shards": 1, "number_of_replicas": 0},
                        mappings={
                            "properties": {
                                "id": {"type": "long"},
                                "product_key": {"type": "keyword"},
                                "broadcast_key": {"type": "keyword"},
                                "product_name": {"type": "text", "analyzer": "nori"},
                                "broadcast_title": {"type": "text", "analyzer": "nori"},
                                "price": {"type": "integer"},
                            }
                        },
                    )

                for start in range(1, args.total + 1, BATCH_SIZE):
                    end = min(start + BATCH_SIZE, args.total + 1)
                    with engine.begin() as conn:
                        add_batch(conn, start, end)
                    logger.info("MariaDB 상품 생성 %s/%s", end - 1, args.total)

                # 마이그레이션에 포함된 상품도 색인해 두 저장소의 비교 대상을 맞춥니다.
                count = 0
                after_id = 0
                while True:
                    with engine.connect() as conn:
                        rows = (
                            conn.execute(
                                SELECT_PRODUCTS,
                                {"after_id": after_id, "batch_size": BATCH_SIZE},
                            )
                            .mappings()
                            .all()
                        )
                    if not rows:
                        break
                    indexed, failed = helpers.bulk(
                        es,
                        (
                            {"_index": index, "_id": row["id"], "_source": dict(row)}
                            for row in rows
                        ),
                        raise_on_error=False,
                        stats_only=True,
                    )
                    if failed:
                        raise RuntimeError(
                            f"ES 색인 {failed}건 실패. 같은 --total로 다시 실행하세요."
                        )
                    count += indexed
                    after_id = rows[-1]["id"]
                    logger.info("Elasticsearch 상품 색인 %s건", count)

                es.indices.refresh(index=index)
                actual = es.count(index=index)["count"]
                if actual != count:
                    raise RuntimeError(
                        f"상품 수 불일치: MariaDB {count}건, ES {actual}건"
                    )
                logger.info(
                    "데이터 생성 완료. MariaDB와 Elasticsearch 각각 %s건", count
                )
            finally:
                lock.execute(text("SELECT RELEASE_LOCK(:name)"), {"name": index})
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
