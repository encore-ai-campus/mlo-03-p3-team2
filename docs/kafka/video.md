# Kafka 가이드 — 다시보기·쇼츠 서비스 (`backend/video/`)

- **대상 담당자**: 총괄 · 인프라 · 쇼츠/다시보기 백엔드 (조경호)
- **서비스 포트 / 전용 DB**: `video:8200` / `enshora_video`
- **전체 요약**: [docs/kafka/README.md](README.md)

---

## 1. 한눈에 보는 내 서비스의 Kafka 역할

- **내가 발행(원본 DB → Debezium CDC)**: 다시보기·쇼츠 영상 자산 메타데이터 (`enshora.video.asset.v1`)
- **내가 구독(읽기 전용 조회본)**: 방송 기본 정보 (`enshora.live.broadcast.v1` → `enshora_video.broadcast_catalog`)
- **Kafka에 넣지 않는 것**: 영상 원본 바이너리(`.mp4` 등), MinIO 서명 URL(인증 파라미터 포함 URL)

---

## 2. 영상 업로드 → Kafka 발행 흐름

```text
송출 브라우저 ─▶ MediaMTX 녹화 ─▶ 녹화 업로더 ─▶ MinIO 영상 버킷 저장
                                                        │
                                                        ▼ (업로드 성공 확인 후)
                                              enshora_video DB 메타데이터 커밋
                                                        │
                                                        ▼ (Debezium CDC)
                                              enshora.video.asset.v1
                                                        │
                                        ┌───────────────┼───────────────┐
                                        ▼               ▼               ▼
                                 Elasticsearch        Spark        user 조회본
                                 (다시보기/쇼츠 검색) (HDFS Silver) (홈/검색 목록)
```

- **중요**: MinIO에 영상 파일이 완전히 올라가기 전에 DB에 공개(`published`) 상태로 커밋하지 않습니다. **MinIO 저장 성공 → DB 커밋 → Debezium CDC 발행** 순서를 지킵니다.

---

## 3. 토픽 · 키 · 파티션 · 컨슈머 그룹

### 내가 발행하는 토픽

| 토픽명 | 원본 소스 | 메시지 키 | 파티션 | 정리 정책 | 누구에게 가나 |
| --- | --- | --- | :---: | --- | --- |
| `enshora.video.asset.v1` | `enshora_video` 영상 테이블 (CDC) | `asset_id` | 2 | `compact` | ES, Spark |

- **키 (`asset_id`)**: 같은 다시보기/쇼츠의 상태 변화(`processing` → `published` → `archived` / `deleted`) 순서를 파티션 내에서 보장합니다.
- **파티션 2개**: 평소 발행 빈도는 낮지만 대량 쇼츠 일괄 적재·재색인 시 컨슈머 2대 병렬 처리 여유를 확보합니다.

### 내가 구독하는 토픽

| 토픽명 | 컨슈머 그룹 ID | 어디에 쓰나 |
| --- | --- | --- |
| `enshora.live.broadcast.v1` | `enshora-video-broadcast-catalog-v1` | `enshora_video` 내부의 `broadcast_catalog` 갱신 (다시보기 상세·목록 응답에 방송 제목·`route_key` 제공) |

---

## 4. Live와 Video의 소유권

1. **방송과 영상 자산**
   - [Live](../../backend/live/sql/001_schema.sql)는 방송의 생성·송출·종료를 관리합니다. [Video](../../backend/video/sql/001_schema.sql)는 다시보기와 쇼츠 메타데이터를 `video_assets`에 저장합니다.
   - 방송과 연결된 영상은 `broadcast_id`로 로컬 `broadcast_catalog`를 참조합니다.
2. **두꺼운(Fat) → 얇은(Thin) 전환에 가장 적합한 영역**
   - 제목·썸네일·길이·공개 상태 같은 검색/목록 메타데이터는 Fat으로 발행하고,
   - 추후 시간 제한이 있는 재생 서명 URL(Presigned URL)이나 접근 권한 확인이 필요해지면 `asset_id`만 전달하는 **Thin 방식**으로 재생 시점에 `video` API에서 발급받도록 분리합니다.
