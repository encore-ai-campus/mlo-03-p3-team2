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

![시스템 아키텍처](docs/images/architecture.png)

- **요청 흐름(실선)**: HAProxy가 브라우저의 HTTPS 요청을 받습니다. Vue 화면 파일은
  Nginx Blue/Green으로 보내고, API 요청(`/api/*`)은 현재 FastAPI `user`(`:8000`) Blue/Green으로 전달합니다.
- **서비스와 저장소**: `backend/`는 4개 독립 FastAPI 서비스로 구성됩니다. 시스템 전반·이용자 핵심 API(`user:8000`)가 현재 운영·Jenkins 자동 배포 대상이며, 관리자(`admin:8100`)·숏클립·다시보기(`video:8200`)는 같은 FastAPI Blue/Green 서버에서 서비스별 독립 `.venv`로 확장하고 라이브 송출(`live:8000`)은 HAProxy 서버에 단독 배포하는 구조입니다(현재 `admin`·`video`·`live`는 스타터 상태). 현재 `v2` 기본 스키마는 [backend/user/sql/001_schema.sql](backend/user/sql/001_schema.sql)(단일 `enshora` DB, 16개 테이블)이며, 향후 동일 MariaDB 서버 안에서 `v2` 기준으로 4개 논리 DB(`enshora_user`, `enshora_admin`, `enshora_video`, `enshora_live`)를 분리할 예정입니다([SPEC.md](SPEC.md), `v1` 참고 설계: [docs/01-service-rdb-boundaries.md](docs/01-service-rdb-boundaries.md)).
- **데이터 파이프라인(점선)**: Hadoop + Kafka(4.4.0 KRaft, ZooKeeper 미사용) + Spark를 핵심 파이프라인으로 구성하며, MongoDB와 Elasticsearch(9.6.0) + Logstash(TLS 키스토어 연동)를 검색·로그·상세 저장소로 활용합니다.
- **라이브 영상 전송 계획(점선)**: 송출 브라우저가 MediaMTX로 영상과 음성을 보내면,
  MediaMTX가 시청 브라우저로 WebRTC 스트림을 전달하도록 구성할 예정입니다.
- **배포 흐름(점선)**: 배포 라벨(`backend`·`frontend`)이 붙은 GitHub PR이 합쳐지면 Jenkins가 해당
  영역을 빌드해 운영 중이 아닌 쪽 서버에 배포합니다. 이후 HAProxy가 새 버전으로 트래픽을
  전환합니다.

### 기술 스택

| 구분 | 기술 |
| --- | --- |
| Frontend | Vue 3, Vue Router, Vite |
| Backend | Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy Core Raw SQL |
| 실시간 | 채팅(현재 REST 구현, WebSocket 전환 검토 중), WebRTC(영상, MediaMTX 전환 예정) |
| Database / Search | MariaDB 10.11, MongoDB, Elasticsearch 9.6 + Logstash |
| Data Pipeline | Kafka 4.4 (KRaft), Hadoop, Spark |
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
