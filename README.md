# Enshora

> 끊김 없는 라이브 쇼핑 경험을 제공하는 이용자 서비스와, 실시간 반응을 데이터로 읽는 관리자 대시보드를 위한 라이브 커머스 플랫폼 (`v2`)

> [!IMPORTANT]
> ### 🎬 tmi. × Enshora × OMNI 실시간 연동 데모 (`feat/tmi-x-enshora-x-omni`)
>
> ![tmi. × Enshora × OMNI 실시간 연동 데모](docs/evidence/omni-collab-realtime-demo.webp)
>
> - **기획 배경 · 아이디어**: 3팀([@jinsan02](https://github.com/jinsan02))이 2팀 Enshora([@hun117](https://github.com/hun117))에게 광고를 요청해 광고 콘텐츠를 제작하던 과정에서 영감을 받아, **tmi. × Enshora × OMNI** 세 팀 플랫폼의 실시간 연동으로 발전시켰습니다.
> - **고화질 원본 MP4 (1060×780, 90초, 7.46 MB)**: [▶ 파일 열기](docs/evidence/omni-collab-realtime-demo.mp4) · [바로 다운로드](https://github.com/encore-ai-campus/mlo-03-p3-team2/raw/feat/tmi-x-enshora-x-omni/docs/evidence/omni-collab-realtime-demo.mp4)
> - **시연 흐름**: Team 3(**tmi.**) `enshora` 광고 미리보기 → **Enshora `× OMNI` 샵인샵 탭(`/omni`, 라이브·다시보기)** → `Enshora × OMNI 뷰티관 LIVE` 입장(`상품페이지`) → 상품 상세(`OMNI에서 구매하기` · 실시간 재고 `100개 남음`) → Team 1(**OMNI**) 2개 결제 완료 → Enshora 재고 즉시 차감(`100 → 98`) → 공용 백본(Kafka · Debezium CDC 5/5 · HDFS · Spark 3.5.5 · MinIO) 확인
> - **이 브랜치의 Enshora 변경 범위**: `× OMNI` 전용 탭(`/omni`, OMNI 그린 테마), 라이브·다시보기 `상품페이지` 이동 및 상품 상세 `OMNI에서 구매하기` 외부 결제 분기, 외부 상품(`omni-*`) 장바구니 차단(`409 EXTERNAL_PRODUCT`), 파비콘 추가 (`VITE_OMNI_SHOP_URL`로 대상 쇼핑몰 설정 가능)
> - **타 팀 코드 수정 부담**: 기본 연동(OMNI 공개 API·딥링크, tmi. 이미지 광고, 공용 백본) 기준 **OMNI·tmi. 양쪽 모두 코드 수정 0줄**로 연동 가능 *(tmi. 영상 미리보기 광고만 선택 확장)*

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

- 라이브(`/live`)·숏클립(`/shorts`)·다시보기(`/replays`) 목록 및 재생, 카테고리별 탐색, 상품·방송 검색
- 라이브 방송 화면: MediaMTX 기반 실시간 영상(WebRTC WHIP/WHEP), WebSocket 실시간 채팅, 좋아요, 상품 목록·상세
- 회원 장바구니·주문 내역 조회(`/orders`) 및 테스트 결제 흐름


### 🛠️ 관리자 (`admin.enshora.kro.kr`)

**📊 라이브 콘솔 · 대시보드**

- **실시간 지표**: 상품·라이브 방송·채팅·좋아요·주문·결제 매출의 Kafka CDC 기반 투영 대시보드
- **방송·영상·상품 운영**: 방송 생성, 스튜디오 송출(WHIP) 및 공지 전송·내리기, 숏클립·다시보기 조회, 상품 등록
- **데이터 파이프라인·통계**: Hadoop/YARN/Spark 상태 확인(`/pipeline`) 및 종료 방송 집계·감성 분석 결과 조회(`/analytics`)

> 현재 백엔드는 `user`·`admin`·`video`·`live` 4개 독립 FastAPI 서비스와 서비스별 전용 MariaDB 스키마(`enshora_user`·`enshora_admin`·`enshora_video`·`enshora_live`)로 구성되어 있으며,
> 상세 API·DB 계약과 운영 확인 상태는 [SPEC.md](SPEC.md)와 [docs/changes/](docs/changes/README.md)([PLAN.md](PLAN.md) 인덱스)에서 관리합니다.

<br>

## 시스템 아키텍처

![시스템 아키텍처](docs/images/architecture.svg)

그림은 서비스 분리와 데이터 처리를 포함한 목표 구조를 보여줍니다. 현재 구현 범위는 [SPEC.md](SPEC.md)에서 확인할 수 있습니다.

- **웹 요청과 API** — HAProxy가 HTTPS를 받으면 Vue 화면은 Nginx Blue/Green이 제공합니다. `/api/admin`은 관리자 서비스, `/api/video`는 다시보기·쇼츠 서비스, `/api/live`(방송 검색 포함)는 실시간 라이브 서비스로 전달하고, 나머지 공개 API는 `user` 서비스가 처리합니다.
- **서비스별 저장소** — 목표 구조에서는 각 서비스가 독립된 MariaDB VM(`enshora_user`, `enshora_admin`, `enshora_video`, `enshora_live`)을 소유하며, 같은 서비스의 Blue와 Green API만 자신의 DB를 공유합니다. 현재 구현 범위는 [SPEC.md](SPEC.md)와 [실배포 구성도](docs/images/system-architecture.png)에서 확인할 수 있습니다.
- **변경 데이터와 조회용 저장소** — Debezium이 3개 서비스 MariaDB(`user`·`video`·`live`, 집계 재순환 방지를 위해 `admin` 제외)의 binlog를 Kafka로 발행합니다. Kafka Connect Sink는 MongoDB 상품 상세 문서와 Elasticsearch 상품·방송·영상 검색 색인을 갱신하며, 각 서비스의 로컬 조회본과 관리자 실시간 대시보드는 독립 컨슈머 그룹으로 토픽을 구독합니다.
- **데이터 적재와 집계** — Spark Structured Streaming(YARN cluster)이 Kafka 이벤트를 받아 HDFS Bronze에 적재합니다. PySpark Batch(YARN cluster)가 데이터를 검증·중복 제거해 Silver를 만들고, Gold로 집계해 `enshora_admin` 통계 테이블에 반영합니다. Hive Metastore 등록은 목표 구조입니다.
- **라이브와 다시보기** — MediaMTX가 송출 영상과 음성을 받아 시청 브라우저에 WebRTC로 전달하는 구조입니다. 녹화 영상은 업로더를 거쳐 MinIO에 저장하고 다시보기·쇼츠에 활용합니다.
- **Blue/Green 배포** — 변경 경로에 따라 배포 라벨(`backend`·`frontend`·`admin`·`video`·`live`)이 붙은 GitHub PR이 병합되면 Jenkins가 해당 서비스의 비활성 슬롯에 배포하고, HAProxy가 새 버전으로 트래픽을 전환합니다(`live`는 단독 서버 롤백 배포).

### 기술 스택

| 구분 | 기술 |
| --- | --- |
| Frontend | Vue 3, Vue Router, Vite |
| Backend | Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy Core Raw SQL |
| 실시간 | 채팅(Live REST + WebSocket, 공지 브로드캐스트), 영상(MediaMTX WebRTC WHIP/WHEP) |
| Database / Search | MariaDB 10.11, MongoDB, Elasticsearch 9.6 |
| Data Pipeline | Debezium CDC, Kafka 4.4 (KRaft), Spark Structured Streaming, Spark Batch, HDFS |
| Data Governance | 엔코아 DATAWARE™ META# (도입 예정 · 엔코아 제공 서버·학생 계정 이용, [도입 계획](docs/11-dataware-meta-sharp.md)) |
| Infra | HAProxy, Nginx, Jenkins (Blue/Green 배포) |
| 협업 | GitHub, Discord 알림 |

<br>

## 프로젝트 구조

```
mlo-03-p3-team2/
├── backend/          # 서비스별 독립 FastAPI (각 폴더별 requirements.txt·.env 관리)
│   ├── README.md     # 백엔드 실행·검증 안내
│   ├── user/         # 이용자 핵심 API (:8000, sql/003_user_schema.sql, tests/)
│   ├── admin/        # 관리자·대시보드·통계 API (:8100, sql/, realtime/, tests/)
│   ├── video/        # 숏클립·다시보기 API (:8200, sql/, sync/, tests/)
│   └── live/         # 라이브 방송·채팅·스튜디오·녹화 API (:8000 단독 서버, sql/, recording/, tests/)
├── frontend/         # Vue 3 + Vite (OpenDesign 명세서: DESIGN.md)
│   └── src/
│       ├── features/ # admin, auth, chat, live, ...
│       ├── pages/
│       └── shared/
├── infra/            # 인프라 구성·배포 (infra/README.md부터 읽기: VM 부트스트랩·HAProxy·Nginx·MediaMTX·Jenkins)
├── pipeline/         # 데이터 파이프라인 워커·잡 (pipeline/README.md부터 읽기: Spark Bronze/Silver/Gold)
├── scripts/          # 운영·데이터 수집 스크립트 (crawlers/, db/, shorts/)
├── docs/             # 번호순 프로젝트 문서, 변경별 SDLC(changes/), Kafka 가이드(kafka/), 증거물(evidence/)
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
