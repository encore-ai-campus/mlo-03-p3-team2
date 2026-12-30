import { requestJson } from '../../../shared/api.js'
import { readSession } from '../../auth/data/session.js'

async function requestAdmin(path, { signal } = {}) {
  const token = readSession()?.access_token
  if (!token) throw new Error('관리자 계정으로 다시 로그인해 주세요.')
  const headers = { Authorization: `Bearer ${token}` }
  const { ok, status, data } = await requestJson(path, { headers, signal })
  if (status === 401 || status === 403) throw new Error('관리자 계정으로 다시 로그인해 주세요.')
  if (!ok) throw new Error(data?.error?.message || '관리자 API 요청을 처리하지 못했습니다.')
  return data
}

export function fetchPipelineOverview(signal) {
  return requestAdmin('/admin/pipeline/overview', { signal })
}

export function fetchPipelineStatus(signal) {
  return requestAdmin('/admin/pipeline/status', { signal })
}

async function fetchPages(path, query, signal) {
  const rows = []
  let cursor = 0
  while (true) {
    signal?.throwIfAborted()
    const params = new URLSearchParams({ ...query, limit: 100, after_id: cursor })
    const { items, next_after_id: next } = await requestAdmin(`${path}?${params}`, { signal })
    rows.push(...items)
    if (next === null) return rows
    if (!Number.isSafeInteger(next) || next <= cursor) throw new Error('페이지 커서가 증가하지 않았습니다.')
    cursor = next
  }
}

export function fetchAllAnalyticsResults({ start_date, end_date, broadcast_key }, signal) {
  const query = { start_date, end_date }
  if (broadcast_key) query.broadcast_key = broadcast_key
  return fetchPages('/admin/analytics/results', query, signal)
}

export function fetchAllBroadcasts(signal) {
  return fetchPages('/admin/broadcasts', {}, signal)
}
