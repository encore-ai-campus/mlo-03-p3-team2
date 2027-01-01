import { requestJson } from '../../../shared/api.js'

export async function fetchLiveBroadcasts(signal) {
  const { ok, data } = await requestJson('/live/broadcasts?is_live=true&limit=100', { signal })
  if (!ok || !Array.isArray(data?.items)) throw new Error('라이브 목록을 불러오지 못했어요.')
  return data.items
}

export async function isBroadcastEnded(routeKey) {
  const { data } = await requestJson(`/live/broadcasts/${routeKey}`).catch(() => ({}))
  return Boolean(data?.ended_at)
}

export async function fetchBroadcastDetail(routeKey, signal) {
  const path = `/live/broadcasts/${encodeURIComponent(routeKey)}`
  const { ok, status, data } = await requestJson(path, { signal })
  if (status === 404) return null
  if (!ok || !data?.route_key) throw new Error('방송을 불러오지 못했어요.')
  return data
}

export function toggleBroadcastLike(routeKey, token, clientId) {
  const headers = { Authorization: `Bearer ${token}` }
  const options = { method: 'POST', headers }
  if (clientId) {
    headers['Content-Type'] = 'application/json'
    options.body = JSON.stringify({ client_id: clientId })
  }
  return requestJson(`/live/broadcasts/${encodeURIComponent(routeKey)}/likes`, options)
}

export function fetchBroadcastLikes(routeKey, token, signal) {
  return requestJson(`/live/broadcasts/${encodeURIComponent(routeKey)}/likes`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    signal,
  })
}

// 5분 안 재접속을 서버가 거를 수 있게 브라우저마다 같은 ID를 보낸다.
function browserId() {
  const key = 'enshora.browserId'
  const id = localStorage.getItem(key) || crypto.randomUUID()
  localStorage.setItem(key, id)
  return id
}

// 기록에 실패해도 시청은 계속되어야 하므로 오류를 알리지 않는다.
export async function recordWatch(routeKey) {
  try {
    await requestJson(`/live/broadcasts/${encodeURIComponent(routeKey)}/watches`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ browser_id: browserId() }),
    })
  } catch { /* 시청 기록만 빠진다. */ }
}
