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
