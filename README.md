# Enshora

> 내 냉장고에 맞는 상품을 추천받는 이용자, 라이브 반응을 데이터로 읽는 관리자를 위한 라이브 커머스 서비스

<br>

## 프로젝트 목적

라이브 커머스는 방송을 보며 바로 사는 경험을 주지만, 이용자는 이미 가진 재료와 어울리는지
모른 채 상품을 사고, 관리자는 방송 중 시청자 반응을 감으로만 판단하는 경우가 많습니다.
Enshora는 이용자와 관리자 각각에게 필요한 정보를 제공합니다.

- **이용자** — 냉장고에 있는 재료를 등록하면, 가진 재료와 함께 소비하기 좋은 상품을 추천받습니다.
- **관리자** — 라이브 중 시청자 증감, 채팅 반응, 상품 판매량을 파악해 방송과 판매 전략에 활용합니다.

<br>

## 주요 기능

### 🙋 이용자

**🧊 냉장고 기반 상품 추천**

- 바코드로 보유 식재료를 냉장고에 등록하고 관리
- 내가 가진 재료와 함께 소비하기 좋은 라이브 상품 추천

**🎥 라이브 쇼핑**

- 라이브·다시보기 방송 목록과 유형 필터, 상품명 검색
- 라이브 방송 화면: 실시간 영상, 채팅, 좋아요, 시청자 수, 상품 목록·상세, 추천 상품
- 실시간 영상은 WebRTC, 채팅은 WebSocket으로 구현합니다.


### 🛠️ 관리자

**📊 라이브 대시보드** (`/admin`)

- **시청자**: 실시간 접속자 수와 증감, 시청 구간별 체류 시간, 방송 유입
- **채팅 반응**: 누적 채팅 수, 라이브·상품에 대한 긍정·부정 반응 비율
- **판매**: 라이브 구간별 판매량, 매출 분석

**📈 데이터 활용**

- 방송 중 실시간 반응을 보고 질의응답 등 진행에 바로 반영
- 누적된 반응·판매 데이터로 머신러닝 기반 판매 예측

> 현재 회원가입·로그인, 방송 목록, 상품명 검색, 라이브 화면 목업이 구현되어 있고,
> 나머지 기능은 개발 중입니다.

<br>

## 시스템 아키텍처

![시스템 아키텍처](docs/images/architecture.png)

- **요청 흐름(실선)**: HAProxy가 브라우저의 HTTPS 요청을 받습니다. Vue 화면 파일은
  Nginx Blue/Green으로 보내고, API 요청(`/api/*`)은 현재 FastAPI `user`(`:8000`) Blue/Green으로 전달합니다.
- **서비스와 저장소**: `backend/`는 4개 독립 FastAPI 서비스로 구성됩니다. 시스템 전반·이용자 핵심 API(`user:8000`)가 현재 운영·Jenkins 자동 배포 대상이며, 관리자(`admin:8100`)·숏클립·다시보기(`video:8200`)는 같은 FastAPI Blue/Green 서버에서 서비스별 독립 `.venv`로 확장하고 라이브 송출(`live:8000`)은 HAProxy 서버에 단독 배포하는 구조입니다(현재 `admin`·`video`·`live`는 스타터 상태). 현재 `v2` 기본 스키마는 [backend/user/sql/001_schema.sql](backend/user/sql/001_schema.sql)(단일 `enshora` DB)이며, 향후 동일 MariaDB 서버 안에서 서비스별 논리 DB(`enshora_user`, `enshora_admin`, `enshora_video`, `enshora_live`)로 분리하는 설계([docs/01-service-rdb-boundaries.md](docs/01-service-rdb-boundaries.md))를 따릅니다.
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
| 실시간 | WebSocket(채팅), WebRTC(영상) |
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
├── docs/             # 번호순 프로젝트 문서 및 부하테스트 증거물 (docs/README.md부터 읽기)
├── meetings/         # 데일리 회의록
└── AGENTS.md         # 개발 규칙
```

<br>



## 팀원

| 이름 | GitHub |
| --- | --- |
| 조경호 | [naelonambul](https://github.com/naelonambul) |
| 전희정 | [gmlwjd0055](https://github.com/gmlwjd0055) |
| 이자연 | [naturedevworks](https://github.com/naturedevworks) |
| 이세훈 | [hun117](https://github.com/hun117) |

<br>

## 협업 규칙

- `main`에 직접 커밋하지 않고 브랜치를 만들어 PR로 합칩니다.
- 브랜치: `타입/kebab-case` (예: `feat/barcode-scan`)
- 커밋: `타입(범위): 한국어 설명` (예: `feat(refrigerator): 바코드 등록 API 추가`)
- 자세한 규칙은 [AGENTS.md](AGENTS.md), 회의록은 [meetings/](meetings/)에 있습니다.
