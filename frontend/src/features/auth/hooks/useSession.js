import { readonly, ref } from 'vue'
import { fetchMe, login as requestLogin } from '../api/auth'
import { clearSession, readSession, saveSession } from '../data/session'

const user = ref(null)
let lastSyncId = 0

async function login(credentials, signal) {
  const result = await requestLogin(credentials, signal)
  saveSession({
    access_token: result.access_token,
    expires_at: Date.now() + result.expires_in * 1000,
    user: result.user,
  })
  user.value = result.user
}

function logout() {
  clearSession()
  user.value = null
}

// 저장된 로그인을 먼저 표시하고 서버에서 유효한지 확인한다.
async function syncSession() {
  const syncId = ++lastSyncId
  const session = readSession()
  user.value = session?.user ?? null
  if (!session) return
  try {
    const { ok, data } = await fetchMe(session.access_token)
    // 확인하는 동안 화면을 옮기거나 로그아웃, 재로그인했으면 이전 응답은 버린다.
    if (syncId !== lastSyncId) return
    if (readSession()?.access_token !== session.access_token) return
    if (!ok) {
      logout()
    } else if (data?.login_id) {
      saveSession({ ...session, user: data })
      user.value = data
    }
  } catch {
    // API가 잠시 끊겨도 저장된 로그인 표시를 유지하고 다음 화면에서 다시 확인한다.
  }
}

export function useSession() {
  return { user: readonly(user), login, logout, syncSession }
}
