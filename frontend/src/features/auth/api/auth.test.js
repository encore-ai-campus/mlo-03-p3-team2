import assert from 'node:assert/strict'
import { test } from 'node:test'

globalThis.window = { location: { hostname: 'admin.enshora.kro.kr' } }
globalThis.sessionStorage = {
  getItem: () => JSON.stringify({
    access_token: 'test-token',
    expires_at: Date.now() + 10000,
    user: { login_id: 'existing-admin' },
  }),
}
const { fetchMe, login, signup } = await import('./auth.js')

test('관리자 계정 추가에는 현재 관리자 세션의 토큰을 사용한다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => (
    Response.json({ role: 'admin' }, { status: 201 })
  ))
  const account = { login_id: 'admin-test', email: 'test@example.com', password: 'test-password' }
  const result = await signup(account)
  const [path, options] = fetch.mock.calls[0].arguments

  assert.equal(result.role, 'admin')
  assert.equal(path, '/api/admin/signup')
  assert.deepEqual(options.headers, {
    'Content-Type': 'application/json',
    Authorization: 'Bearer test-token',
  })
  assert.deepEqual(JSON.parse(options.body), account)
})

test('세션이 없으면 관리자 계정 추가 요청을 보내지 않는다', (t) => {
  t.mock.method(globalThis.sessionStorage, 'getItem', () => null)
  const fetch = t.mock.method(globalThis, 'fetch')
  assert.throws(() => signup({
    login_id: 'new-admin', email: 'admin@example.com', password: 'test-password',
  }), /관리자 로그인이 필요합니다/)
  assert.equal(fetch.mock.callCount(), 0)
})

test('관리자 로그인과 권한 확인은 관리자 API를 사용한다', async (t) => {
  const user = { login_id: 'admin-test', role: 'admin' }
  const fetch = t.mock.method(globalThis, 'fetch', async (path) => (
    path === '/api/admin' ? Response.json({
      access_token: 'test-token',
      expires_in: 120,
      user,
    }) : Response.json(user)
  ))

  const result = await login({ login_id: user.login_id, password: 'test-password' })
  const { data } = await fetchMe(result.access_token)
  const [loginRequest, meRequest] = fetch.mock.calls

  assert.deepEqual(data, user)
  assert.equal(loginRequest.arguments[0], '/api/admin')
  assert.equal(meRequest.arguments[0], '/api/admin/me')
  assert.equal(meRequest.arguments[1].headers.Authorization, 'Bearer test-token')
})
