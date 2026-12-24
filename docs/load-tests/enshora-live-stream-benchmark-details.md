# 라이브 영상 송출 개선: 상세 결과

[라이브 영상 송출 개선: P2P와 MediaMTX 비교](enshora-live-stream-benchmark.md)의 전체 측정값이다. 측정 조건과 정상 판정
기준은 본문과 같고, 값은 회차별 결과의 중앙값이다.

## 1. 시청자 수 증가

| 시청자 | 방식 | 송출 CPU | 송출 업로드 | 시청 FPS | 멈춤(최댓값) | 패킷 손실 | 정상 회차 |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | P2P | 26.1% | 2.8Mbps | 30.0 | 0% | 0% | 3/3 |
| 1 | MediaMTX | 22.9% | 2.7Mbps | 30.0 | 0% | 0% | 3/3 |
| 3 | P2P | 53.3% | 8.3Mbps | 29.8 | 0% | 0% | 3/3 |
| 3 | MediaMTX | 22.0% | 2.7Mbps | 30.0 | 0% | 0% | 3/3 |
| 5 | P2P | 83.7% | 13.8Mbps | 28.4 | 0% | 0% | 3/3 |
| 5 | MediaMTX | 23.5% | 2.7Mbps | 30.0 | 0% | 0% | 3/3 |
| **8** | **P2P** | **99.6%** | 18.1Mbps | **11.0** | **68.8%** | **29.6%** | **0/3** |
| **8** | **MediaMTX** | **23.5%** | 2.7Mbps | **30.0** | 0% | 0% | **3/3** |
| 10 | P2P | 99.4% | 14.6Mbps | 12.9 | 57.8% | 27.0% | 0/2 |
| 10 | MediaMTX | 25.7% | 2.7Mbps | 30.0 | 0% | 0% | 3/3 |
| 20 | MediaMTX | 23.1% | 2.7Mbps | 30.0 | 0% | 0% | 3/3 |

P2P 10명은 2회만 측정해 두 값의 평균을 적었다.

### 미디어 서버의 부하

시청자 수 증가 테스트에서 함께 측정한 MediaMTX VM의 부하다.

| 시청자 | VM CPU | VM 송신 | MediaMTX 메모리 |
| ---: | ---: | ---: | ---: |
| 1 | 5.4% | 2.7Mbps | 60MB |
| 5 | 8.6% | 13.5Mbps | 74MB |
| 10 | 14.4% | 26.9Mbps | 94MB |
| 20 | 45.4% | 53.8Mbps | 136MB |

20명에서는 같은 PC의 시청용 Chrome이 CPU를 함께 써서(PC 전체 약 40%) VM CPU가 높게 측정됐을 수
있다.

## 2. 송출 회선 제한

송출 Chrome의 업로드를 5Mbps로 제한했다.

| 시청자 | 방식 | 송출 업로드 | 1명당 영상 | 시청 FPS | 720p 유지 | 정상 회차 |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | P2P | 2.8Mbps | 2.51Mbps | 30.0 | 100% | 3/3 |
| 1 | MediaMTX | 2.7Mbps | 2.50Mbps | 30.0 | 100% | 3/3 |
| 2 | P2P | 3.9Mbps | 1.77Mbps | 29.3 | 86% | 1/3 |
| 2 | MediaMTX | 2.7Mbps | 2.50Mbps | 30.0 | 100% | 3/3 |
| 3 | P2P | 4.1Mbps | 1.17Mbps | 29.1 | 23% | 0/3 |
| 3 | MediaMTX | 2.7Mbps | 2.50Mbps | 30.0 | 100% | 3/3 |
| **5** | **P2P** | 4.2Mbps | **0.64Mbps** | 28.6 | **0%** | **0/3** |
| **5** | **MediaMTX** | 2.7Mbps | **2.50Mbps** | 30.0 | **100%** | **3/3** |
| 10 | MediaMTX | 2.7Mbps | 2.50Mbps | 30.0 | 100% | 3/3 |

## 3. 회선이 느린 시청자

시청자 5명 중 1명만 회선을 1Mbps, 패킷 손실 3%로 제한했다.

| 대상 | 방식 | 시청 FPS | 받은 영상 | 멈춤 | 패킷 손실 | 정상 시청자 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **느린 1명** | **P2P** | **28.7** | 0.66Mbps | **0%** | 2.7% | 0/1 |
| **느린 1명** | **MediaMTX** | **0.6** | 0.94Mbps | **87.1%** | 3.0% | 0/1 |
| 나머지 4명 | P2P | 28.7 | 2.51Mbps | 0% | 0% | 4/4 |
| 나머지 4명 | MediaMTX | 30.0 | 2.50Mbps | 0% | 0% | 4/4 |

- P2P의 느린 시청자는 끊김은 없었지만 화질이 360p로 낮아져 정상 판정 기준(720p 유지)에 들지 않았다.
- 송출 PC의 업로드는 P2P 11.9Mbps, MediaMTX 2.7Mbps였다.

## 4. 방송 중 백엔드 재시작 (P2P)

시청자 5명이 재생 중일 때 백엔드를 강제 종료하고 바로 다시 실행했다. 시청 PC의
테스트 백엔드로 측정했으며 3회 모두 결과가 같았다.

| 항목 | 결과 |
| --- | --- |
| 백엔드가 멈춘 시간 | 약 1.7초 |
| 영상이 끊긴 시점 | 종료 직후(1초 이내) |
| 60초 뒤 자동 복구된 시청자 | 5명 중 0명 |
| 다시 송출하고 새로 접속한 뒤 | 5명 모두 재생 |

![백엔드 재시작 순간](images/live-stream/s5-p2p-backend-restart.gif)

*백엔드를 끄는 순간 방송 화면이 대기 화면으로 바뀐다. 잠시 후 채팅은 다시 연결되지만 영상은
돌아오지 않는다.*

영상은 백엔드를 거치지 않지만, 현재 프론트가 시그널링 연결이 끊기면 영상 연결까지 닫는다.
P2P 자체의 한계가 아니라 구현에 따른 결과다. 서비스가 아직 MediaMTX와 연동되지 않아 MediaMTX에서는
측정하지 않았다.

## 정식 도입 때 확인할 사항

1. MediaMTX를 송출·시청 PC와 다른 장비에 두고 1번 테스트를 다시 한다. 시청자 1명당 약 2.7Mbps를
   보내므로 유선 1Gbps를 권장한다.
2. 현재는 백엔드가 재시작되면 방송이 끊기고 자동으로 복구되지 않는다(4번 테스트). 백엔드 연결이
   끊겨도 영상을 유지하도록 고치고, MediaMTX를 재시작했을 때의 복구도 확인한다.
3. 송출 권한 확인을 연동한다. 테스트 서버는 인증 없이 누구나 송출할 수 있다.
4. 저화질 송출을 추가한 뒤 3번 테스트를 다시 한다. 이때 늘어나는 송출 PC의 CPU와 업로드도 확인한다.

## 다시 측정하는 방법

송출 PC의 `C:\enshora-loadtest`에 [스크립트](../../tests/load/live_stream)의 `*.ps1`과 영상
`sample-720p30.y4m`을 두고, 관리자 권한으로 `setup_sender.ps1`을 한 번 실행한다. 송출 PC는 화면이
잠기지 않은 상태여야 한다. 측정을 마치면 `setup_sender.ps1 -Remove`로 예약 작업을 삭제한다.

```bash
# 테스트 영상 생성(약 830MB, git에 올리지 않는다)
ffmpeg -f lavfi -i "mandelbrot=s=1280x720:r=30:start_scale=2.5:end_scale=0.2:end_pts=600" \
  -f lavfi -i "testsrc2=s=240x240:r=30" -filter_complex "[0:v]gblur=sigma=6,noise=alls=3:allf=t:all_seed=7[b];[b][1:v]overlay=x='(W-w)/2+300*sin(2*PI*t/5)':y='(H-h)/2+120*sin(2*PI*t/4)',format=yuv420p[v]" \
  -map "[v]" -t 20 sample-720p30.y4m

# 시청 PC에서 실행. Python 패키지 playwright, psutil과 Chrome이 필요하다.
python tests/load/live_stream/run.py --scenario s1 --stages 1 3 5 8 10
python tests/load/live_stream/run.py --scenario s2 --upload-mbps 5 --stages 1 2 3 5
python tests/load/live_stream/run.py --scenario s3 --slow-mbps 1 --slow-loss 3 --stages 5
python tests/load/live_stream/run.py --mode mediamtx --scenario s1-mtx --stages 1 3 5 8 10 20
python tests/load/live_stream/run.py --mode mediamtx --scenario s2-mtx --upload-mbps 5 --stages 1 2 3 5 10
python tests/load/live_stream/run.py --mode mediamtx --scenario s3-mtx --slow-mbps 1 --slow-loss 3 --stages 5
```

MediaMTX 설정은 [infra/mediamtx](../../infra/mediamtx)에 있다.

## 원본 데이터

[회차별 CSV](enshora-live-stream-rounds.csv)의 `scenario`는 `s1`이 시청자 수 증가, `s2`가 송출 회선 제한,
`s3`가 회선이 느린 시청자다.
