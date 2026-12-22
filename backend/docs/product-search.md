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

## 로컬 확인

`backend/`에서 Alembic 마이그레이션이 적용된 로컬 DB와 백엔드를 실행합니다. 검색 화면은 `frontend/`의 Vite 프록시를 통해 같은 출처의 `/api`를 호출합니다. 사용자 테이블은 `migrations/20261218_create_users.sql` DDL로 준비하고, 상품 테이블과 시연 상품은 Alembic 마이그레이션으로 준비합니다.

```powershell
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
