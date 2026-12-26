# Enshora 부하테스트 요약

Enshora의 핵심 병목 구간(라이브 영상 송출, 상품 검색 API, v1 상품 상세 조회)에 대해 실시한 부하테스트 결과를 정리합니다.
각 항목의 상세 리포트, 회차별 원본 CSV, 그래프·녹화 증거물은 [evidence/](evidence/) 하위 폴더에 주제별로 보관합니다.

## 1. 테스트 항목별 요약 및 증거물

| 항목 | 비교 대상 | 핵심 결론 | 증거물 폴더 |
| --- | --- | --- | --- |
| **라이브 영상 송출** | WebRTC P2P vs MediaMTX (WHIP/WHEP) | 8명 시청 시 P2P는 송출 PC CPU 99.6% · 11 FPS로 끊김. MediaMTX는 8명에서 CPU 23.5% · 30 FPS, 20명(최대 측정 인원)에서도 CPU 23.1% · 30 FPS로 정상 시청. | [evidence/live-stream/](evidence/live-stream/) ([리포트](evidence/live-stream/benchmark.md) · [상세](evidence/live-stream/details.md) · [CSV](evidence/live-stream/rounds.csv)) |
| **상품 검색 API** | MariaDB `LIKE` vs Elasticsearch (`Nori`) | 200,000건 · 동시 사용자 50명 기준 Elasticsearch 792.4 RPS(P95 97ms) vs MariaDB 158.3 RPS(P95 650ms). 합산 실패 0건. | [evidence/search/](evidence/search/) ([리포트](evidence/search/api-benchmark.md) · [이전 측정](evidence/search/legacy-benchmark.md) · [ES CSV](evidence/search/elasticsearch-rounds.csv)) |
| **상품 상세 팬아웃 (v1)** | MariaDB 직접 연결 조인 vs MongoDB 문서 단건 조회 | 동시 사용자 30명에서 P95는 MariaDB 620ms, MongoDB 45ms. 서로 다른 날짜에 v1 테스트 DB에서 측정한 결과. | [리포트](evidence/product-detail-fanout/benchmark.md) · [CSV](evidence/product-detail-fanout/rounds.csv) |

## 2. 증거물 폴더 규칙 (`docs/evidence/`)

- 새로운 부하테스트나 성능 검증을 추가할 때는 `docs/evidence/<주제>/` 폴더를 만들고 리포트(`.md`), 회차별 원본 데이터(`.csv`), 그래프·캡처(`.png`, `.gif`)를 함께 둡니다.
- 이 문서(`docs/05-load-tests.md`)의 요약 표에 해당 폴더 링크를 추가합니다.
- 부하테스트 실행·차트 생성 스크립트는 [tests/load/](../tests/load/)에서 관리합니다.
