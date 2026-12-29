import { requestJson } from '../../../shared/api.js'

export async function fetchLiveBroadcasts(signal) {
  const { ok, data } = await requestJson('/live/broadcasts?limit=100', { signal })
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

export function toggleBroadcastLike(routeKey, token) {
  return requestJson(`/live/broadcasts/${encodeURIComponent(routeKey)}/likes`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
  })
}

export function fetchBroadcastLikes(routeKey, token, signal) {
  return requestJson(`/live/broadcasts/${encodeURIComponent(routeKey)}/likes`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    signal,
  })
}
