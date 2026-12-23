let offsetPromise

async function requestOffset(url) {
  const response = await fetch(url, { method: 'HEAD', cache: 'no-store' })
  const serverTime = Date.parse(response.headers.get('date'))
  return Number.isFinite(serverTime) ? serverTime - Date.now() : 0
}

// 서버 시각에서 기기 시각을 뺀 값(ms)을 한 번만 구한다. Date 헤더가 없으면 기기 시각을 그대로 쓴다.
export function fetchClockOffset(url) {
  offsetPromise ??= requestOffset(url).catch(() => {
    offsetPromise = undefined
    return 0
  })
  return offsetPromise
}
