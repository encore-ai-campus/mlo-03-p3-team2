import { requestJson } from '../../../shared/api.js'
import { readSession } from '../../auth/data/session.js'

export async function fetchAdminSecurityOverview({ startDate, endDate, signal } = {}) {
  const token = readSession()?.access_token
  const loginMessage = '관리자 계정으로 다시 로그인해 주세요.'
  if (!token) throw new Error(loginMessage)

  const params = new URLSearchParams()
  if (startDate) params.set('start_date', startDate)
  if (endDate) params.set('end_date', endDate)
  const query = params.size ? `?${params}` : ''
  const headers = { Authorization: `Bearer ${token}` }
  const { ok, status, data } = await requestJson(`/admin/security/overview${query}`, { headers, signal })
  if (!ok || !data || typeof data !== 'object' || Array.isArray(data)) {
    const message = status === 401 || status === 403 ? loginMessage : data?.error?.message
    const error = new Error(message || '보안 관제 API에 연결할 수 없습니다.')
    error.status = status
    throw error
  }
  return data
}
