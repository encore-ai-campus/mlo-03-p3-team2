import { readonly, ref } from 'vue'
import { getCurrentUser } from '../api/login.js'

const sessionKey = 'enshora.auth'
const rememberedIdKey = 'enshora.login_id'
const user = ref(null)
const restoring = ref(false)
let accessToken = null
let expiresAt = 0
let expirationTimer
let generation = 0

export const currentUser = readonly(user)
export const isRestoringSession = readonly(restoring)

function readStorage(kind, key) {
  try {
    return globalThis.window?.[kind]?.getItem(key) ?? null
  } catch {
    return null
  }
}

function writeStorage(kind, key, value) {
  try {
    const storage = globalThis.window?.[kind]
    if (value === null) storage?.removeItem(key)
    else storage?.setItem(key, value)
  } catch {
    // 저장소가 제한된 브라우저에서는 현재 페이지의 메모리로만 유지합니다.
  }
}

export function getRememberedLoginId() {
  return readStorage('localStorage', rememberedIdKey) || ''
}

export function rememberLoginId(loginId) {
  writeStorage('localStorage', rememberedIdKey, loginId || null)
}

export function signOut() {
  generation += 1
  clearTimeout(expirationTimer)
  accessToken = null
  expiresAt = 0
  user.value = null
  restoring.value = false
  writeStorage('sessionStorage', sessionKey, null)
}

function applySession(token, expiry, account) {
  clearTimeout(expirationTimer)
  accessToken = token
  expiresAt = expiry
  user.value = account
  // 브라우저 타이머의 최대 지연 시간을 넘으면 다음 구간에서 다시 확인합니다.
  const delay = Math.min(Math.max(expiry - Date.now(), 0), 2 ** 31 - 1)
  expirationTimer = setTimeout(() => {
    if (Date.now() >= expiresAt) signOut()
    else applySession(accessToken, expiresAt, user.value)
  }, delay)
}

export function startSession(auth) {
  generation += 1
  restoring.value = false
  const expiry = Date.now() + auth.expires_in * 1000
  applySession(auth.access_token, expiry, auth.user)
  writeStorage('sessionStorage', sessionKey, JSON.stringify({
    access_token: auth.access_token,
    expires_at: expiry,
  }))
}

export function getAccessToken() {
  if (accessToken && Date.now() >= expiresAt) signOut()
  return accessToken
}

export async function restoreSession() {
  const attempt = ++generation
  let saved
  try {
    saved = JSON.parse(readStorage('sessionStorage', sessionKey))
  } catch {
    signOut()
    return
  }
  if (
    typeof saved?.access_token !== 'string' || !saved.access_token.trim()
    || !Number.isFinite(saved.expires_at) || saved.expires_at <= Date.now()
  ) {
    signOut()
    return
  }
  restoring.value = true
  try {
    const account = await getCurrentUser(saved.access_token)
    if (attempt !== generation) return
    if (saved.expires_at <= Date.now()) signOut()
    else applySession(saved.access_token, saved.expires_at, account)
  } catch {
    if (attempt === generation) signOut()
  } finally {
    if (attempt === generation) restoring.value = false
  }
}
