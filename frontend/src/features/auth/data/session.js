const SESSION_KEY = 'enshora.auth'

export function clearSession() {
  try {
    sessionStorage.removeItem(SESSION_KEY)
  } catch {
    // 저장소를 사용할 수 없으면 지울 세션도 없다.
  }
}

export function saveSession(session) {
  sessionStorage.setItem(SESSION_KEY, JSON.stringify(session))
}

export const isSessionKey = (key) => key === SESSION_KEY || key === null

// 형식이 잘못됐거나 만료된 세션은 지우고 null을 반환한다.
export function readSession(now = Date.now()) {
  let session = null
  try {
    session = JSON.parse(sessionStorage.getItem(SESSION_KEY))
  } catch {
    // 아래에서 잘못된 값을 지운다.
  }
  const isValid = session?.access_token
    && session.user?.login_id
    && Number.isFinite(session.expires_at)
    && session.expires_at > now
  if (isValid) return session
  clearSession()
  return null
}
