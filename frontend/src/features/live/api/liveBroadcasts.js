import { requestJson } from '../../../shared/api.js'

export async function fetchLiveBroadcasts(signal) {
  const { ok, data } = await requestJson('/live/broadcasts', { signal })
  if (!ok || !Array.isArray(data?.items)) throw new Error('라이브 목록을 불러오지 못했어요.')
  return data.items
}

export async function createLiveBroadcast(title, accessToken) {
  const { ok, status, data } = await requestJson('/live/broadcasts', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify({ title }),
  }).catch(() => ({ ok: false }))
  if (ok && data?.id) return data
  throw new Error(status === 401 || status === 403
    ? '관리자 로그인이 필요합니다. 다시 로그인해 주세요.'
    : '방송을 만들지 못했습니다. 잠시 후 다시 시도해 주세요.')
}
