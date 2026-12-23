// 모든 시청자가 같은 장면을 보도록 시각(ms)만으로 반복 영상의 재생 위치(초)를 정한다.
export function loopPosition(now, duration) {
  return duration > 0 ? (now / 1000) % duration : 0
}

// 영상 끝과 처음이 이어져 있다고 보고 두 위치의 차이(초)를 구한다.
export function loopDrift(position, expected, duration) {
  const gap = Math.abs(position - expected) % duration
  return Math.min(gap, duration - gap)
}
