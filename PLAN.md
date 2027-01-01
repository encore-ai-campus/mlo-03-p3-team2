# PLAN.md — Enshora 작업 진행 인덱스

> **이 문서의 역할**: 팀 역할 분담과 **현재 진행·완료된 변경(`docs/changes/`)을 한눈에 추적하는 인덱스**입니다.
>
> - **작업 발굴과 시작**: 미리 번호가 붙은 과제 목록을 따르지 않고, 팀원이 [INTENT.md](INTENT.md)·[SPEC.md](SPEC.md)와 실제 화면·코드를 직접 확인해 필요한 작업을 찾아 제안합니다.
> - **상세 구현 계획 위치**: `R2`~`R3` 작업은 코드 수정 전 **[docs/changes/<번호>-<작업명>/](docs/changes/README.md)** 폴더에 `PLAN.md`를 짧게 작성해 **작업자 본인이 확인·승인**한 뒤 구현하고, 완료 후 `REVIEW.md`를 남겨 아래 표에 등록합니다(외부 리뷰어 승인 대기는 없음).

---

## 1. 팀 역할 분담

| 이름 | GitHub ID | 역할 | 주 담당 영역 |
| --- | --- | --- | --- |
| **조경호** | `naelonambul` | **총괄 · 인프라 · 트러블슈팅** *(쇼츠·다시보기 백엔드 겸직)* | 아키텍처·장애/충돌 해결, `backend/video/`(쇼츠·다시보기), `infra/`·Jenkins·DB·Kafka·ES·Mongo·Hadoop/Spark |
| **전희정** | `gmlwjd0055` | **서비스 백엔드** | `backend/user/` 핵심 커머스·회원·카탈로그·상품·채팅·주문 API, Raw SQL·테스트 |
| **이세훈** | `hun117` | **라이브 백엔드** | `backend/live/`·스튜디오 송출·실시간 방송/미디어 API, Raw SQL·테스트 |
| **이자연** | `naturedevworks` | **기획 · 프론트엔드 · 어드민 백엔드** | `INTENT.md` 작성, 화면·기능 요구사항 정리, `frontend/`(이용자·관리자 UI)·API 연동, `backend/admin/` 관리자 API, 인수 조건(AC) 확인, 회의록·문서 관리 |

---

## 2. 작업 진행 순서

1. [INTENT.md](INTENT.md)의 우선순위와 [SPEC.md](SPEC.md)의 현재 구현 상태를 기준으로 직접 해결할 문제나 기능을 선정합니다.
2. [AGENTS.md 2장](AGENTS.md#2-작업-위험도tier와-기록승인-기준)에서 위험도(`R1`~`R3`)와 필요한 기록·승인 기준을 확인합니다.
3. `R2`~`R3` 작업이면 `docs/changes/<번호>-<작업명>/PLAN.md`를 간결하게 정리해 작업자 확인·승인 후 아래 표에 등록·구현하고, 완료 후 `REVIEW.md`에 검증·리뷰 결과를 짧게 남깁니다(다른 담당자 영역이나 공용 DB·인프라에 영향이 있으면 공유).
4. 구현·검증 완료 후 PR에 변경 문서 링크를 첨부하고, API·DB 계약이 바뀌었으면 [SPEC.md](SPEC.md)를 함께 갱신합니다.

---

## 3. 변경 기록 (`docs/changes/`)

진행 중이거나 완료된 변경 폴더를 아래 표에 직접 추가합니다. 작성법과 템플릿은 [docs/changes/README.md](docs/changes/README.md)를 참고하세요.
*(참고: 기존 일부 변경 폴더는 병행 작업 중 번호가 중복되어 있으나 이력 링크 보존을 위해 폴더명을 유지합니다. 신규 변경 폴더는 전체 폴더의 최대 번호 다음 숫자를 중복 없이 사용합니다.)*

상태는 작업 당시 기록입니다. 현재 배포 범위와 구현 상태는 [SPEC.md](SPEC.md)에서 확인합니다.

| 변경 폴더 | 요약 | 위험도 | 기록 당시 상태 | 담당 |
| --- | --- | :---: | :---: | --- |
| [079-live-like-broadcast](docs/changes/079-live-like-broadcast/PLAN.md) | 라이브 좋아요 숫자와 하트 실시간 전송 (#383) | R3 | [1단계 운영 배포 완료](docs/changes/079-live-like-broadcast/REVIEW.md) | 이세훈 |
| [078-crawler-initial-load](docs/changes/078-crawler-initial-load/PLAN.md) | 세 크롤러의 로컬 초기 적재·재고 설정과 CJ더마켓 시작 페이지 | R3 | [구현·격리 검증 완료](docs/changes/078-crawler-initial-load/REVIEW.md) | 전희정 · 인프라 협업 |
| [078-product-event-payload](docs/changes/078-product-event-payload/PLAN.md) | 상품 변경 시 목록 전송 | R2 | [검증 기록](docs/changes/078-product-event-payload/REVIEW.md) | 이세훈 |
| [076-product-picker-category](docs/changes/076-product-picker-category/PLAN.md) | 방송 상품 카테고리 필터 | R2 | [운영 배포 완료](docs/changes/076-product-picker-category/REVIEW.md) | 이세훈 |
| [075-broadcast-product-manage](docs/changes/075-broadcast-product-manage/PLAN.md) | 방송 상품 해제·대표 상품 변경 | R2 | [운영 배포 완료](docs/changes/075-broadcast-product-manage/REVIEW.md) | 이세훈 |
| [074-crawler-food-categories](docs/changes/074-crawler-food-categories/PLAN.md) | 크롤러 식품 10종 분류와 방송에 의존하지 않는 User 상품 적재 | R3 | [구현·격리 검증 완료 · 운영 전환 대기](docs/changes/074-crawler-food-categories/REVIEW.md) | 전희정 · Live·인프라 협업 |
| [073-live-product-picker](docs/changes/073-live-product-picker/PLAN.md) | 방송에 기존 상품 추가 | R2 | [운영 배포 완료](docs/changes/073-live-product-picker/REVIEW.md) | 이세훈 |
| [072-home-replay-hero](docs/changes/072-home-replay-hero/PLAN.md) | 방송이 없을 때 홈을 다시보기로 채우기 | R2 | [운영 배포 완료](docs/changes/072-home-replay-hero/REVIEW.md) | 이세훈 |
| [071-admin-ml-feature-stats](docs/changes/071-admin-ml-feature-stats/PLAN.md) | ML 탭 통계에서 목록에 없는 방송과 100%를 넘는 비율 제외 | R2 | [구현·로컬 확인 완료 · 배포 전](docs/changes/071-admin-ml-feature-stats/REVIEW.md) | 이자연 |
| [070-admin-ml-tab-refine](docs/changes/070-admin-ml-tab-refine/PLAN.md) | 관리자 ML 탭을 모델 준비 상태와 피처 품질 중심으로 재구성 | R2 | [운영 배포 완료](docs/changes/070-admin-ml-tab-refine/REVIEW.md) | 이자연 |
| [069-user-shipping-fee](docs/changes/069-user-shipping-fee/PLAN.md) | 장바구니 배송비 | R3 | [검증 기록](docs/changes/069-user-shipping-fee/REVIEW.md) | 전희정 |
| [068-admin-session-480](docs/changes/068-admin-session-480/PLAN.md) | 관리자 로그인 480분 연장과 만료 시 송출 유지 (#360) | R3 | [운영 배포 완료 · 실제 송출 확인 완료](docs/changes/068-admin-session-480/REVIEW.md) | 이자연 |
| [067-admin-ml-tab](docs/changes/067-admin-ml-tab/PLAN.md) | 관리자 ML 탭에 피처 데이터 준비 상태와 채팅 감성 결과 표시 | R2 | [운영 배포 완료](docs/changes/067-admin-ml-tab/REVIEW.md) | 이자연 |
| [066-gold-batch-split](docs/changes/066-gold-batch-split/PLAN.md) | `gold_batch.py`를 공통·Silver·Gold로 나누고 `pipeline/spark/` 정리 (#347) | R3 | [구현·로컬 검증 완료 · 서버 반영 전](docs/changes/066-gold-batch-split/REVIEW.md) | 이자연 · 전희정 |
| [065-admin-security-tab](docs/changes/065-admin-security-tab/PLAN.md) | 관리자 보안 탭(`/security`) UI 통합 및 기존 Gold 파이프라인 싱크 (#364) | R3 | [운영 배포·타이머 적용 완료 · 자동 실행 확인 대기](docs/changes/065-admin-security-tab/REVIEW.md) | 이자연 · 조경호 |
| [065-admin-conversion-rate](docs/changes/065-admin-conversion-rate/PLAN.md) | 관리자 대시보드 전환율 계산·표시 (#245) | R2 | [구현·로컬 확인 완료 · 배포 전](docs/changes/065-admin-conversion-rate/REVIEW.md) | 이자연 |
| [064-meta-sharp-standard-dictionary](docs/changes/064-meta-sharp-standard-dictionary/PLAN.md) | META# 분석 결과 검토와 팀 표준 사전 반영 | R2 | META# 6단계까지 완료 · 이후 단계 대기 | 이자연 |
| [063-replay-view-count](docs/changes/063-replay-view-count/PLAN.md) | 다시보기 첫 재생 시 `view_count` 증가 API 및 프론트 연동 (#348) | R2 | [구현·로컬 검증 완료 · 배포 전](docs/changes/063-replay-view-count/REVIEW.md) | 조경호 |
| [062-security-medallion-pipeline](docs/changes/062-security-medallion-pipeline/PLAN.md) | 패시브 IDS 보안 메달리온(Bronze·Silver·Gold) Spark/HDFS 파이프라인 구현 | R3 | [구현·`gw-01` YARN E2E 검증 완료 · Admin DB/타이머 협의 대기](docs/changes/062-security-medallion-pipeline/REVIEW.md) | 조경호 |
| [062-live-thumbnail-capture](docs/changes/062-live-thumbnail-capture/PLAN.md) | 방송 썸네일 자동 캡처 | R3 | [검증 기록](docs/changes/062-live-thumbnail-capture/REVIEW.md) | 이세훈 |
| [061-gw01-watch-rollout](docs/changes/061-gw01-watch-rollout/PLAN.md) | gw-01 운영 Spark 폴더 이동과 누적 시청·상품 조회 집계 반영 | R3 | [운영 반영·화면 확인 완료](docs/changes/061-gw01-watch-rollout/REVIEW.md) | 이자연 |
| [060-broadcast-recording-option](docs/changes/060-broadcast-recording-option/PLAN.md) | 방송을 만들 때 녹화 여부 선택 | R3 | [운영 배포 완료](docs/changes/060-broadcast-recording-option/REVIEW.md) | 이세훈 |
| [059-player-responsive-price](docs/changes/059-player-responsive-price/PLAN.md) | 플레이어 반응형 배치와 할인율 글자 크기 | R2 | [운영 배포 완료](docs/changes/059-player-responsive-price/REVIEW.md) | 이자연 |
| [058-search-cards-pagination](docs/changes/058-search-cards-pagination/PLAN.md) | 상품·방송 검색 페이지 나누기와 방송 카드 | R2 | [운영 배포 완료](docs/changes/058-search-cards-pagination/REVIEW.md) | 이자연 |
| [057-video-broadcast-key](docs/changes/057-video-broadcast-key/PLAN.md) | Video 응답 필드 `broadcast_route_key`를 `broadcast_key`로 3단계 무중단 변경 (#328) | R2 | [구현·검증 완료](docs/changes/057-video-broadcast-key/REVIEW.md) | 조경호 |
| [057-data-standard-terms](docs/changes/057-data-standard-terms/PLAN.md) | 데이터 표준 용어와 지표 통일 | R2 | [검증 기록](docs/changes/057-data-standard-terms/REVIEW.md) | 이자연 |
| [056-navigation-history](docs/changes/056-navigation-history/PLAN.md) | 사용자·관리자 화면의 뒤로가기와 상태 복원 | R2 | [운영 배포 완료](docs/changes/056-navigation-history/REVIEW.md) | 이자연 |
| [055-passive-ids-snort-fluentbit](docs/changes/055-passive-ids-snort-fluentbit/PLAN.md) | `haproxy-01` 패시브 IDS(네이티브 Snort 3 + Fluent Bit) Kafka 수집 도입 | R3 | [실운영 적용·검증 완료](docs/changes/055-passive-ids-snort-fluentbit/REVIEW.md) | 조경호 |
| [055-spark-folder-move](docs/changes/055-spark-folder-move/PLAN.md) | Spark 코드를 `pipeline/` 단계별 폴더로 이동 | R3 | [1차 이동·서버 반영 완료(061) · `gold_batch.py` 분리는 066](docs/changes/055-spark-folder-move/REVIEW.md) | 이세훈 |
| [054-admin-dashboard-tidy](docs/changes/054-admin-dashboard-tidy/PLAN.md) | 관리자 좋아요 카드, 조회 기준 안내, 최근 집계 실행 표 정리 | R2 | [운영 배포 완료](docs/changes/054-admin-dashboard-tidy/REVIEW.md) | 이자연 |
| [053-admin-kpi-tooltips](docs/changes/053-admin-kpi-tooltips/PLAN.md) | 관리자 KPI 비교 기간과 지표·조회 기준 툴팁 | R2 | [운영 배포 완료](docs/changes/053-admin-kpi-tooltips/REVIEW.md) | 이자연 |
| [052-admin-pipeline-align](docs/changes/052-admin-pipeline-align/PLAN.md) | 관리자 데이터 처리 카드 정렬과 최근 집계 실행 표시 개선 | R2 | [운영 배포 완료](docs/changes/052-admin-pipeline-align/REVIEW.md) | 이자연 |
| [051-admin-ended-broadcast-interim-stats](docs/changes/051-admin-ended-broadcast-interim-stats/PLAN.md) | 방송 종료 후 첫 집계 전까지 실시간 값 표시 | R2 | [구현·로컬 검증 완료 · 배포 전](docs/changes/051-admin-ended-broadcast-interim-stats/REVIEW.md) | 이자연 |
| [050-admin-monitor-scan](docs/changes/050-admin-monitor-scan/PLAN.md) | 관리자 모니터링과 방송별 통계 정렬 개선 | R2 | [운영 배포 완료](docs/changes/050-admin-monitor-scan/REVIEW.md) | 이자연 |
| [049-file-live-prerequisites](docs/changes/049-file-live-prerequisites/PLAN.md) | 상품·방송 연결 API와 관리자 상품 화면 연결, MediaMTX 접속 주소 정리 | R3 | [연결 기능 구현·로컬 검증 완료 · MediaMTX 설정 대기](docs/changes/049-file-live-prerequisites/REVIEW.md) | 이세훈 |
| [048-admin-dashboard-polish](docs/changes/048-admin-dashboard-polish/PLAN.md) | 관리자 핵심 지표, 방송 통계, 데이터 처리 화면 개선 | R2 | [운영 배포 완료](docs/changes/048-admin-dashboard-polish/REVIEW.md) | 이자연 |
| [047-chat-kcelectra-gold](docs/changes/047-chat-kcelectra-gold/PLAN.md) | 종료 방송 Gold에 KcELECTRA 감성분석 연결 | R3 | [다중 방송 부하 검증 완료 · 운영 반영 대기](docs/changes/047-chat-kcelectra-gold/REVIEW.md) | 전희정 · 인프라 협업 |
| [047-admin-realtime-broadcast-stats](docs/changes/047-admin-realtime-broadcast-stats/PLAN.md) | 방송별 통계에서 방송 통계 탭으로 이동, 집계·실시간 통계 표시 | R2 | [구현·로컬 검증 완료 · 배포 전](docs/changes/047-admin-realtime-broadcast-stats/REVIEW.md) | 이자연 |
| [046-user-broadcast-sync-worker](docs/changes/046-user-broadcast-sync-worker/PLAN.md) | User 방송 조회본 워커 배포와 동기화 복구 | R3/R4 | 로컬 구현·운영 DB 보정 완료 · 워커 기동 대기 | 전희정·조경호 |
| [046-loading-skeleton](docs/changes/046-loading-skeleton/PLAN.md) | 로딩 화면 스켈레톤과 회전 아이콘 통일 | R2 | 운영 배포 완료 · [REVIEW](docs/changes/046-loading-skeleton/REVIEW.md) | 이자연 |
| [045-shop-info-display](docs/changes/045-shop-info-display/PLAN.md) | 할인·배송 표시와 화면 사용성 개선 | R2 | 운영 배포 완료 · [REVIEW](docs/changes/045-shop-info-display/REVIEW.md) | 이자연 |
| [045-admin-live-controls](docs/changes/045-admin-live-controls/PLAN.md) | 관리자 카메라 확인·방송 제거·목록 정렬 | R3 | [검증 기록](docs/changes/045-admin-live-controls/REVIEW.md) | 이세훈 |
| [044-user-product-view-cdc](docs/changes/044-user-product-view-cdc/PLAN.md) | 상품 조회 CDC 운영 연결 | R3 | [운영 발행·재전송 확인](docs/changes/044-user-product-view-cdc/REVIEW.md) | 전희정 |
| [044-admin-watch-product-metrics](docs/changes/044-admin-watch-product-metrics/PLAN.md) | #245 누적 시청과 상품 조회 집계 | R3 | [운영 반영 완료 · 누적 시청 화면 확인 완료 · 상품 조회 실제 값 확인 대기](docs/changes/044-admin-watch-product-metrics/REVIEW.md) | 이자연 |
| [043-live-viewer-count](docs/changes/043-live-viewer-count/PLAN.md) | 라이브 현재 시청자 수 표시 | R2 | [구현·로컬 검증 완료 · 운영 확인 필요](docs/changes/043-live-viewer-count/REVIEW.md) | 이세훈 |
| [043-unified-hdfs-gold](docs/changes/043-unified-hdfs-gold/PLAN.md) · [검증](docs/changes/043-unified-hdfs-gold/REVIEW.md) | 일별 채팅·감성·주문 Gold를 HDFS에 공개한 뒤 Admin DB에 적재 | R3 | 구현·격리 검증 완료 · 운영 배포 대기 | 파이프라인·관리자 백엔드 |
| [042-ui-spacing-color-cleanup](docs/changes/042-ui-spacing-color-cleanup/PLAN.md) | 사용자·관리자 화면 여백과 색 정리 | R2 | 운영 배포 완료 · [REVIEW](docs/changes/042-ui-spacing-color-cleanup/REVIEW.md) | 이자연 |
| [042-admin-analytics-likes](docs/changes/042-admin-analytics-likes/PLAN.md) | 방송별 좋아요 집계 | R3 | [검증 기록](docs/changes/042-admin-analytics-likes/REVIEW.md) | 이자연 |
| [041-admin-analytics-metrics](docs/changes/041-admin-analytics-metrics/PLAN.md) | 관리자 집계 지표 확장 | R3 | [검증 기록](docs/changes/041-admin-analytics-metrics/REVIEW.md) | 이자연 |
| [040-bronze-like-topics](docs/changes/040-bronze-like-topics/PLAN.md) | Bronze 저장 간격 조정과 좋아요·방송 상품 수집 | R3 | 운영 적용 완료 · 통계 배치 확인 대기 · [REVIEW](docs/changes/040-bronze-like-topics/REVIEW.md) | 파이프라인 |
| [040-admin-pipeline-health](docs/changes/040-admin-pipeline-health/PLAN.md) | Kafka 지연·HDFS 상태 점검 | R2 | [검증 기록](docs/changes/040-admin-pipeline-health/REVIEW.md) | 이자연 |
| [039-chat-hdfs-medallion](docs/changes/039-chat-hdfs-medallion/PLAN.md) · [검증](docs/changes/039-chat-hdfs-medallion/REVIEW.md) | 채팅 HDFS Silver·Gold 저장과 기존 관리자 화면 호환 | R3 | 1차 구현·격리 YARN 검증 완료 · 운영 배포 대기 | 파이프라인·Live·관리자 백엔드 |
| [038-payment-result-guide](docs/changes/038-payment-result-guide/PLAN.md) | 결제 결과 안내 | R2 | [검증 기록](docs/changes/038-payment-result-guide/REVIEW.md) | 이자연 |
| [037-kafka-connect-alert](docs/changes/037-kafka-connect-alert/PLAN.md) | Kafka 커넥터 멈춤·복구 디스코드 알림 | R3 | [운영 설치·시험 알림 확인 완료](docs/changes/037-kafka-connect-alert/REVIEW.md) | 이자연 |
| [037-live-watch](docs/changes/037-live-watch/PLAN.md) | 라이브 시청 기록·방송 조회 API | R3 | [운영 배포·실방송 발행 확인 완료](docs/changes/037-live-watch/REVIEW.md) | 이세훈 |
| [037-admin-pipeline-overview](docs/changes/037-admin-pipeline-overview/PLAN.md) | 파이프라인 개요·저장 용량 경고 | R2 | [검증 기록](docs/changes/037-admin-pipeline-overview/REVIEW.md) | 이자연 |
| [036-product-es-sink-boolean](docs/changes/036-product-es-sink-boolean/PLAN.md) | 상품 Elasticsearch 색인 불리언 매핑과 Sink Cast 적용 | R3 | [운영 반영 완료 · Lag 0](docs/changes/036-product-es-sink-boolean/REVIEW.md) | 이자연 |
| [035-replay-join-glitch](docs/changes/035-replay-join-glitch/PLAN.md) | 다시보기 재개 직후 화면 깨짐 수정 | R2 | [구현·로컬 검증 완료 · 운영 확인 필요](docs/changes/035-replay-join-glitch/REVIEW.md) | 이세훈 |
| [034-replay-chat](docs/changes/034-replay-chat/PLAN.md) | 다시보기 채팅을 영상 위치에 맞춰 표시 | R2 | [운영 배포·확인 완료](docs/changes/034-replay-chat/REVIEW.md) | 이세훈 |
| [033-shorts-thumbnails](docs/changes/033-shorts-thumbnails/PLAN.md) | 쇼츠 썸네일 540×960 재생성·MinIO 반영 및 수집기 최적화 | R3 | [운영 MinIO 반영·검증 완료](docs/changes/033-shorts-thumbnails/REVIEW.md) | 조경호 |
| [033-checkout-complete-screen](docs/changes/033-checkout-complete-screen/PLAN.md) | 테스트 결제 완료 화면과 주문 취소 | R3 | [검증 기록](docs/changes/033-checkout-complete-screen/REVIEW.md) | 이자연 |
| [032-live-like-toggle](docs/changes/032-live-like-toggle/PLAN.md) | 라이브 좋아요 등록·취소와 상태 조회 API | R3 | [운영 배포·화면 확인 완료 · #236 재측정 필요](docs/changes/032-live-like-toggle/REVIEW.md) | 이세훈 |
| [031-replay-bronze-seed](docs/changes/031-replay-bronze-seed/PLAN.md) | 가상 회원 채팅 505건 bronze 적재 시험 | R3 | [완료 · 505건 일치](docs/changes/031-replay-bronze-seed/REVIEW.md) | 이세훈 |
| [030-shop-loading-transition](docs/changes/030-shop-loading-transition/PLAN.md) | 쇼핑 화면 로딩·전환 | R2 | [검증 기록](docs/changes/030-shop-loading-transition/REVIEW.md) | 이자연 |
| [029-admin-analytics-dashboard](docs/changes/029-admin-analytics-dashboard/PLAN.md) | 관리자 집계 통계 화면 | R2·R3 | [검증 기록](docs/changes/029-admin-analytics-dashboard/REVIEW.md) | 이자연 |
| [027-user-product-category](docs/changes/027-user-product-category/PLAN.md) | #230 User 상품 카테고리 스키마와 API | R3 | [구현·로컬 검증 완료](docs/changes/027-user-product-category/REVIEW.md) | 전희정 |
| [026-live-product-catalog-v2-sync](docs/changes/026-live-product-catalog-v2-sync/PLAN.md) | 운영 Live 상품 워커의 v2 구독 재개 | R3 | [운영 반영 완료 · Lag 0](docs/changes/026-live-product-catalog-v2-sync/REVIEW.md) | 이세훈 |
| [025-cart-checkout-flow](docs/changes/025-cart-checkout-flow/PLAN.md) | 라이브 장바구니 결제 금액 확인·테스트 결제·취소/환불 화면 흐름 | R2 | [로컬 검증 완료 · 운영 확인 필요](docs/changes/025-cart-checkout-flow/REVIEW.md) | 프론트엔드 |
| [025-user-dashboard-metrics](docs/changes/025-user-dashboard-metrics/PLAN.md) | 테스트 결제·장바구니 비우기·주문 취소/환불·방송별 상품 조회 기록 | R3 | [User API·기존 버튼 연동](docs/changes/025-user-dashboard-metrics/REVIEW.md) | 전희정 |
| [024-live-channel-free-init](docs/changes/024-live-channel-free-init/PLAN.md) | Live 신규 스키마 채널 제거와 네 서비스 DB 초기화 검증 | R3/R4 | [격리 검증 및 운영 재초기화 완료](docs/changes/024-live-channel-free-init/REVIEW.md) | 서비스·Live·Admin·Video·인프라 |
| [024-split-video-routes](docs/changes/024-split-video-routes/PLAN.md) | 라이브·숏클립·다시보기 화면 주소 분리(`/live`·`/shorts`·`/replays`) | R2 | [구현 완료 · 운영 확인 필요](docs/changes/024-split-video-routes/REVIEW.md) | 이세훈 |
| [024-video-broadcast-sync-worker](docs/changes/024-video-broadcast-sync-worker/PLAN.md) | Video 방송 조회본 Kafka 동기화 워커 systemd 등록 및 배포 반영 | R3 | [구현·로컬 검증 완료 · 운영 확인 필요](docs/changes/024-video-broadcast-sync-worker/REVIEW.md) | 조경호 |
| [022-live-recording-replay](docs/changes/022-live-recording-replay/PLAN.md) | 종료 방송 자동 녹화·MinIO 업로드·Video 다시보기 등록 | R3 | [운영 녹화·등록 확인 완료 · 다시보기 화면 확인 필요](docs/changes/022-live-recording-replay/REVIEW.md) | 이세훈 |
| [021-admin-chat-notice](docs/changes/021-admin-chat-notice/PLAN.md) | 관리자 공지 전송·내리기 API와 관리자 화면 실시간 채팅 수신 | R3 | [운영 배포 · 공지 전송·내리기 확인 완료](docs/changes/021-admin-chat-notice/REVIEW.md) | 이세훈 |
| [020-admin-deploy-label-fallback](docs/changes/020-admin-deploy-label-fallback/PLAN.md) | 머지 후 추가된 배포 라벨을 Jenkins 태그로 기록하고 PR 라벨 안내 명확화 | R3 | [로컬 정적 확인 완료 · GitHub 이벤트/Jenkins 검증 대기](docs/changes/020-admin-deploy-label-fallback/REVIEW.md) | 이자연 |
| [019-admin-live-product-layout](docs/changes/019-admin-live-product-layout/PLAN.md) | 다시보기 제외 관리자 라이브·상품 등록 화면 레이아웃 보완 | R2 | [프론트 테스트·빌드 통과 · 운영 화면 확인 대기](docs/changes/019-admin-live-product-layout/REVIEW.md) | 이자연 |
| [018-jenkins-admin-duplicate-trigger](docs/changes/018-jenkins-admin-duplicate-trigger/PLAN.md) | 같은 main 커밋의 중복 Admin 배포 이벤트를 건너뛰어 HAProxy 슬롯이 불필요하게 왕복하지 않도록 함 | R3 | 구현·배포 검증 완료 | 이자연 |
| [018-remove-channel-and-follows](docs/changes/018-remove-channel-and-follows/PLAN.md) | 채널 표시·팔로우 제거와 후속 DB 정리 | R3 | [로컬 통합·격리 DB 복구 검증 완료](docs/changes/018-remove-channel-and-follows/REVIEW.md) | 전희정·이세훈·이자연·조경호 |
| [018-admin-shorts-replays](docs/changes/018-admin-shorts-replays/PLAN.md) | 관리자 사이트 숏클립·다시보기 목록 조회 및 영상 미리보기 연동 | R2 | [구현 · 로컬 검증 완료 · 배포 대기](docs/changes/018-admin-shorts-replays/REVIEW.md) | 조경호 |
| [017-admin-channel-management](docs/changes/017-admin-channel-management/PLAN.md) · [검토](docs/changes/017-admin-channel-management/REVIEW.md) | 관리자 채널 관리 화면·API와 채널·팔로우 기능 제거 | R3 | 취소 · 코드 제거 완료 | 이자연 |
| [017-admin-dashboard-v2-aggregate](docs/changes/017-admin-dashboard-v2-aggregate/PLAN.md) | Admin 상단 상품·주문 집계를 User v2 CDC로 전환하고 기존 v1 데이터 보존 | R3 | 구현·테스트 검증 완료 · 배포 대기 | 이자연 |
| [016-spark-gold-ml-ingestion](docs/changes/016-spark-gold-ml-ingestion/PLAN.md) · [회의 검토안](docs/changes/016-spark-gold-ml-ingestion/MEETING.md) · [설명 요약](docs/changes/016-spark-gold-ml-ingestion/MEETING-SUMMARY.md) | Live 종료 CDC, HDFS 적재, KNU 약한 라벨, YARN 배치, Gold 매출 정의 | R3 | 테스트 방송 YARN·Admin DB·API 1차 검증 완료 · 운영 API 배포와 복구 코드(#250) 병합 완료 · 운영 Gold DB 저장 확인 · 관리자 화면 수치 확인 대기 | 파이프라인·Live·관리자 백엔드 |
| [015-admin-pipeline-analytics](docs/changes/015-admin-pipeline-analytics/PLAN.md) | Hadoop·Spark 상태와 머신러닝 통계 화면·API, 모니터링 항목과 리포트 CRUD | R3 | [로컬 검증 · 운영 연결 대기](docs/changes/015-admin-pipeline-analytics/REVIEW.md) | 관리자 백엔드·프론트엔드 |
| [015-member-cart-orders](docs/changes/015-member-cart-orders/PLAN.md) | 회원 장바구니 주문 접수와 주문 내역 조회 | R3 | [구현 · 로컬 검증 완료](docs/changes/015-member-cart-orders/REVIEW.md) | 전희정 |
| [015-user-demo-data-cutover](docs/changes/015-user-demo-data-cutover/PLAN.md) | 사용자 화면 목업 전면 제거, MinIO/SMB 실미디어 및 MSA 기준 데모 데이터 전환 | R3 | [미디어·DB·CDC 반영 및 로컬 검증 완료 · 최종 배포/워커 확인 필요](docs/changes/015-user-demo-data-cutover/REVIEW.md) | 조경호 |
| [015-admin-live-publisher](docs/changes/015-admin-live-publisher/PLAN.md) | 관리자 라이브 송출·다시보기 목록/상세·채팅 공지 UI·상품 영역 배치 | R3 | 프론트 구현 완료 · 채팅 공지 전송은 [021](docs/changes/021-admin-chat-notice/PLAN.md)에서 연동 | 이자연 |
| [014-admin-live-broadcast-read](docs/changes/014-admin-live-broadcast-read/PLAN.md) | 관리자 방송 목록·상세·채팅 조회를 Live API로 전환 | R2 | [로컬 검증 완료 · 운영 확인 필요](docs/changes/014-admin-live-broadcast-read/REVIEW.md) | 이자연 |
| [013-admin-cdc-updated-at](docs/changes/013-admin-cdc-updated-at/PLAN.md) | Admin CDC의 숫자형 `updated_at`을 DATETIME으로 변환해 worker 재개 | R3 | 로컬 검증 완료 · 운영 확인 필요 | 이자연 |
| [012-admin-live-broadcast-create](docs/changes/012-admin-live-broadcast-create/PLAN.md) | 관리자 방송 생성 화면을 Live API에 연결 | R2 | 코드·로컬 검증 완료 · 실제 API 확인 대기 | 이자연 |
| [011-admin-db-boundary](docs/changes/011-admin-db-boundary/PLAN.md) | Admin 목록 조회를 `enshora_admin` Kafka 조회본으로 전환 | R3 | 코드·격리 DB 검증 완료 · 운영 스냅샷·배포 대기 | 관리자 백엔드·파이프라인 |
| [011-live-webrtc-lan](docs/changes/011-live-webrtc-lan/PLAN.md) | 내부망 라이브 송출(WHIP)·시청(WHEP) 연동 | R3 | [구현·운영 반영 완료 · 송출 제한 제외](docs/changes/011-live-webrtc-lan/REVIEW.md) | 이세훈 |
| [010-live-write-cutover](docs/changes/010-live-write-cutover/PLAN.md) | 방송·채팅·좋아요 쓰기를 Live로 전환 (005 AC-03) | R3 | [운영 전환 완료 · 스튜디오 세션 확인 완료(011) · Admin 집계 확인 대기](docs/changes/010-live-write-cutover/REVIEW.md) | 이세훈 |
| [010-user-role-column](docs/changes/010-user-role-column/PLAN.md) | User DB의 `role` 컬럼 제거 및 인증 계약 유지 | R3 | 구현·운영 스키마 적용 완료 · 코드 배포 대기 | 전희정 |
| [009-admin-kafka-realtime-dashboard](docs/changes/009-admin-kafka-realtime-dashboard/PLAN.md) | Admin Kafka 실시간 집계·중복 방지·5초 내 반영 | R3 | 코드·로컬 검증 완료 · 운영 검증 대기 | 관리자 백엔드·프론트엔드 |
| [008-crawler-user-api](docs/changes/008-crawler-user-api/PLAN.md) | 크롤러 상품·이미지 저장은 User, 방송 연결은 Live API로 전환 | R3 | 구현 · 운영 전환 대기 | 전희정 |
| [007-msa-user-service](docs/changes/007-msa-user-service/PLAN.md) | User API 정리 및 `enshora_user` 원본 DB 분리 | R3 | 구현 · 운영 전환 대기 | 전희정 |
| [006-msa-admin-service](docs/changes/006-msa-admin-service/PLAN.md) | MSA 1차 선행: Admin API 선분리(`/api/admin*`) → DB 후분리·Eventual Consistency | R3 | E1 구현 및 로컬 검증 완료 · HAProxy 연동 검증 대기 | 관리자 백엔드 |
| [005-msa-live-service](docs/changes/005-msa-live-service/PLAN.md) | MSA 1차 선행: Live API 선분리(`/api/live/*`) → DB 후분리·Eventual Consistency | R3 | [운영 중 · 쓰기 전환 완료(010) · MediaMTX 연동 완료(011)](docs/changes/005-msa-live-service/REVIEW.md) | 이세훈 |
| [004-msa-video-service](docs/changes/004-msa-video-service/PLAN.md) | MSA 1차 선행 파일럿: Video API 선분리(`/api/video/*`) → `enshora_video` DB 분리·Eventual Consistency | R3 | Phase 1·2 구현·E2E 완료 | 조경호 |
| [003-debezium-bootstrap](docs/changes/003-debezium-bootstrap/PLAN.md) | Kafka 4.4.0에서 Debezium 3.8.0.Final VM 설치 | R3 | 구현 및 배포 검증 완료 | 인프라 |
| [003-kafka-topology](docs/changes/003-kafka-topology/PLAN.md) | 사전 MSA Kafka 9개 토픽·키·파티션·컨슈머 그룹 설계 및 생성 | R3 | 구현 및 검증 완료 | 조경호 |
| [002-member-cart-edit](docs/changes/002-member-cart-edit/PLAN.md) | 회원 장바구니 수량 변경·상품 삭제 | R2 | 구현 및 검증 완료 (`REVIEW.md` 미작성) | 전희정 |
| [001-user-product-cart](docs/changes/001-user-product-cart/PLAN.md) | 상품 상세에서 회원 장바구니 담기·조회 연결 | R2 | 구현 및 검증 완료 (`REVIEW.md` 미작성) | 전희정 |
| [admin-console-dashboard](docs/changes/admin-console-dashboard/PLAN.md) | 관리자 콘솔 로그인·대시보드와 독립 Admin API 연동 | R3 | [로컬 검증 완료 · 운영 확인 필요](docs/changes/admin-console-dashboard/REVIEW.md) | 관리자 프론트·백엔드 |
| [issue-119-admin-live-product-api](docs/changes/issue-119-admin-live-product-api/PLAN.md) | #119 관리자 상품 관리 화면·백엔드 계약 제안 초안 | R3 | 제안 초안 | 기획·프론트·백엔드 |
| [issue-119-admin-product-integration](docs/changes/issue-119-admin-product-integration/PLAN.md) | 관리자 상품 등록 API 연동 및 Admin 권한 검사 적용 | R3 | [구현·로컬 검증 완료 · 운영 쓰기 확인 필요](docs/changes/issue-119-admin-product-integration/REVIEW.md) | 관리자·상품·라이브 백엔드 및 프론트 |
