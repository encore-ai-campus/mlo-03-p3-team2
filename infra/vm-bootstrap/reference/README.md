# 레퍼런스 부트스트랩 스크립트 (`infra/vm-bootstrap/reference`)

이 폴더에는 운영 VM 16대를 Ubuntu 24.04 Cloud-Init 기반으로 전면 교체하기 전(`main` 커밋 `759a332` 시점)에 사용하던 **초기 부트스트랩 스크립트 원본**이 참고용(레퍼런스)으로 보관되어 있습니다.

- **실제 운영 환경 배포·재구축 시에는 상위 폴더([`infra/vm-bootstrap/`](../README.md))의 현행 스크립트를 사용하세요.**
- 상위 폴더의 현행 스크립트에는 실운영 VM 16대의 주요 구성(Nginx MinIO 프록시, FastAPI `user`·`admin`·`video` 멀티 서비스, DB/ES/Kafka/Mongo Prometheus Exporter, MediaMTX + Live API 통합, `node-exporter` 기본 포함)이 반영되어 있습니다(환경별 비밀키·TLS 인증서·`ES_PASSWORD`·`/etc/enshora-live-recorder.env`·Jenkins 공개키 등은 실행 시 별도 주입 필요).
- 교체 배경 및 상세 변경 내역은 [docs/09-vm-cloud-migration.md](../../../docs/09-vm-cloud-migration.md)를 참고하세요.
