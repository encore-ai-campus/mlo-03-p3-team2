const apiBaseUrl = (import.meta.env?.VITE_API_BASE_URL || '/api').replace(/\/+$/, '')

export async function signup({ login_id, email, password }) {
  let response
  try {
    response = await fetch(`${apiBaseUrl}/signup`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ login_id, email, password }),
    })
  } catch {
    throw new Error('서버에 연결할 수 없습니다. 연결 상태를 확인한 뒤 다시 시도해 주세요.')
  }

  const data = await response.json().catch(() => null)
  if (response.status !== 201) {
    const message = data?.error?.message
    throw new Error(
      typeof message === 'string' && message
        ? message
        : '회원가입 요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.',
    )
  }
  if (!Number.isInteger(data?.id) || typeof data?.login_id !== 'string') {
    throw new Error('가입 결과를 확인할 수 없습니다. 잠시 후 다시 시도해 주세요.')
  }
  return data
}
