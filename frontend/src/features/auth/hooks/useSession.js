import { readonly, ref } from 'vue'
import { isAdminSite } from '../../../shared/site.js'
import { fetchMe, login as requestLogin } from '../api/auth.js'
import { clearSession, readSession, saveSession } from '../data/session.js'

const user = ref(null)
let lastSyncId = 0

async function login(credentials, signal) {
  const result = await requestLogin(credentials, signal)
  signal?.throwIfAborted()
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

// 관리자 화면은 서버가 현재 권한을 확인한 뒤에만 계정을 표시한다.
async function syncSession() {
  const syncId = ++lastSyncId
  const session = readSession()
  user.value = isAdminSite ? null : session?.user ?? null
  if (!session) return
  try {
    const { ok, status, data } = await fetchMe(session.access_token)
    // 확인하는 동안 화면을 옮기거나 로그아웃, 재로그인했으면 이전 응답은 버린다.
    if (syncId !== lastSyncId) return
    if (readSession()?.access_token !== session.access_token) return
    if (isAdminSite && status >= 500) throw new Error('관리자 권한을 확인할 수 없습니다.')
    if (!ok) {
      logout()
    } else if (data?.login_id) {
      saveSession({ ...session, user: data })
      user.value = data
    }
  } catch {
    if (isAdminSite) throw new Error('관리자 권한을 확인할 수 없습니다.')
    // API가 잠시 끊겨도 저장된 로그인 표시를 유지하고 다음 화면에서 다시 확인한다.
  }
}

export function useSession() {
  return { user: readonly(user), login, logout, syncSession }
}
