# 라이브 상품명 검색

`GET /api/products/search`는 비회원도 호출할 수 있습니다. 상품명에 검색어가 포함된
상품을 ID 오름차순으로 반환합니다. 일반 방송 목록과 방송 유형 필터는 별도로 동작합니다.

| 쿼리 파라미터 | 설명 |
| --- | --- |
| `q` | 앞뒤 공백을 제거한 상품명 검색어, 1~80자 |
| `limit` | 한 번에 반환할 개수, 1~50개, 기본 20개 |
| `after_id` | 같은 검색어의 다음 페이지를 요청할 때 이전 응답의 `next_after_id` 전달 |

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
  "next_after_id": 3
}
```

결과가 없으면 `items`는 빈 배열입니다. 마지막 페이지의 `next_after_id`는 `null`입니다.
`product_key`와 `broadcast_key`는 현재 Vue 상세 목업과 맞춘 값입니다. 여러 방송에
나온 상품은 대표 방송 하나로 연결합니다.

## 로컬 실행

새 PowerShell에서 `backend/`로 이동한 뒤 실행합니다. `DATABASE_URL`은 현재 터미널에만
설정되며, 예시의 SQLite 파일에는 검색용 시연 상품 5개가 생성됩니다.

```powershell
python -m pip install -r requirements.txt
$dbPath = (Join-Path $env:TEMP 'enshora-live-search.db').Replace('\', '/')
$env:DATABASE_URL = "sqlite:///$dbPath"
python -m alembic upgrade head
python -m uvicorn app.main:app --port 8000
```

다른 PowerShell에서 `frontend/`로 이동한 뒤 실행합니다.

```powershell
npm install
$env:VITE_API_BASE_URL = 'http://127.0.0.1:8000/api'
npm run dev -- --port 5173 --strictPort
```

[http://localhost:5173/shows](http://localhost:5173/shows)의 상품명 검색에
`버섯`을 입력합니다. 배포 시 기본 API 주소는 `/api`이고, 백엔드를 시작하기 전에
대상 DB에 Alembic 마이그레이션을 적용해야 합니다.

## 부하 개선 지점

이 구현은 상품명에 `LIKE '%검색어%'`를 적용합니다. 검색어를 쿼리 파라미터로
바인딩하며, `%`, `_`, `!`는 글자 그대로 처리합니다. ID 커서와 조회 개수 제한으로
응답 크기를 제한하고 페이지 전환마다 전체 건수 집계를 피합니다.

앞에 와일드카드가 있어 일반 상품명 B-tree 인덱스만으로 부분 일치 검색을
효율화하기 어렵습니다. 트래픽이 늘면 먼저 DB 실행 계획, 검색 P95/P99 지연,
처리량과 CPU·스캔 행 수를 측정합니다. 검색 결과 및 페이지 계약을 유지하면서
`ProductRepository.search_by_name`에서 검색 구현을 교체할 수 있습니다.
