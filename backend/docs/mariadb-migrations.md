# MariaDB 스키마 적용 절차

명령은 `backend/`에서 실행합니다. 적용 전에 DB 백업을 확보하고 기존
`users` 정의를 [users 기준 리비전](../migrations/versions/20261219_users_baseline.py)과 대조합니다.

## 수동 SQL로 users를 이미 만든 DB

`SHOW CREATE TABLE users`에서 특히 `id`가 부호 있는 BIGINT이고, 로그인 ID와
이메일에 각각 고유 제약이 있으며, 계정 기본값과 타임스탬프 정의가 기준 SQL과
일치하는지 확인합니다. `alembic current`로 적용 상태를 확인합니다.

현재 DB에 users만 있고 이력이 없으며 스키마가 일치할 때 다음 순서로 실행합니다.

```powershell
python -m alembic stamp 20261219_users_baseline
python -m alembic upgrade head
```

`stamp`는 users 테이블과 회원 행을 수정하지 않고 이력만 등록합니다.
`upgrade head`는 미적용 상품 리비전을 실행한 후 확장을 적용합니다.
이미 기존 상품 리비전이 기록된 DB에서도 users가 기준과 일치한다면 같은
`stamp`로 회원 기준 리비전을 추가합니다. 상품 리비전이 기록돼 있고 상품
테이블이 없으면 실제 상태와 이력이 일치하도록 먼저 원인을 확인합니다.

## 빈 DB

```powershell
python -m alembic upgrade head
```

두 기준 리비전이 회원 및 시연 상품 테이블을 생성합니다. 확장 리비전은
기존 상품의 방송 키를 방송 행에 연결합니다. 방송 제목은 기존 키를 임시로
사용하므로 실제 방송 정보를 등록할 때 갱신합니다.

## 확장만 되돌리기

현재 리비전이 `20261219_enshora_schema`인 상태에서 다음 명령을 실행합니다.

```powershell
python -m alembic downgrade 20261218_live_products
```

확장 테이블 및 확장 상품 컬럼의 데이터가 제거됩니다. users와 기존
live_products 컬럼 및 행은 보존되고, 두 기준 리비전이 남습니다.
MariaDB DDL은 중간 실패 시 일부 변경이 남을 수 있습니다. 오류가 발생하면
재실행 전에 실제 테이블과 Alembic 이력을 확인합니다.
