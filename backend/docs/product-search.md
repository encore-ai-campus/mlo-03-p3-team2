# 라이브 상품 목록과 상품명 검색

4개 서비스 DB 전체 구성과 방송 조회본 이벤트 경로는
[API별 DB 연결 안내](service-db-routing.md)를 참고합니다. 기존 단일 DB 개발 환경은
`PRODUCT_DB_LAYOUT=legacy` 설정으로 실행합니다.

프론트 메인과 검색 화면은 기존 `live_products` 테이블을 조회합니다. 상품 데이터는 API 응답에서 가져옵니다. 상품 사진은 `image_url` 주소로 표시하고, 주소가 없거나 불러오지 못하면 연회색 배경 가운데에 Enshora 글자를 표시합니다.

`backend/`에서 `python -m user`로 회원·상품·검색 앱을 8000번 포트에 실행합니다.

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

## 상품 상세 — `GET /api/products/{product_id}`

상품 ID로 `live_products`와 연결된 방송 정보를 함께 조회합니다. `PRODUCT_DB_LAYOUT=split`이면
같은 `enshora_user` 안의 `broadcast_catalog`를, `legacy`이면 원본 `live_broadcasts`를 조회합니다.
등록된 상품이 없으면 `404 PRODUCT_NOT_FOUND`를 반환합니다. 응답에는 상품 키, 방송 ID·키·제목, 상품명,
가격, 설명, 이미지 URL, 생성·수정 시각이 포함됩니다. 재고와 결제 정보는 이 응답에 없습니다.
응답의 `related_products`에는 같은 방송의 다른 상품을 ID 순으로 최대 4개 제공합니다.
각 항목은 `id`, `name`, `price`, `image_url`을 담으며 해당 상품이 없으면 빈 배열입니다.

```json
{
  "id": 3,
  "product_key": "pastaKit",
  "broadcast_id": 1,
  "broadcast_key": "pasta",
  "broadcast_title": "오늘의 파스타 라이브",
  "name": "버섯 크림 파스타 밀키트",
  "price": 12900,
  "description": "상품 설명",
  "image_url": null,
  "created_at": "2026-12-22T09:00:00",
  "updated_at": "2026-12-22T09:00:00",
  "related_products": []
}
```

```json
{
  "items": [
    {
      "id": 3,
      "product_key": "pastaKit",
      "broadcast_key": "pasta",
      "name": "버섯 크림 파스타 밀키트",
      "price": 12900,
      "image_url": "https://example.com/pasta.jpg"
    }
  ],
  "next_after_id": null
}
```

## 상품 등록·수정

상품 등록·수정 API와 Kafka 이벤트 형식은 [상품 이벤트 문서](product-events.md)를 참고합니다.

## 방송 제목 검색

메인 화면의 검색창은 상품 검색과 함께 `GET /api/live/broadcasts/search`도 호출합니다.
방송 검색은 동일한 `q`, `limit`, `after_id`를 사용하며 커서는 상품 검색과 별개입니다.
원래 방송 제목, 영상 제목, 또는 방송에 연결된 상품명에 검색어가 포함되면 영상 ID
순서로 반환합니다. 상품은 `live_products.broadcast_id`로 방송에 연결합니다.
`playback_type`이 `live` 또는 `replay`인 영상만 검색합니다.
각 결과에는 `id`, `broadcast_key`, `broadcast_title`, `video_title`, `playback_type`이 있습니다.

분리 DB에서 방송 검색은 user DB 안의 `broadcast_catalog`와 `video_search_items`를 읽습니다.
기존 데이터는 `docs/DB/002_migrate_legacy_enshora.sql`로 초기 적재하고, 새 방송은 Kafka 이벤트로
조회본에 반영합니다. 이전 단일 DB 스키마 예시는 아래에 참고로 둡니다.

### 기존 단일 DB 테이블 정의 참고

다음 SQL은 기존 단일 `enshora` DB 구조를 읽기 위한 참고입니다. 네 서비스 DB의 생성과
초기 데이터 이관에는 [서비스 DB SQL](../../docs/DB/README.md)을 사용합니다.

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

## 기존 단일 DB 개발 환경 확인

아래 명령은 `PRODUCT_DB_LAYOUT=legacy`인 기존 단일 DB 개발 환경용입니다. 네 DB로 나눈 환경에서는
Alembic을 실행하지 말고 [서비스 DB 연결 안내](service-db-routing.md)를 따릅니다. 검색 화면은
`frontend/`의 Vite 프록시를 통해 같은 출처의 `/api`를 호출합니다.

```powershell
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

다른 PowerShell에서 `frontend/`로 이동한 뒤 실행합니다.

```powershell
npm install
npm run dev -- --port 5173 --strictPort
```

[http://localhost:5173/search?q=버섯](http://localhost:5173/search?q=%EB%B2%84%EC%84%AF)에서
상품과 방송 검색 결과를 확인합니다.

## MariaDB와 Elasticsearch 검색 비교

| API | 상품명 검색 방식 | 정렬 |
| --- | --- | --- |
| `GET /api/search/mariadb` | 공백으로 나눈 모든 검색어가 `live_products.name`에 포함되는지 `LIKE`로 확인 | 상품 ID 오름차순 |
| `GET /api/search/es` | 상품명 필드에 `match`의 `and` 연산자 적용 | 관련도순 |

두 API는 `q`(1~80자)와 `size`(1~50개, 기본 20개)를 받습니다. 예를 들어
`/api/search/mariadb?q=버섯%20파스타&size=10`에서 경로 끝을 `es`로 바꾸면 같은
조건으로 Elasticsearch를 조회할 수 있습니다. 응답에는 `database`, `search_type`,
`keyword`, `elapsed_ms`, `count`, `results`가 들어갑니다. `elapsed_ms`는 백엔드에서
저장소 연결과 검색 결과 변환까지 걸린 시간이며, `count`는 이번 요청에서 반환한 상품 수입니다.
`results`에는 `id`, `name`, `price`가 들어갑니다. 상품 키와 방송 키는
`product_key`, `broadcast_key`에, 방송 정보는 `broadcast_id`, `broadcast_title`에
반환합니다. 조회한 저장소에 없는 선택 항목은 `null`입니다.

MariaDB는 기존 `backend/.env`의 `enshora` 연결 설정을 사용합니다. Elasticsearch는
같은 파일에 `ELASTICSEARCH_URL`, `ELASTICSEARCH_USER`, `ELASTICSEARCH_PASSWORD`를
설정합니다. `ELASTICSEARCH_URL`에는 인증서의 호스트명 또는 IP와 일치하는 HTTPS 주소를 사용합니다.
서버의 CA 파일 경로를 `ELASTICSEARCH_CA_CERT`에 지정합니다.

Elasticsearch는 미리 색인된 상품을 조회합니다. 기본 인덱스는 `enshora_products`,
기본 검색 필드는 `korean_nori` 분석기가 적용된 `product_name`이며, 각각
`ELASTICSEARCH_PRODUCT_INDEX`와 `ELASTICSEARCH_PRODUCT_NAME_FIELD`로 지정할 수 있습니다.
상품명 필드는 분석 가능한 `text` 유형이어야 합니다. `enshora_products`의
`product_id`를 응답의 `id`로 반환하고, 상품명과 가격은 `product_name`, `price`에서
읽습니다. 다른 인덱스에서는 `product_id`가 없으면 `id`, 그 필드도 없으면 숫자 형식의
Elasticsearch 문서 ID를 사용합니다. 연결 설정이 없거나 인덱스가 조회되지 않으면
해당 API는 `503`과 공통 오류 응답을 반환합니다.

## 부하 개선 지점

MariaDB 검색은 상품명에 `LIKE '%검색어%'`를 적용합니다. 검색어를 쿼리 파라미터로
바인딩하며, `%`, `_`, `!`는 글자 그대로 처리합니다. `/api/products/search`는
ID 커서로 상품을 나눠 반환하고, `total_count`를 위해 전체 일치 건수를 집계합니다.
`/api/search/mariadb`의 `count`는 반환된 상품만 셉니다.

앞에 와일드카드가 있어 일반 상품명 B-tree 인덱스만으로 부분 일치 검색을
효율화하기 어렵습니다. 트래픽이 늘면 먼저 DB 실행 계획, 검색 P95/P99 지연,
처리량과 CPU·스캔 행 수를 측정합니다. 검색 결과 및 페이지 계약을 유지하면서
`ProductRepository.search_by_name`에서 검색 구현을 교체할 수 있습니다.

## 검색 API 부하 테스트

같은 상품 데이터가 적재된 MariaDB와 Elasticsearch에 연결한 테스트용 FastAPI 서버를
준비합니다. 저장소 루트에서 Locust를 설치하고 아래 `$searchBenchmarkHost`를
해당 서버 주소로 바꾼 뒤, 두 명령을 차례로 실행합니다.

```powershell
python -m pip install locust
$searchBenchmarkHost = "http://127.0.0.1:8000"
$searchBenchmarkArgs = @(
    "-f", "tests/load/product_search.py", "--host", $searchBenchmarkHost,
    "--headless", "--users", "10", "--spawn-rate", "5", "--run-time", "30s",
    "--reset-stats"
)
python -m locust @searchBenchmarkArgs --search-engine mariadb --csv search-mariadb-u10
python -m locust @searchBenchmarkArgs --search-engine es --csv search-es-u10
```

가상 사용자는 동일한 8개 키워드를 순환하고, 요청마다 최대 20개 상품을 조회합니다.
`--reset-stats`는 목표 사용자 수에 도달하면 집계를 초기화합니다. 검색 결과가 0건이어도
정상 응답으로 집계합니다. 결과 CSV의 RPS, P95, P99, 실패율을 비교합니다.
동시 사용자 수를 늘려 반복할 때는 두 엔진에 같은 값을 적용하고 CSV 이름도 바꿉니다.
