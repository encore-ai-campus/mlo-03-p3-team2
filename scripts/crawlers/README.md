# 라이브 상품 크롤러 (`scripts/crawlers`)

`backend/`와 완전히 독립된 단독 실행 크롤러 패키지입니다. 별도 VM에서도 `scripts/crawlers/`만 복사해 자체 가상환경과 `.env`로 실행할 수 있습니다.

## 설치 및 환경변수

```bash
python -m pip install -r scripts/crawlers/requirements.txt
cp scripts/crawlers/.env.example scripts/crawlers/.env
```

- DB 접속 정보(`DB_URL` 또는 `DB_HOST`·`DB_PORT`·`DB_NAME`·`DB_USER`·`DB_PASSWORD`)는 `scripts/crawlers/.env` 또는 환경변수에서 읽습니다(`scripts/crawlers/.env`는 `.gitignore`로 제외됨).
- 브라우저 기반 수집에는 Chrome/Playwright 환경이 필요합니다.

## 실행

저장소 루트(또는 `scripts/crawlers/` 상위 디렉터리)에서 실행합니다.

```bash
python -m scripts.crawlers.import_kurly --dry-run
python -m scripts.crawlers.import_cjthemarket --dry-run
python -m scripts.crawlers.import_oasis --dry-run
```

실제 적재는 `--dry-run`을 빼고 실행합니다.

상품마다 쇼핑몰의 대표 이미지 주소 1개를 `products.image_url`에 저장하고 `broadcast_products`에 방송 연결을 기록합니다. 이미지 파일은 내려받지 않으며, 주소를 찾지 못한 상품은 연결된 방송의 `broadcasts.thumbnail_url`(없으면 `NULL`)을 사용합니다. 재실행 시 기존 이미지는 보존됩니다.

## 이미지만 갱신 (`--images-only`)

이미 저장된 상품의 이미지 주소만 갱신하려면 `--images-only`를 사용합니다. 상품명과 가격은 바꾸지 않고 새 상품도 추가하지 않으며, 카테고리마다 따로 저장합니다. `--dry-run`을 함께 쓰면 DB를 읽기만 하고 갱신할 개수를 보여줍니다. 오아시스는 상품번호로 주소를 만들어 목록을 읽지 않습니다. 상품 목록은 신상품 추가로 밀릴 수 있으므로 `--pages`를 저장된 상품 수보다 넉넉하게 지정합니다.

```bash
python -m scripts.crawlers.import_oasis --images-only --dry-run
python -m scripts.crawlers.import_cjthemarket --images-only --pages 7 --dry-run
python -m scripts.crawlers.import_kurly --images-only --pages 45 --dry-run
```
