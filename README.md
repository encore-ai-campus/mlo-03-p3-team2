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

- **서비스 흐름(실선)**: 웹 브라우저의 요청은 HAProxy(`haproxy-01`, SSL)로 들어옵니다. HAProxy는
  화면 요청을 Nginx(프론트 정적 파일)로, `/api` 요청을 FastAPI로 보냅니다.
- **Blue/Green 구성**: Blue(`nginx-01`·`fastapi-01`)와 Green(`nginx-02`·`fastapi-02`) 두 세트를
  두고, 두 FastAPI 서버는 같은 MariaDB(`db-01`)를 사용합니다.
- **배포 흐름(점선)**: 배포 라벨(`backend`·`frontend`)이 붙은 GitHub PR이 합쳐지면 Jenkins가 해당
  영역을 빌드해 운영 중이 아닌 쪽 서버에 배포합니다. 이후 HAProxy가 새 버전으로 트래픽을
  전환합니다.

### 기술 스택

| 구분 | 기술 |
| --- | --- |
| Frontend | Vue 3, Vue Router, Vite |
| Backend | Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic |
| 실시간 | WebSocket(채팅), WebRTC(영상) |
| Database | MariaDB |
| Infra | HAProxy, Nginx, Jenkins (Blue/Green 배포) |
| 협업 | GitHub, Discord 알림 |

<br>

## 프로젝트 구조

```
mlo-03-p3-team2/
├── backend/          # FastAPI 서버
│   ├── app/
│   │   ├── auth/     # 회원가입·로그인
│   │   ├── live/     # 라이브 방송·상품
│   │   ├── core/     # 설정, 보안, 공통 예외
│   │   └── db/       # DB 연결
│   ├── migrations/   # Alembic
│   ├── tests/
│   └── docs/         # API 문서
├── frontend/         # Vue 3 + Vite
│   └── src/
│       ├── features/ # auth, live, ...
│       ├── pages/
│       └── shared/
├── docs/             # 프로젝트 문서·이미지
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
