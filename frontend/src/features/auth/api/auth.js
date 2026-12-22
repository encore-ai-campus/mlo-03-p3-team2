import { requestJson } from '../../../shared/api.js'
import { isAdminSite } from '../../../shared/site.js'
import { readSession } from '../data/session.js'

async function post(path, payload, expectedStatus, signal, headers) {
  let result
  try {
    result = await requestJson(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...headers },
      body: JSON.stringify(payload),
      signal,
    })
  } catch {
    signal?.throwIfAborted()
    throw new Error('서버에 연결할 수 없습니다. 연결 상태를 확인해 주세요.')
  }
  signal?.throwIfAborted()
  if (result.status !== expectedStatus) {
    throw new Error(
      result.data?.error?.message || '요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.',
    )
  }
  return result.data
}

export function signup({ login_id, email, password }, signal) {
  const payload = { login_id: login_id.trim(), email: email.trim(), password }
  if (isAdminSite) {
    const session = readSession()
    if (!session) throw new Error('관리자 로그인이 필요합니다.')
    return post('/admin/signup', payload, 201, signal, {
      Authorization: `Bearer ${session.access_token}`,
    })
  }
  return post('/signup', payload, 201, signal)
}

export async function login({ login_id, password }, signal) {
  const path = isAdminSite ? '/admin' : '/login'
  const result = await post(path, { login_id: login_id.trim(), password }, 200, signal)
  if (!result?.access_token || !result.expires_in || !result.user?.login_id) {
    throw new Error('로그인 결과를 확인할 수 없습니다. 다시 시도해 주세요.')
  }
  return result
}

export const fetchMe = (accessToken) => (
  requestJson(isAdminSite ? '/admin/me' : '/me', {
    headers: { Authorization: `Bearer ${accessToken}` },
  })
)
