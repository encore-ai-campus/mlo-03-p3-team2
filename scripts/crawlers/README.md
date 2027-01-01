# 상품 크롤러 (`scripts/crawlers`)

컬리·CJ더마켓·오아시스에서 상품을 수집해 Enshora 식품 카테고리로 분류합니다. 패키지를 별도 VM에서 독립 실행할 수 있습니다.

## 설치와 설정

```bash
python -m pip install -r scripts/crawlers/requirements.txt
cp scripts/crawlers/.env.example scripts/crawlers/.env
```

- `USER_API_BASE_URL`은 내부 HAProxy의 HTTPS 주소(포트 `8443`)입니다.
- `MINIO_ENDPOINT`에는 MinIO API 주소를 넣습니다. `MINIO_ACCESS_KEY`와 `MINIO_SECRET_KEY`는 `enshora-media` 버킷의 `products/crawler/`에 업로드할 수 있는 키를 사용합니다.
- `CRAWLER_JOURNAL_PATH`는 저장 응답을 확인하지 못한 상품 배치를 담습니다. 재실행 시 같은 파일을 사용하고 수집처마다 작업을 하나만 실행합니다.
- `--copies`는 `CRAWLER_TEST_DB_URL`에 지정한 SQLite 또는 이름이 `_test`로 끝나는 DB에서 실행합니다. 식품 카테고리와 상품 테이블을 먼저 준비합니다.
- 브라우저 기반 수집에는 Chrome/Playwright 환경이 필요합니다.

## 실행

저장소 루트에서 실행합니다.

```bash
python -m scripts.crawlers.import_kurly --dry-run
python -m scripts.crawlers.import_cjthemarket --dry-run
python -m scripts.crawlers.import_oasis --dry-run
```

실제 적재는 `--dry-run`을 빼고 실행합니다. 카테고리를 정할 수 없거나 이미지가 없는 상품은 건너뜁니다. 수집한 이미지는 `enshora-media/products/crawler/`에 올리고, User API로 상품을 저장할 때 `/media/products/crawler/파일명`을 보냅니다. 같은 수집처·상품번호는 기존 상품 ID와 운영자가 설정한 카테고리를 유지합니다. 방송에 상품을 올릴 때는 관리자 화면에서 연결합니다.

`--images-only`는 기존 수집 상품의 이미지만 갱신합니다. 컬리·CJ더마켓은 목록을 다시 읽고, 오아시스는 상품번호로 원본 주소를 만듭니다. `--images-only --dry-run`은 User API로 대상만 조회합니다.

## 로컬 초기 적재

세 크롤러 모두 `--local`로 적재 후보를 확인합니다. `--local --apply`는 `CRAWLER_INITIAL_DB_URL`의 `enshora_user`에 Raw SQL로 신규 상품을 저장합니다. 운영에서 실행하기 전에 해당 DB와 MinIO 접근 권한을 확인합니다.

목록에 정가와 일반 할인율이 함께 표시되면 `list_price`와 `discount_rate`에 저장합니다. 할인율이 표시되지 않거나 정가를 확인할 수 없으면 판매가와 할인율 `0`을 저장합니다. `--local` 미리보기에서 두 값을 확인할 수 있습니다.

```powershell
python -m scripts.crawlers.import_cjthemarket --category 0048 --start-page 2 --pages 1 --local --limit 5 --stock-qty 10
```

`--start-page`의 기본값은 `1`이고 `--pages`는 시작 페이지부터 읽을 최대 페이지 수입니다. `--limit`은 신규 등록 상한, `--stock-qty`는 신규 상품당 초기 재고입니다. 초기 재고의 기본값은 `0`입니다. 기존 상품은 건너뜁니다. `--apply`를 추가할 때만 이미지를 업로드하고 DB에 저장합니다. `--dry-run`을 함께 지정하면 쓰기 없이 확인합니다. [078 초기 적재 계획](../../docs/changes/078-crawler-initial-load/PLAN.md)

## 운영 전환

[074 계획](../../docs/changes/074-crawler-food-categories/PLAN.md)에 따라 스케줄러를 중지하고 구버전 배치를 처리합니다. 기존 상품 키와 새 키로 수집할 상품을 대조한 뒤 User 내부 API와 새 크롤러를 같은 전환에서 적용합니다. 수집처 이미지 이용 조건과 MinIO 권한을 확인한 뒤 재개합니다.
