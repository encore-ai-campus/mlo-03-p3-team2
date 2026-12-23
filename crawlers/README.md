# 라이브 상품 크롤러

저장소 루트에서 백엔드 가상환경과 Chrome을 사용합니다.

```powershell
.\.venv\Scripts\python.exe -m crawlers.import_kurly --dry-run
.\.venv\Scripts\python.exe -m crawlers.import_cjthemarket --dry-run
.\.venv\Scripts\python.exe -m crawlers.import_oasis --dry-run
```

실제 적재는 `--dry-run`을 빼고 실행합니다. DB 설정과 `LIVE_PRODUCT_IMAGE_DIR`은
`backend/.env` 또는 환경변수에서 읽습니다. 이미지 폴더는 절대 경로로 지정합니다.

상품마다 쇼핑몰의 대표 이미지 주소 1개를 `image_url`에 저장합니다. 이미지 파일은 내려받지 않으며,
주소를 찾지 못한 상품은 이미지 폴더의 방송 공용 이미지를 사용합니다.

이미 저장된 상품의 이미지 주소만 갱신하려면 `--images-only`를 사용합니다. 상품명과 가격은
바꾸지 않고 새 상품도 추가하지 않으며, 카테고리마다 따로 저장합니다. `--dry-run`을 함께 쓰면
DB를 읽기만 하고 갱신할 개수를 보여줍니다. 오아시스는 상품번호로 주소를 만들어 목록을 읽지 않습니다.
상품 목록은 신상품 추가로 밀릴 수 있으므로 `--pages`를 저장된 상품 수보다 넉넉하게 지정합니다.

```powershell
.\.venv\Scripts\python.exe -m crawlers.import_oasis --images-only --dry-run
.\.venv\Scripts\python.exe -m crawlers.import_cjthemarket --images-only --pages 7 --dry-run
.\.venv\Scripts\python.exe -m crawlers.import_kurly --images-only --pages 45 --dry-run
```

[컬리 적재 옵션](../backend/docs/live-kurly-import.md)
