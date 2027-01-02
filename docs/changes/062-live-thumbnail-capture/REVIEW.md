# 라이브 썸네일 자동 캡처 — REVIEW

- 상태: 운영 배포·확인 완료 | [PLAN](PLAN.md)

## 1. 구현 결과
- `backend/live/recording/uploader.py`: 별도 스레드가 30초마다 송출 중인 방송을 찍어 `replays/{route_key}.jpg`에 덮어쓴다. 다시보기 썸네일은 영상 가운데 화면으로 바꿨다.
- `backend/live/media/router.py`·`studio/repository.py`: 비어 있는 썸네일 주소만 채우는 내부 API를 추가했다.
- `backend/live/broadcast/repository.py`: 종료됐고 녹화하지 않은 방송을 검색에서 뺐다.
- `infra/mediamtx/mediamtx.yml`: RTSP를 `127.0.0.1:8554`, TCP로만 켰다.
- `frontend/`: 썸네일이 없으면 상품과 같은 회색 바탕에 "Enshora"만 보여 준다. 기본 화면에서는 카드의 어두운 그늘을 뺐다.

## 2. 검증 결과 (2026-12-31)
- `ruff format --check`·`ruff check` 통과. pytest user 31, admin 52, video 50, live 61 통과. `npm run test` 126 통과, `npm run build` 통과.
- 로컬 MediaMTX v1.23.0에 저장소 설정으로 방송 3개를 동시에 송출해 10개 항목 통과(AC-01~05, 다시보기 덮어쓰기). MinIO와 Video API는 가짜를 썼고, 시험 시간을 줄이려고 반복 간격은 1초로 했다.
- 캡처는 방송 하나에 약 5초 걸렸고 송출은 끊기지 않았다.
- 화면: 운영 데이터를 읽어 일부 썸네일을 비운 로컬 화면에서 라이브·다시보기 카드, 홈 배너, 플레이어를 확인했다.

## 3. 남은 일
- MediaMTX 설정은 2026-12-31 14:20에 적용했다. 8554는 서버 안에서만 열려 있다. 이전 설정은 서버의 `/etc/mediamtx/mediamtx.yml.bak-20261231-2`에 있다.
- Live·업로더·프론트: [PR 346](https://github.com/encore-ai-campus/mlo-03-p3-team2/pull/346) 머지 2초 뒤 배포 라벨이 없는 PR이 머지되어 배포가 건너뛰어졌다. 배포 라벨을 붙인 [PR 349](https://github.com/encore-ai-campus/mlo-03-p3-team2/pull/349)로 다시 배포했다.
- 운영 확인: 2027-01-02 0시에 2시간짜리 영상 파일 방송(4422)에서 썸네일이 만들어지고 약 30초마다 바뀌었다. 다시보기에도 썸네일이 등록됐다.
- 확인하지 못한 것: 브라우저 카메라 송출 캡처, 운영 서버(CPU 1개)의 부담.
- `SPEC.md`와 루트 `PLAN.md` 갱신
