# 033 쇼츠 썸네일 검증

- 재생성 CLI와 신규 수집 경로에서 540×960 RGB 프로그레시브 JPEG를 확인했다.
- 임시 MP4의 SHA-256과 원본 폴더 목록이 유지되고 원본 하위 출력이 차단됐다.
- 키 목록, 기존 파일 건너뛰기, 모의 실행, 자격 증명 누락 오류를 확인했다.
- Pillow 미설치 조건에서 수집기의 ffmpeg 대체 경로를 확인했다.
- 모의 S3 클라이언트로 연결 풀, 키, 본문과 헤더를 확인했다.
- `python -m ruff format scripts/shorts` 실행 후 4개 파일 모두 추가 변경 없음.
- `python -m ruff check scripts/shorts` 통과.

## 운영 MinIO 반영 및 전/후 실측 (`2026-12-30`)
- 대상: `enshora-media/clips/` 중 Pixabay 원본(`raw/*.mp4`)과 일치하는 **4,394건** (비-Pixabay `clip-301~312.jpg` 및 원본 미보유 1건 제외, Google Drive 원본 미수정).
- 백업: 기존 MinIO `.jpg` 4,394건 로컬 백업 완료 (`30.5s`, 실패 0건).
- 재생성·검증: 4,394건 전량 `540×960` 유효 Progressive/Optimized JPEG (`quality=78`) 생성·검증 통과 (실패 0건).
- MinIO 업로드: 4,394건 전량 덮어쓰기 완료 (`112.8s`, 실패 0건, `ContentType=image/jpeg`, `CacheControl=public, max-age=86400`).
- 전/후 용량 비교 (4,394건 전체):
  - 합계: **780.94 MB → 273.26 MB (-65.0%)**
  - 평균: **182.0 KB → 63.7 KB (-65.0%)** / 중앙값: **118.7 KB → 56.5 KB** / 최대: **2,916.6 KB → 219.2 KB (-92.5%)**
- `ego-browser` 운영 확인 (`https://enshora.kro.kr/`, 캐시 비활성화): 홈 숏클립 10건 총 전송량 `1,662.5 KB` → **`645.8 KB`** (Pixabay 7건 평균 **50.2 KB**, HTTPS `HEAD` 200·`Cache-Control` 정상).
