# MSA 전환 에이전트 실행 가이드 (`video` 1호 검증 기준)

> **대상**: `005-msa-live-service`(이세훈), `006-msa-admin-service`(이자연), `007-msa-user-service`(전희정)를 구현하는 사람과 AI 에이전트
> **기준 완료 사례**: `backend/video/` (PR #140 · PR #141 · [004-msa-video-service/REVIEW.md](004-msa-video-service/REVIEW.md))

---

## 0. 반드시 지킬 공통 원칙

1. **전환 순서**: `004(video, 완료)` → **`005(live)` · `006(admin)` 선행 완료** → **`007(user)` 최종 마무리**.
2. **원본 무변경**: `005`·`006` 작업 동안 `backend/user/`, 기존 `enshora` DB, `infra/jenkins/backend/Jenkinsfile`, `enshora-mariadb-source` 커넥터는 절대 수정하지 않는다.
3. **완전 독립성**: 서비스 간 Python `import` 금지(`from user...` 금지). 각 서비스가 독립 `config.py`, `db.py`, `errors.py`, `requirements.txt`, `.env`를 가진다.
4. **보안**: 실제 `.env`·비밀번호는 절대 커밋하지 않는다(`.gitignore` 확인). `R3`/`R4` 변경은 반드시 작업자 승인 후 진행한다.

---

## 1. 4단계 표준 실행 절차

### Step 1. Phase 1 — API 선분리 (공유 DB `enshora` 유지)
- **기준 템플릿**: `backend/video/` 구조를 그대로 복사해 서비스명·포트·도메인만 교체한다.
  - `application.py`, `main.py`, `config.py`, `db.py`, `errors.py`, `<domain>/{router,repository,schemas}.py`, `tests/`
- **필수 헬스 엔드포인트**: `/health`, `/api/health` 외에 **`GET /api/<service>/health`** 를 반드시 추가한다(HAProxy 경유 Blue/Green 활성 색상 조회용).
- **필수 검증 (`backend/`)**:
  ```powershell
  python -m ruff format --check user admin video live
  python -m ruff check user admin video live
  python -m pytest <service>/tests -q
  python -m pytest user/tests -q
  ```

### Step 2. Phase 2 — 논리 DB 분리 + Eventual Consistency (Kafka)
- **본인 DB만 생성 (`db-01`, `192.168.0.169`)**: 다른 팀원 DB를 미리 만들지 말고 본인 논리 DB(`enshora_<service>`)만 생성 후 `team@%` 권한을 부여한다.
- **스키마 (`backend/<service>/sql/001_schema.sql`)**:
  - 타 서비스 테이블에 **크로스 DB FK를 걸지 않는다**(논리 ID 컬럼만 저장).
  - 타 서비스 데이터는 로컬 조회본(`*_catalog`)에 Kafka로 동기화한다.
- **Kafka 멱등 동기화 (`backend/video/sync/broadcast_catalog.py` 참고)**:
  - `enable_auto_commit=False`, **DB `COMMIT` 성공 후에만 Kafka Offset `COMMIT`**.
  - `(source_partition, source_offset)` 비교로 중복·역전 이벤트 무시, `op == "d"` 및 Tombstone(`None`) 수신 시 `is_deleted = 1` + 오프셋 갱신.
  - 로컬 `.env`에 `KAFKA_BOOTSTRAP_SERVERS=192.168.0.180:9092`를 반드시 넣는다(미지정 시 `localhost:9092` 폴백 주의).
- **Debezium CDC 추가 (`kafka-01`, `192.168.0.180:8083`)**:
  - 기존 `enshora-mariadb-source`를 건드리지 말고 **전용 커넥터**(`enshora-<service>-mariadb-source`, 고유 `database.server.id`, `key.enforce.uniqueness=false`, `ByLogicalTableRouter`)를 별도 등록한다. (`admin` 통계 테이블·`users`·`carts`는 CDC 제외)

### Step 3. CI/CD · HAProxy 설정 (저장소 코드)
- **Jenkinsfile (`infra/jenkins/<service>/Jenkinsfile`)**:
  - `infra/jenkins/video/Jenkinsfile`을 복사해 `SERVICE_DIR`, `APP_ROOT`, `SERVICE_NAME`, `BACKEND_ENV_CRED`, `REQUIRED_ENV_KEYS`, `LOCAL_HEALTH_URL`, 스모크 URL, 라벨 정규식(`(live|admin)`)만 바꾼다.
  - `Select Target`에서 활성 슬롯 응답이 없으면 최초/복구 배포로 간주해 `blue`를 선택하도록 유지한다.
- **HAProxy (`infra/haproxy/haproxy.cfg`)**:
  - 기존 `is_api` 라우팅 **위에** `is_<service>` ACL과 `/etc/haproxy/deploy-maps/<service>.map` 규칙을 배치한다.
  - **`live` 주의**: `GET /api/live/broadcasts/search`는 현재 `user`가 처리 중이므로 `live` 검색 API 검증 전까지 `!legacy_search` 예외로 보호한다.
- **이미 준비된 공용 파일**:
  - `.github/workflows/merge-labels.yml`은 `backend`, `frontend`, `video`, `live`, `admin` 라벨을 모두 지원한다.
  - `infra/jenkins/switch.sh`는 `backend|frontend|video|admin`을 지원한다(`live`는 `.164` 단독 서버 배포 구조에 맞춰 별도 확인).

### Step 4. 실서버 1회 준비 · Jenkins 등록 · E2E 확인
1. **GitHub**: 저장소에 `<service>` 라벨 생성 후 해당 라벨을 붙여 PR 머지(`jenkins/merge/<PR>/<service>` 태그 자동 생성).
2. **배포 서버 (`fastapi-01` `.167` · `fastapi-02` `.168`, `live`는 `.164`)**:
   - `/srv/fastapi-<service>/releases` 생성 + `/etc/systemd/system/enshora-<service>.service` 등록·`enable`.
   - UFW 활성 시 `192.168.0.164`에서 서비스 포트 인바운드 허용.
3. **HAProxy (`haproxy-01`, `.164`)**:
   - `backend.map`의 권한·소유권(`root:haproxy-deploy`, `664`)을 그대로 복사해 `/etc/haproxy/deploy-maps/<service>.map` 생성(`active blue`).
   - `haproxy.cfg` 반영 전 반드시 `haproxy -c -f /etc/haproxy/haproxy.cfg` 통과 후 `systemctl reload haproxy`.
4. **Jenkins (`http://192.168.0.251:8080/job/mlo-02/`)**:
   - `Credentials` → `Secret file`로 `enshora-<service>-env` 등록.
   - `New Item` → `Duplicate an existing item`으로 `backend`(또는 `video`) 복제 후 Script Path만 `infra/jenkins/<service>/Jenkinsfile`로 변경 → 첫 빌드 실행.
5. **최종 확인**: `https://enshora.kro.kr/api/<service>/health` + 신규 API 200 응답 및 기존 `https://enshora.kro.kr/api/health` 무영향 확인 후 `REVIEW.md` 작성.

---

## 2. 실전에서 겪은 함정 체크리스트 (에이전트 필수 확인)

- **Jenkins `environment {}` 자기 참조 금지**: 같은 블록의 `PUBLIC_HOST`를 `${env.PUBLIC_HOST}`로 참조하면 `null`이 될 수 있으므로 `sh` 내부에서 `"https://$PUBLIC_HOST/api/<service>/health"`로 확장한다.
- **SSH `sudo -S` + heredoc 동시 파이프 금지**: `echo pass | sudo -S bash <<'EOF'`는 stdin이 충돌해 비밀번호 실패가 난다. `/tmp/script.sh`로 먼저 쓴 뒤 `echo pass | sudo -S bash /tmp/script.sh && rm -f /tmp/script.sh`로 실행한다.
- **줄바꿈(LF)**: `switch.sh`·원격 `bash -s` 파이프 스크립트는 반드시 LF(`\n`)로 전송한다.
- **복합 라벨 주의**: 기존 `backend/Jenkinsfile`은 `backend`·`backend-frontend` 태그만 감지하므로, `backend`와 신규 서비스를 함께 배포해야 할 때는 PR을 분리해 라벨을 각각 붙인다.
