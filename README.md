# Enshora

> 끊김 없는 라이브 쇼핑 경험을 제공하는 이용자 서비스와, 실시간 반응을 데이터로 읽는 관리자 대시보드를 위한 라이브 커머스 플랫폼 (`v2`)

<br>

## 프로젝트 목적

라이브 커머스는 방송을 보며 바로 구매하는 경험을 주지만, 방송이 끊기거나 상품 탐색이 불편하면 이용자가 이탈하고, 관리자는 방송 중 시청자 반응을 감으로만 판단하기 쉽습니다.
Enshora(`v2`)는 이용자와 관리자 각각에게 필요한 핵심 흐름에 집중합니다.

- **이용자** — 끊김 없는 라이브·숏클립·다시보기 시청, 실시간 채팅·좋아요, 상품 검색·상세 확인, 장바구니·주문까지 한 흐름으로 이용합니다.
- **관리자** — 라이브 중 시청자 증감, 채팅 반응, 상품 판매량을 최대 5초 이내 지연으로 파악해 방송과 판매 전략에 활용합니다.

> 프로젝트 의도와 우선순위는 [INTENT.md](INTENT.md), 현재 `v2` 구현과 목표 아키텍처 대조표는 [SPEC.md](SPEC.md), 팀 역할과 진행 중인 변경 기록은 [PLAN.md](PLAN.md)에서 관리합니다.

<br>

## 주요 기능

### 🙋 이용자

**🎥 라이브 쇼핑**

- 라이브·숏클립·다시보기 방송 목록, 카테고리·채널·팔로우, 상품·방송 검색
- 라이브 방송 화면: 실시간 영상(WebRTC/MediaMTX 전환 예정), 채팅, 좋아요, 상품 목록·상세
- 장바구니·주문 및 스튜디오 방송 세션 관리


### 🛠️ 관리자

**📊 라이브 대시보드** (`/admin`, 구현 예정)

- **시청자**: 실시간 접속자 수와 증감, 시청 구간별 체류 시간
- **채팅 반응**: 누적 채팅 수 및 방송 중 반응 추이
- **판매**: 라이브 구간별 판매량, 매출 분석

> 현재 `backend/user/`에 7개 도메인 29개 `v2` API와 16개 테이블 스키마가 구현되어 있으며,
> 프론트엔드↔백엔드 `v2` 계약 연동과 `admin`·`video`·`live` 서비스 확장은 [docs/changes/](docs/changes/README.md) 절차([PLAN.md](PLAN.md) 인덱스)에 따라 진행합니다.

<br>

## 시스템 아키텍처

![시스템 아키텍처](docs/images/architecture.svg)

그림은 서비스 분리와 데이터 처리를 포함한 목표 구조를 보여줍니다. 현재 구현 범위는 [SPEC.md](SPEC.md)에서 확인할 수 있습니다.

- **웹 요청과 API** — HAProxy가 HTTPS를 받으면 Vue 화면은 Nginx Blue/Green이 제공합니다. `/api/admin`은 관리자 서비스, `/api/video`는 다시보기·쇼츠 서비스, `/api/live`(방송 검색 포함)는 실시간 라이브 서비스로 전달하고, 나머지 공개 API는 `user` 서비스가 처리합니다.
- **서비스별 저장소** — 목표 구조에서는 각 서비스가 독립된 MariaDB VM(`enshora_user`, `enshora_admin`, `enshora_video`, `enshora_live`)을 소유하며, 같은 서비스의 Blue와 Green API만 자신의 DB를 공유합니다. 현재 구현 범위는 [SPEC.md](SPEC.md)와 [실배포 구성도](docs/images/system-architecture.png)에서 확인할 수 있습니다.
- **변경 데이터와 조회용 저장소** — Debezium이 3개 서비스 MariaDB(`user`·`video`·`live`, 집계 재순환 방지를 위해 `admin` 제외)의 binlog를 Kafka로 발행합니다. Kafka Connect Sink는 MongoDB 상품 상세 문서와 Elasticsearch 상품·방송·영상 검색 색인을 갱신하며, 각 서비스의 로컬 조회본과 관리자 실시간 대시보드는 독립 컨슈머 그룹으로 토픽을 구독합니다.
- **데이터 적재와 집계** — Spark Structured Streaming(YARN cluster)이 Kafka 이벤트를 받아 HDFS Bronze에 적재합니다. PySpark Batch(YARN client)가 데이터를 검증·중복 제거해 Silver를 만들고 Hive Metastore에 등록한 뒤, Gold로 집계해 `enshora_admin` 통계 테이블에 반영합니다.
- **라이브와 다시보기** — MediaMTX가 송출 영상과 음성을 받아 시청 브라우저에 WebRTC로 전달하는 구조입니다. 녹화 영상은 업로더를 거쳐 MinIO에 저장하고 다시보기·쇼츠에 활용합니다.
- **Blue/Green 배포** — 배포 라벨(`backend`·`frontend`)이 붙은 GitHub PR이 병합되면 Jenkins가 현재 트래픽을 받지 않는 쪽에 배포하고, HAProxy가 새 버전으로 트래픽을 전환합니다.

### 기술 스택

| 구분 | 기술 |
| --- | --- |
| Frontend | Vue 3, Vue Router, Vite |
| Backend | Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy Core Raw SQL |
| 실시간 | 채팅(현재 REST 구현, WebSocket 전환 검토 중), WebRTC(영상, MediaMTX 전환 예정) |
| Database / Search | MariaDB 10.11, MongoDB, Elasticsearch 9.6 |
| Data Pipeline | Debezium CDC, Kafka 4.4 (KRaft), Spark Structured Streaming, Spark Batch, HDFS |
| Infra | HAProxy, Nginx, Jenkins (Blue/Green 배포) |
| 협업 | GitHub, Discord 알림 |

<br>

## 프로젝트 구조

```
mlo-03-p3-team2/
├── backend/          # 서비스별 독립 FastAPI (각 폴더별 requirements.txt·.env 관리)
│   ├── README.md     # 백엔드 실행·검증 안내
│   ├── user/         # 이용자·핵심 API (:8000, sql/001_schema.sql, tests/)
│   ├── admin/        # 관리자 API (:8100, 스타터)
│   ├── video/        # 숏클립·다시보기 API (:8200, 스타터)
│   └── live/         # 라이브 송출·실시간 API (:8000 단독 서버, 스타터)
├── frontend/         # Vue 3 + Vite (OpenDesign 명세서: DESIGN.md)
│   └── src/
│       ├── features/ # auth, live, ...
│       ├── pages/
│       └── shared/
├── infra/            # 인프라 구성·배포 (infra/README.md부터 읽기: VM 부트스트랩·HAProxy·Nginx·MediaMTX·Jenkins)
├── pipeline/         # 데이터 파이프라인 워커·잡 (pipeline/README.md부터 읽기: MongoDB 컨슈머·Logstash, 향후 Hadoop·Spark)
├── scripts/          # 운영·데이터 수집 스크립트 (crawlers/, db/, shorts/)
├── docs/             # 번호순 프로젝트 문서, 변경별 SDLC(changes/), 부하테스트 증거물(evidence/)
├── meetings/         # 데일리 회의록
├── INTENT.md         # 프로젝트 의도 · 우선순위 · 범위
├── SPEC.md           # 현재 v2 구현 vs 목표 아키텍처 명세
├── PLAN.md           # 팀 역할 분담 및 진행 중인 변경 인덱스
└── AGENTS.md         # 개발 규칙 (저장소 헌법)
```

<br>



## 팀원

| 이름 | GitHub | 역할 |
| --- | --- | --- |
| 조경호 | [naelonambul](https://github.com/naelonambul) | 총괄 · 인프라 · 쇼츠/다시보기 백엔드 |
| 전희정 | [gmlwjd0055](https://github.com/gmlwjd0055) | 서비스 백엔드 |
| 이세훈 | [hun117](https://github.com/hun117) | 라이브 백엔드 |
| 이자연 | [naturedevworks](https://github.com/naturedevworks) | 기획 · 프론트엔드 · 어드민 백엔드 |

<br>

## 협업 규칙

- `main`에 직접 커밋하지 않고 브랜치를 만들어 PR로 합칩니다.
- 브랜치: `타입/kebab-case` (예: `feat/broadcast-list-api`)
- 커밋: `타입(범위): 한국어 설명` (예: `feat(broadcast): 홈 라이브 방송 목록 API 연동`)
- 개발 규칙은 [AGENTS.md](AGENTS.md), 프로젝트 의도·명세·로드맵은 [INTENT.md](INTENT.md) · [SPEC.md](SPEC.md) · [PLAN.md](PLAN.md), 회의록은 [meetings/](meetings/)에 있습니다.
