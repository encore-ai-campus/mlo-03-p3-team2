# 라이브 상품 목록과 상품명 검색

프론트 메인과 검색 화면은 기존 `live_products` 테이블을 조회합니다. 상품 데이터는 API 응답에서 가져오고, 데모 상품 사진은 프론트엔드가 `product_key`로 선택하는 정적 예시 이미지입니다. 사진 경로나 이미지는 DB에 저장하지 않습니다.

## 상품 목록 — `GET /api/products`

| 파라미터 | 설명 |
| --- | --- |
| `after_id` | 이전 페이지 응답의 `next_after_id`; 기본값 `0` |
| `limit` | 1~50개; 기본값 `10` |

## 상품명 검색 — `GET /api/products/search`

| 파라미터 | 설명 |
| --- | --- |
| `q` | 앞뒤 공백을 제거한 상품명 검색어, 1~80자 |
| `after_id` | 이전 페이지 응답의 `next_after_id`; 기본값 `0` |
| `limit` | 1~50개; 기본값 `20` |

두 엔드포인트는 `items`와 `next_after_id`를 반환합니다. 검색은 상품명 부분 일치이며 `%`, `_`, `!`는 와일드카드가 아닌 문자 그대로 처리합니다. 입력과 조회 개수를 제한합니다.

상품명 검색 응답에는 `total_count`도 포함됩니다. `after_id`와 `limit`에 관계없이 상품명이
일치하는 전체 행 수입니다. 검색 화면은 최대 20개 상품 카드를 그리고 제목에 전체 건수를 표시합니다.

```json
{
  "items": [
    {
      "id": 3,
      "product_key": "pastaKit",
      "broadcast_key": "pasta",
      "name": "버섯 크림 파스타 밀키트",
      "price": 12900
    }
  ],
  "next_after_id": null
}
```

## 방송 제목 검색

메인 화면의 검색창은 상품 검색과 함께 `GET /api/live/broadcasts/search`도 호출합니다.
방송 검색은 동일한 `q`, `limit`, `after_id`를 사용하며 커서는 상품 검색과 별개입니다.
원래 방송 제목, 영상 제목, 또는 방송에 연결된 상품명에 검색어가 포함되면 영상 ID
순서로 반환합니다. 상품은 `live_products.broadcast_id`로 방송에 연결합니다.
`playback_type`이 `live` 또는 `replay`인 영상만 검색합니다.
각 결과에는 `id`, `broadcast_key`, `broadcast_title`, `video_title`, `playback_type`이 있습니다.

방송 검색을 실행하려면 MariaDB에 `20261219_enshora_schema`를 포함한 마이그레이션을
적용하고 `live_broadcasts`와 `live_videos`에 실제 방송·영상 데이터를 등록합니다.
`live_videos.broadcast_id`는 `live_broadcasts.id`를 참조합니다.

### MariaDB 테이블 정의

다음 SQL은 기존 Alembic 마이그레이션의 두 테이블 정의를 확인하기 위한 예시입니다.
프로젝트 DB에 반영할 때는 Alembic을 사용합니다.

```sql
CREATE TABLE live_broadcasts (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    broadcast_key VARCHAR(50) NOT NULL,
    title VARCHAR(200) NOT NULL,
    scheduled_at DATETIME(6),
    started_at DATETIME(6),
    ended_at DATETIME(6),
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT uq_live_broadcasts_key UNIQUE (broadcast_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE live_videos (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    broadcast_id BIGINT UNSIGNED NOT NULL,
    title VARCHAR(200) NOT NULL,
    playback_type VARCHAR(20) NOT NULL,
    status VARCHAR(20) NOT NULL,
    playback_ref VARCHAR(2048),
    thumbnail_url VARCHAR(2048),
    published_at DATETIME(6),
    duration_ms INT UNSIGNED,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_live_videos_broadcast_id
        FOREIGN KEY (broadcast_id) REFERENCES live_broadcasts(id),
    CONSTRAINT ck_live_videos_type
        CHECK (playback_type IN ('live', 'recorded', 'replay')),
    INDEX ix_live_videos_1 (status, published_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

## 로컬 확인

`backend/`에서 Alembic 마이그레이션이 적용된 로컬 DB와 백엔드를 실행합니다. 검색 화면은 `frontend/`의 Vite 프록시를 통해 같은 출처의 `/api`를 호출합니다. 사용자 테이블은 `migrations/20261218_create_users.sql` DDL로 준비하고, 상품 테이블과 시연 상품은 Alembic 마이그레이션으로 준비합니다.

```powershell
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
