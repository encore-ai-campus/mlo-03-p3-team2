# 컬리 카테고리 상품 적재

저장소 루트에서 기존 백엔드 가상환경을 활성화하고 Playwright를 설치합니다.
수집 명령은 설치된 Google Chrome을 사용합니다.

```powershell
python -m pip install playwright==1.66.1
python -m crawlers.import_kurly --dry-run
```

기본 수집 범위는 16개 카테고리의 첫 페이지이며, 페이지당 최대 96개를 신제품순으로
조회합니다. 카테고리를 제한하려면
`--category 907`을 지정하고, 페이지를 더 읽으려면 `--pages 2`처럼 지정합니다.
16개 카테고리에서 2~4페이지만 읽으려면 아래 명령을 사용합니다.
`--pages 3`은 2페이지부터 총 3페이지를 뜻합니다.

```powershell
python -m crawlers.import_kurly --start-page 2 --pages 3 --continue-past-existing
```

`--continue-past-existing`을 사용하면 기존 상품을 건너뛰고 지정한 범위를 계속 읽습니다.
해당 범위에 상품이 없는 카테고리는 건너뜁니다.
유효한 판매가가 여러 개면 가장 낮은 금액을 사용합니다.
`3,290원~`처럼 표시된 가격도 시작가 3290원으로 후보에 포함합니다.
유효한 판매가가 없는 카드는 수집하지 않습니다.
표시 판매가는 수집 시점의 값이며, 쿠폰 적용 최종 결제금액은 조회하지 않습니다.

실제 적재 전에는 MariaDB에 16개 컬리 방송을 먼저 등록하고 방송 상품 확장 마이그레이션을
적용합니다. FastAPI와 적재 명령이 각각 이미지 폴더를 읽을 수 있도록 환경을 설정합니다.

```powershell
$env:LIVE_PRODUCT_IMAGE_DIR = 'C:\Users\Playdata\Desktop\image'
python -m crawlers.import_kurly
```

예를 들어 DB에서 찾은 방송 ID가 6이면 `06_912_mealkit_salad.png`와 같은 이름을 찾습니다.
앞번호가 6인 이미지가 한 장이어야 합니다. 상품의 `image_url`에는 컬리의 대표 이미지 주소 1개를
저장하고, 찾지 못한 상품만 방송 공용 이미지 `/api/products/images/6`을 사용합니다.
공용 이미지 URL은 FastAPI 기준 상대 경로입니다. FastAPI가 다른 컴퓨터에서
실행된다면 그 컴퓨터에서 읽을 수 있는 위치에 이미지를 두고 같은 환경변수를 설정합니다.

실제 적재에서는 카테고리마다 해당 방송에 이미 저장된 컬리 상품을 처음 만날 때까지
수집합니다. 그 시점까지 확인한 신규 상품만 저장 대상으로 삼고 다음 카테고리로
넘어갑니다. 기존 상품 뒤에 있는 미수집 상품은 이번 실행에 포함되지 않습니다.
이미 저장된 상품의 이름, 가격, 이미지를 갱신하려면 `--update-existing`을 추가합니다.
`--dry-run`은 DB에 연결하지 않아 요청한 페이지의 상품을 미리 보여줍니다.

수집이 끝나면 신규 상품을 SQL로 한 번에 저장합니다. 모르는 방송 키나 이미지 누락이
있으면 저장이 중단됩니다.
