import assert from 'node:assert/strict'
import { afterEach, beforeEach, mock, test } from 'node:test'
import {
  currentUser,
  getAccessToken,
  getRememberedLoginId,
  isRestoringSession,
  rememberLoginId,
  restoreSession,
  signOut,
  startSession,
} from './session.js'

const sessionKey = 'enshora.auth'
const rememberedIdKey = 'enshora.login_id'
const user = { id: 1, login_id: 'existing', role: 'user', is_active: true }
const auth = { access_token: 'test-token', token_type: 'bearer', expires_in: 60, user }

function memoryStorage() {
  const values = new Map()
  return {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: (key) => values.delete(key),
  }
}

function saveToken(expiresAt = Date.now() + 60000) {
  window.sessionStorage.setItem(sessionKey, JSON.stringify({
    access_token: auth.access_token,
    expires_at: expiresAt,
  }))
}

beforeEach(() => {
  globalThis.window = { sessionStorage: memoryStorage(), localStorage: memoryStorage() }
  signOut()
})

afterEach(() => {
  signOut()
  mock.restoreAll()
  delete globalThis.window
})

test('로그인 토큰과 만료 시각만 탭 저장소에 보관한다', () => {
  startSession(auth)
  assert.deepEqual(currentUser.value, user)
  assert.equal(getAccessToken(), auth.access_token)
  const saved = JSON.parse(window.sessionStorage.getItem(sessionKey))
  assert.deepEqual(Object.keys(saved).sort(), ['access_token', 'expires_at'])
  assert.equal(saved.access_token, auth.access_token)
  assert.ok(saved.expires_at > Date.now())
  assert.equal(window.localStorage.getItem(sessionKey), null)
})

test('새로고침 시 저장된 토큰을 서버에서 확인한 뒤 계정을 복원한다', async () => {
  saveToken()
  const request = mock.method(globalThis, 'fetch', async () => Response.json(user))
  await restoreSession()
  assert.deepEqual(currentUser.value, user)
  assert.equal(getAccessToken(), auth.access_token)
  assert.equal(isRestoringSession.value, false)
  assert.equal(request.mock.calls[0].arguments[1].headers.Authorization, 'Bearer test-token')
})

for (const [name, saved] of [
  ['깨진 JSON', '{'],
  ['저장된 세션 없음', null],
  ['만료된 토큰', JSON.stringify({ access_token: 'expired', expires_at: 1 })],
  ['만료 시각 누락', JSON.stringify({ access_token: 'invalid' })],
]) {
  test(`복원할 수 없는 세션을 정리하고 API를 호출하지 않는다: ${name}`, async () => {
    if (saved !== null) window.sessionStorage.setItem(sessionKey, saved)
    const request = mock.method(globalThis, 'fetch')
    await restoreSession()
    assert.equal(request.mock.callCount(), 0)
    assert.equal(currentUser.value, null)
    assert.equal(getAccessToken(), null)
    assert.equal(window.sessionStorage.getItem(sessionKey), null)
  })
}

for (const status of [401, 503]) {
  test(`${status} 복원 실패 시 로그인 상태와 저장된 토큰을 정리한다`, async () => {
    saveToken()
    mock.method(globalThis, 'fetch', async () => Response.json({ error: {} }, { status }))
    await restoreSession()
    assert.equal(currentUser.value, null)
    assert.equal(getAccessToken(), null)
    assert.equal(window.sessionStorage.getItem(sessionKey), null)
    assert.equal(isRestoringSession.value, false)
  })
}

test('로그아웃 이후 늦게 도착한 복원 응답이 세션을 되살리지 않는다', async () => {
  saveToken()
  let resolveRequest
  mock.method(globalThis, 'fetch', () => new Promise((resolve) => { resolveRequest = resolve }))
  const restoring = restoreSession()
  assert.equal(isRestoringSession.value, true)
  signOut()
  resolveRequest(Response.json(user))
  await restoring
  assert.equal(currentUser.value, null)
  assert.equal(getAccessToken(), null)
})

test('새 로그인 후 도착한 이전 복원 실패가 새 세션을 지우지 않는다', async () => {
  saveToken()
  let resolveRequest
  mock.method(globalThis, 'fetch', () => new Promise((resolve) => { resolveRequest = resolve }))
  const restoring = restoreSession()
  const nextAuth = { ...auth, access_token: 'new-token', user: { ...user, login_id: 'next' } }
  startSession(nextAuth)
  resolveRequest(Response.json({ error: {} }, { status: 401 }))
  await restoring
  assert.equal(getAccessToken(), nextAuth.access_token)
  assert.deepEqual(currentUser.value, nextAuth.user)
})

test('만료된 토큰은 반환하지 않고 계정 정보를 정리한다', () => {
  startSession(auth)
  const saved = JSON.parse(window.sessionStorage.getItem(sessionKey))
  mock.method(Date, 'now', () => saved.expires_at + 1)
  assert.equal(getAccessToken(), null)
  assert.equal(currentUser.value, null)
  assert.equal(window.sessionStorage.getItem(sessionKey), null)
})

test('만료 타이머가 호출되면 화면의 로그인 상태도 정리한다', () => {
  let onExpiry
  mock.method(globalThis, 'setTimeout', (callback) => {
    onExpiry = callback
    return 0
  })
  startSession(auth)
  const saved = JSON.parse(window.sessionStorage.getItem(sessionKey))
  mock.method(Date, 'now', () => saved.expires_at)
  onExpiry()
  assert.equal(currentUser.value, null)
  assert.equal(window.sessionStorage.getItem(sessionKey), null)
})

test('로그아웃 시 계정과 토큰을 지우고 기억한 아이디는 보존한다', () => {
  startSession(auth)
  rememberLoginId('existing')
  signOut()
  assert.equal(currentUser.value, null)
  assert.equal(getAccessToken(), null)
  assert.equal(window.sessionStorage.getItem(sessionKey), null)
  assert.equal(getRememberedLoginId(), 'existing')
  assert.equal(window.localStorage.getItem(rememberedIdKey), 'existing')
  rememberLoginId('')
  assert.equal(getRememberedLoginId(), '')
  assert.equal(window.localStorage.getItem(rememberedIdKey), null)
})

test('저장소 접근이 제한되어도 현재 페이지의 로그인은 동작한다', () => {
  for (const kind of ['sessionStorage', 'localStorage']) {
    Object.defineProperty(window, kind, { get() { throw new Error('저장소 접근 차단') } })
  }
  startSession(auth)
  assert.deepEqual(currentUser.value, user)
  assert.equal(getAccessToken(), auth.access_token)
  assert.doesNotThrow(() => rememberLoginId('existing'))
  assert.equal(getRememberedLoginId(), '')
})
