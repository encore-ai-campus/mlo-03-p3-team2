# 라이브 상품 크롤러

저장소 루트에서 백엔드 가상환경과 Chrome을 사용합니다.

```powershell
.\.venv\Scripts\python.exe -m scripts.crawlers.import_kurly --dry-run
.\.venv\Scripts\python.exe -m scripts.crawlers.import_cjthemarket --dry-run
.\.venv\Scripts\python.exe -m scripts.crawlers.import_oasis --dry-run
```

실제 적재는 `--dry-run`을 빼고 실행합니다. DB 설정은 `backend/user/.env` 또는 환경변수에서 읽습니다(`user.config.Settings` 기준).

상품마다 쇼핑몰의 대표 이미지 주소 1개를 `products.image_url`에 저장하고 `broadcast_products`에 방송 연결을 기록합니다. 이미지 파일은 내려받지 않으며, 주소를 찾지 못한 상품은 연결된 방송의 `broadcasts.thumbnail_url`(없으면 `NULL`)을 사용합니다. 재실행 시 기존 이미지는 보존됩니다.

이미 저장된 상품의 이미지 주소만 갱신하려면 `--images-only`를 사용합니다. 상품명과 가격은
바꾸지 않고 새 상품도 추가하지 않으며, 카테고리마다 따로 저장합니다. `--dry-run`을 함께 쓰면
DB를 읽기만 하고 갱신할 개수를 보여줍니다. 오아시스는 상품번호로 주소를 만들어 목록을 읽지 않습니다.
상품 목록은 신상품 추가로 밀릴 수 있으므로 `--pages`를 저장된 상품 수보다 넉넉하게 지정합니다.

```powershell
.\.venv\Scripts\python.exe -m scripts.crawlers.import_oasis --images-only --dry-run
.\.venv\Scripts\python.exe -m scripts.crawlers.import_cjthemarket --images-only --pages 7 --dry-run
.\.venv\Scripts\python.exe -m scripts.crawlers.import_kurly --images-only --pages 45 --dry-run
```
