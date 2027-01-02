# Enshora

> 실시간 라이브 쇼핑과 5초 이내 갱신을 목표로 하는 관리자 분석 대시보드를 제공하는 라이브 커머스 플랫폼

이용자·관리자 웹과 4개 독립 백엔드(`user`·`admin`·`video`·`live`)를 운영 환경에 배포해 개발·검증 중입니다(정식 개시 전).

---

## 주요 기능

### 이용자 (`enshora.kro.kr`)
- **시청·소통**: 라이브(`/live`, MediaMTX WebRTC), 숏클립(`/shorts`), 다시보기(`/replays`), 실시간 채팅·좋아요
- **탐색·구매**: 카테고리 탐색, 상품·방송 검색, 장바구니·주문 내역(`/orders`), 테스트 결제·취소·환불

### 관리자 (`admin.enshora.kro.kr`)
- **실시간 지표**: Kafka CDC 기반 상품·방송·채팅·좋아요·주문·매출 투영 대시보드(목표 지연 5초 이내)
- **운영 콘솔**: 방송 생성·스튜디오 송출(WHIP)·채팅 공지, 숏클립·다시보기 조회, 상품 등록·방송 연결·대표 상품 지정
- **분석·관제**: Hadoop/YARN/Spark 현황(`/pipeline`), 종료 방송 집계(`/analytics`), ML·감성 분석(`/ml`), 패시브 IDS 보안 관제(`/security`)

---

## 시스템 아키텍처

![시스템 아키텍처](docs/images/architecture.svg)

위 그림은 목표 아키텍처이며, 현재 `main` 구현 범위와 실배포 구성은 [SPEC.md](SPEC.md) · [실배포 구성도](docs/images/system-architecture.png)에서 확인합니다.

| 계층 | 구성 요약 |
| --- | --- |
| **웹 · 라우팅** | HAProxy(HTTPS) → Nginx Blue/Green(Vue 3) + 4개 FastAPI 서비스(`/api/admin`, `/api/video`, `/api/live`, 나머지 공개 API=`user`) |
| **서비스 DB** | 4개 전용 MariaDB 논리 DB(`enshora_user`·`enshora_admin`·`enshora_video`·`enshora_live`, 목표: 서비스별 독립 DB VM) |
| **CDC · 검색 · 상세** | Debezium(`user`·`video`·`live` binlog, `admin` 제외) → Kafka → MongoDB(상품 상세)·Elasticsearch(검색)·서비스별 조회본·관리자 실시간 대시보드 |
| **데이터 레이크** | Spark Streaming(YARN) → HDFS Bronze → PySpark Batch(Silver·Gold) → `enshora_admin` 통계 테이블(Hive Metastore 등록은 목표) |
| **실시간 미디어** | MediaMTX WebRTC(WHIP 송출 / WHEP 시청) + 녹화 업로더 → MinIO(다시보기·쇼츠) |
| **CI/CD 배포** | 배포 라벨(`backend`·`frontend`·`admin`·`video`·`live`) PR 병합 시 Jenkins Blue/Green 배포 + HAProxy 전환(`live`는 단독 서버 롤백 배포, [기준](infra/jenkins/README.md)) |

### 기술 스택

| 구분 | 기술 |
| --- | --- |
| Frontend | Vue 3, Vue Router, Vite |
| Backend | Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy Core Raw SQL |
| 실시간 | Live REST · WebSocket(채팅·공지·좋아요·상품 알림), MediaMTX WebRTC(WHIP/WHEP) |
| DB · Search | MariaDB 10.11, MongoDB 8.0, Elasticsearch 9.6 |
| Data Pipeline | Debezium CDC, Kafka 4.4(KRaft), Spark Streaming/Batch, HDFS/YARN |
| Data Governance | 엔코아 DATAWARE™ META# ([6단계 완료 · 17단계 계획](docs/11-dataware-meta-sharp.md)) |
| Infra · 협업 | HAProxy, Nginx, Jenkins, Prometheus/Grafana, GitHub, Discord |

---

## 프로젝트 구조

```text
mlo-03-p3-team2/
├── backend/          # 서비스별 독립 FastAPI (user :8000, admin :8100, video :8200, live :8000)
├── frontend/         # Vue 3 + Vite SPA (디자인 기준: DESIGN.md)
├── infra/            # VM 부트스트랩 · HAProxy · Nginx · MediaMTX · Jenkins · 모니터링 · IDS
├── pipeline/         # Spark Bronze · Silver · Gold 잡 및 검증 스크립트
├── scripts/          # 크롤러(crawlers/), DB 초기화(db/), 쇼츠 수집(shorts/)
├── docs/             # 설계·운영 가이드, 변경 기록(changes/), Kafka 계약(kafka/), 근거(evidence/)
└── meetings/         # 데일리 회의록
```

## 기준 문서 지도

| 문서 | 역할 |
| --- | --- |
| [INTENT.md](INTENT.md) | 프로젝트 목적, 우선순위, 현재 범위 vs 제외 범위 |
| [SPEC.md](SPEC.md) | 현재 `main` 구현 vs 목표 아키텍처, 서비스·데이터·인증 계약 |
| [PLAN.md](PLAN.md) | 팀 역할 분담과 작업 절차 |
| [AGENTS.md](AGENTS.md) | 개발·SQL·검증·보안·Git 규칙(저장소 헌법) |
| [docs/README.md](docs/README.md) | 영역별 상세 문서 안내 및 읽는 순서 |

---

## 팀원 및 협업 규칙

| 이름 | GitHub | 역할 |
| --- | --- | --- |
| 조경호 | [naelonambul](https://github.com/naelonambul) | 총괄 · 인프라 · 쇼츠/다시보기 백엔드 |
| 전희정 | [gmlwjd0055](https://github.com/gmlwjd0055) | 서비스 백엔드 |
| 이세훈 | [hun117](https://github.com/hun117) | 라이브 백엔드 |
| 이자연 | [naturedevworks](https://github.com/naturedevworks) | 기획 · 프론트엔드 · 어드민 백엔드 |

- `main` 직접 커밋을 금지하고 `타입/kebab-case` 브랜치에서 PR로 병합합니다(예: `feat/broadcast-list-api`).
- 커밋 메시지는 `타입(범위): 한국어 설명` 형식을 따릅니다(예: `feat(broadcast): 홈 라이브 방송 목록 API 연동`).
- 상세 개발·검증 규칙은 [AGENTS.md](AGENTS.md), 회의록은 [meetings/](meetings/)에서 관리합니다.
