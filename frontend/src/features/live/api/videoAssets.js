import { requestJson } from '../../../shared/api.js'

async function fetchAssets(kind, signal, { afterId = 0, limit = 20, categoryId } = {}, shuffle = false) {
  const query = new URLSearchParams({ after_id: afterId, limit })
  if (shuffle) query.set('shuffle', 'true')
  if (categoryId) query.set('category_id', categoryId)
  const { ok, data } = await requestJson(`/video/${kind}?${query}`, { signal })
  if (!ok || !Array.isArray(data?.items)) throw new Error('영상 목록을 불러오지 못했어요.')
  return data
}

async function fetchAsset(kind, routeKey, signal) {
  const path = `/video/${kind}/${encodeURIComponent(routeKey)}`
  const { ok, status, data } = await requestJson(path, { signal })
  if (status === 404) return null
  if (!ok || !data?.route_key) throw new Error('영상을 불러오지 못했어요.')
  return data
}

export function fetchVideoClips(signal, { afterId = 0, limit = 12, shuffle = false, categoryId } = {}) {
  return fetchAssets('clips', signal, { afterId, limit, categoryId }, shuffle)
}

export const fetchVideoReplays = (signal, options) => fetchAssets('replays', signal, options)
export const fetchVideoClipDetail = (key, signal) => fetchAsset('clips', key, signal)
export const fetchVideoReplayDetail = (key, signal) => fetchAsset('replays', key, signal)

export function requestVideoLikes(type, routeKey, token, { method = 'GET', signal } = {}) {
  const kind = type === 'replay' ? 'replays' : 'clips'
  return requestJson(`/video/${kind}/${encodeURIComponent(routeKey)}/likes`, {
    method,
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    signal,
  })
}

export async function recordReplayView(routeKey) {
  try {
    const path = `/video/replays/${encodeURIComponent(routeKey)}/views`
    const { ok, data } = await requestJson(path, { method: 'POST' })
    return ok && typeof data?.view_count === 'number' ? data.view_count : null
  } catch {
    return null
  }
}
