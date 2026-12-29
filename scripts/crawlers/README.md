# 라이브 상품 크롤러 (`scripts/crawlers`)

`backend/`와 완전히 독립된 단독 실행 크롤러 패키지입니다. 별도 VM에서도 `scripts/crawlers/`만 복사해 자체 가상환경과 `.env`로 실행할 수 있습니다.

## 설치 및 환경변수

```bash
python -m pip install -r scripts/crawlers/requirements.txt
cp scripts/crawlers/.env.example scripts/crawlers/.env
```

- `USER_API_BASE_URL`과 `LIVE_API_BASE_URL`을 내부 HAProxy의 HTTPS 주소(포트 `8443`)로 설정합니다. 일반 적재·이미지 갱신은 서비스 DB 계정 없이 실행합니다.
- `CRAWLER_JOURNAL_PATH`는 미완료 적재를 담는 크롤러 VM의 로컬 작업 파일입니다. 재시작 후에도 같은 경로를 사용하고 수집처마다 한 작업만 실행합니다.
- `--copies`에는 운영과 분리된 SQLite 또는 이름이 `_test`로 끝나는 DB의 `CRAWLER_TEST_DB_URL`을 사용합니다.
- 브라우저 기반 수집에는 Chrome/Playwright 환경이 필요합니다.

## 실행

저장소 루트(또는 `scripts/crawlers/` 상위 디렉터리)에서 실행합니다.

```bash
python -m scripts.crawlers.import_kurly --dry-run
python -m scripts.crawlers.import_cjthemarket --dry-run
python -m scripts.crawlers.import_oasis --dry-run
```

실제 적재는 `--dry-run`을 빼고 실행합니다.

방송별 최대 1000개를 작업 파일에 먼저 기록합니다. User API가 `enshora_user.products`에 상품을 저장한 뒤 Live API가 방송 ID와 상품 ID로 `enshora_live.broadcast_products`에 연결합니다. 채널 입력 없이 적재할 수 있으며, 수집 이미지가 없으면 기존 상품 이미지 또는 Live 방송 썸네일을 사용합니다.

두 API가 모두 성공한 배치를 완료로 기록합니다. 다음 실행은 미완료 배치부터 처리합니다. 이전 버전의 작업 파일도 재사용하며, 상품 저장 응답까지 기록했다면 같은 상품 ID로 Live 연결만 다시 요청합니다.

## 이미지만 갱신 (`--images-only`)

이미 저장된 상품의 이미지 주소만 갱신하려면 `--images-only`를 사용합니다. User 상품 API와 Live 연결 API로 대상을 확인합니다. `--dry-run`은 API를 읽어 갱신 대상 수를 보여줍니다. 오아시스는 상품번호로 주소를 만들며, 다른 수집처에서는 `--pages`를 저장된 상품 수보다 넉넉하게 지정합니다.

```bash
python -m scripts.crawlers.import_oasis --images-only --dry-run
python -m scripts.crawlers.import_cjthemarket --images-only --pages 7 --dry-run
python -m scripts.crawlers.import_kurly --images-only --pages 45 --dry-run
```

## 운영 전환

스케줄러를 중지하고 실행 중인 크롤러 작업을 종료합니다. `haproxy -c -f /etc/haproxy/haproxy.cfg`로 설정을 검사하고 내부 `8443` 접근을 크롤러 VM으로, User·Live 직접 포트 접근을 게이트웨이로 제한합니다. 두 API에서 `CRAWLER_API_ENABLED=true`를 설정한 뒤 내부 경로 접근·공개 경로 차단·CDC 반영을 확인하고 스케줄러를 재개합니다.

채널 제거 버전으로 전환할 때는 상품 채널 컬럼의 NULL 허용과 Live·Admin 워커 호환성을 먼저 확인하고, 크롤러 실행 재개 전에 User·Live 내부 API와 크롤러 버전을 함께 맞춥니다.

복구할 때는 스케줄러를 다시 멈추고 분리 DB와 호환되는 API 버전 및 미완료 작업 파일을 사용합니다.
