import assert from 'node:assert/strict'
import { test } from 'node:test'

globalThis.window = { location: { hostname: 'admin.enshora.kro.kr' } }
const { fetchMe, login, signup } = await import('./auth.js')

test('관리자 세션 없이 가입하고 가입키는 요청 헤더에만 보낸다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => (
    Response.json({ role: 'admin' }, { status: 201 })
  ))
  const account = { login_id: 'admin-test', email: 'test@example.com', password: 'test-password' }
  const result = await signup({ ...account, admin_signup_key: 'test-signup-key' })
  const [path, options] = fetch.mock.calls[0].arguments

  assert.equal(result.role, 'admin')
  assert.equal(path, '/api/admin/signup')
  assert.deepEqual(options.headers, {
    'Content-Type': 'application/json',
    'X-Admin-Signup-Key': 'test-signup-key',
  })
  assert.deepEqual(JSON.parse(options.body), account)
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
