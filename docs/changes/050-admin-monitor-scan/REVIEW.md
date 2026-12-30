# 050 관리자 모니터링 화면 개선 검증

| 컴포넌트 | 변경 요약 |
| --- | --- |
| AdminAnalyticsPage · AdminAnalyticsPanel · AnalyticsKpiGrid | 관리자 배경 및 패널·카드 스타일 통일, 수집 전 배경 유지 |
| AdminHomePage · AdminBroadcastPage | 방송·채팅 시각을 공통 한국 표준시 형식으로 표시 |
| AdminProductsPage · AdminVideosPage | 관리자 페이지 배경 토큰 적용 |
| PipelineFlow | 실행 주기 배지와 최신순 최근 집계 12개 표시. 한국 날짜 경계와 가로 스크롤에 맞춰 날짜를 표시하고 제목에 전체 시각 제공 |
| PipelineHealth · StorageCapacity | 제목 옆 상태 표시, 위험 카드 강조, MinIO PC 2열 및 767px 이하 1열 |
| AdminPipelinePanel | 전체 저장소 기준 위험 경고와 MinIO 번호 유지. 클러스터 외부 링크와 설정 제거, 카드 높이 통일과 Spark 3건 스크롤 유지 |
| AnalyticsBroadcastTable | 기본 정렬과 열 정렬 순환, 빈 값 대비, 방송명 열 고정, 행 클릭과 링크 유지 |

## 실행한 검증

- `npm run test` 통과. 집계 날짜 규칙을 포함한 105개 성공.
- `npm run build` 통과.
- 모의 응답으로 브라우저 확인. PC 1366px의 표 영역 1126px에 실행 12개가 가로 스크롤 없이 표시되고, 모바일 375px에서 스크롤 시 고정 열에 가리지 않은 첫 실행 열에 날짜가 붙음. 실행 2건으로 갱신하면 표 너비가 296px로 줄어듦.
- 모의 응답에서 MinIO 카드 2개와 녹화 서버의 상단 위험 경고, PC·모바일의 클러스터 카드 높이 일치, 외부 링크 제거, Spark 목록 높이 138px 확인.
- `git diff --check` 통과.
