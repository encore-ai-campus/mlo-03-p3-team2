const apiBaseUrl = (import.meta.env?.VITE_API_BASE_URL || '/api').replace(/\/+$/, '')

async function request(path, options) {
  let response
  try {
    response = await fetch(`${apiBaseUrl}${path}`, { cache: 'no-store', ...options })
  } catch {
    throw new Error('서버에 연결할 수 없습니다. 연결 상태를 확인한 뒤 다시 시도해 주세요.')
  }
  const data = await response.json().catch(() => null)
  if (response.status !== 200) {
    const message = data?.error?.message
    throw new Error(
      typeof message === 'string' && message
        ? message
        : '로그인 요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.',
    )
  }
  return data
}

function isActiveUser(user) {
  return Number.isInteger(user?.id)
    && typeof user?.login_id === 'string'
    && user.role === 'user'
    && user.is_active === true
}

export async function login({ login_id, password }) {
  const data = await request('/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ login_id, password }),
  })
  if (
    typeof data?.access_token !== 'string' || !data.access_token.trim()
    || data.token_type !== 'bearer'
    || !Number.isInteger(data.expires_in) || data.expires_in <= 0
    || !isActiveUser(data.user)
  ) {
    throw new Error('로그인 결과를 확인할 수 없습니다. 다시 시도해 주세요.')
  }
  return data
}

export async function getCurrentUser(accessToken) {
  const user = await request('/me', {
    headers: { Authorization: `Bearer ${accessToken}` },
  })
  if (!isActiveUser(user)) {
    throw new Error('유효한 로그인 정보가 필요합니다.')
  }
  return user
}
