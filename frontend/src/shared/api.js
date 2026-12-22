const apiBaseUrl = (import.meta.env?.VITE_API_BASE_URL || '/api').replace(/\/+$/, '')

export function webSocketUrl(path) {
  const url = new URL(apiBaseUrl + path, window.location.origin)
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  return url
}

// 응답 본문이 JSON이 아니면 data는 null이다. 연결 실패는 호출한 쪽에서 처리한다.
export async function requestJson(path, options) {
  const response = await fetch(apiBaseUrl + path, { cache: 'no-store', ...options })
  const data = await response.json().catch(() => null)
  return { ok: response.ok, status: response.status, data }
}
