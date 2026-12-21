# 라이브 상품 크롤러

저장소 루트에서 백엔드 가상환경과 Chrome을 사용합니다.

```powershell
.\.venv\Scripts\python.exe -m crawlers.import_kurly --dry-run
.\.venv\Scripts\python.exe -m crawlers.import_cjthemarket --dry-run
.\.venv\Scripts\python.exe -m crawlers.import_oasis --dry-run
```

실제 적재는 `--dry-run`을 빼고 실행합니다. DB 설정과 `LIVE_PRODUCT_IMAGE_DIR`은
`backend/.env` 또는 환경변수에서 읽습니다. 이미지 폴더는 절대 경로로 지정합니다.

[컬리 적재 옵션](../backend/docs/live-kurly-import.md)
