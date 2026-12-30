import { requestJson } from '../../../shared/api.js'
import { readSession } from '../../auth/data/session.js'

const savedPaths = {
  monitors: '/admin/pipeline/monitors',
  reports: '/admin/analytics/reports',
}

async function requestAdmin(path, { method = 'GET', body, signal } = {}) {
  const token = readSession()?.access_token
  if (!token) throw new Error('관리자 계정으로 다시 로그인해 주세요.')
  const headers = { Authorization: `Bearer ${token}` }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  const { ok, status, data } = await requestJson(path, {
    method, headers, body: JSON.stringify(body), signal,
  })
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

export function fetchSavedItems(kind, afterId, signal) {
  const params = new URLSearchParams({ after_id: afterId, limit: 20 })
  return requestAdmin(`${savedPaths[kind]}?${params}`, { signal })
}

export function fetchSavedItem(kind, id, signal) {
  return requestAdmin(`${savedPaths[kind]}/${id}`, { signal })
}

export function saveItem(kind, id, body) {
  if (id === null) return requestAdmin(savedPaths[kind], { method: 'POST', body })
  return requestAdmin(`${savedPaths[kind]}/${id}`, { method: 'PATCH', body })
}

export function deleteItem(kind, id) {
  return requestAdmin(`${savedPaths[kind]}/${id}`, { method: 'DELETE' })
}
