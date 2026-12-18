import assert from 'node:assert/strict'
import { afterEach, mock, test } from 'node:test'
import { getCurrentUser, login } from './login.js'

const payload = { login_id: 'existing', password: ' password-123! ' }
const user = { id: 1, login_id: 'existing', role: 'user', is_active: true }
const auth = { access_token: 'test-token', token_type: 'bearer', expires_in: 60, user }

afterEach(() => mock.restoreAll())

test('일반 로그인 API에 계약 필드만 전송하고 토큰 응답을 반환한다', async () => {
  const request = mock.method(globalThis, 'fetch', async () => Response.json(auth))

  assert.deepEqual(await login({ ...payload, rememberId: true, role: 'admin' }), auth)
  const [url, options] = request.mock.calls[0].arguments
  assert.equal(url, '/api/login')
  assert.equal(options.method, 'POST')
  assert.equal(options.headers['Content-Type'], 'application/json')
  assert.equal(options.cache, 'no-store')
  assert.deepEqual(JSON.parse(options.body), payload)
})

for (const [status, code, message] of [
  [401, 'INVALID_CREDENTIALS', '아이디 또는 비밀번호를 확인해 주세요.'],
  [422, 'VALIDATION_ERROR', '요청 항목과 입력 형식을 확인해 주세요.'],
  [503, 'DATABASE_UNAVAILABLE', 'DB 요청을 처리할 수 없습니다.'],
]) {
  test(`${status} 로그인 실패 시 서버의 오류 메시지를 전달한다`, async () => {
    mock.method(globalThis, 'fetch', async () =>
      Response.json({ error: { code, message } }, { status }),
    )
    await assert.rejects(login(payload), { message })
  })
}

test('연결 오류를 로그인 성공으로 처리하지 않는다', async () => {
  mock.method(globalThis, 'fetch', async () => {
    throw new TypeError('Failed to fetch')
  })
  await assert.rejects(login(payload), /서버에 연결할 수 없습니다/)
})

test('HTML 프록시 오류를 처리한다', async () => {
  mock.method(globalThis, 'fetch', async () => new Response('Bad Gateway', { status: 502 }))
  await assert.rejects(login(payload), /로그인 요청을 처리하지 못했습니다/)
})

test('HTML 페이지가 200으로 반환되어도 로그인으로 처리하지 않는다', async () => {
  mock.method(globalThis, 'fetch', async () => new Response('<html>SPA</html>'))
  await assert.rejects(login(payload), /로그인 결과를 확인할 수 없습니다/)
})

for (const [name, body] of [
  ['빈 응답', null],
  ['토큰 누락', { ...auth, access_token: '' }],
  ['토큰 종류 오류', { ...auth, token_type: 'other' }],
  ['만료 응답', { ...auth, expires_in: 0 }],
  ['만료 시각 누락', { ...auth, expires_in: null }],
  ['계정 누락', { ...auth, user: null }],
  ['관리자 계정', { ...auth, user: { ...user, role: 'admin' } }],
  ['비활성 계정', { ...auth, user: { ...user, is_active: false } }],
]) {
  test(`200이어도 유효한 일반 로그인 결과가 아니면 거부한다: ${name}`, async () => {
    mock.method(globalThis, 'fetch', async () => Response.json(body))
    await assert.rejects(login(payload), /로그인 결과를 확인할 수 없습니다/)
  })
}

test('현재 계정 조회에 Bearer 토큰을 사용한다', async () => {
  const request = mock.method(globalThis, 'fetch', async () => Response.json(user))
  assert.deepEqual(await getCurrentUser('test-token'), user)
  const [url, options] = request.mock.calls[0].arguments
  assert.equal(url, '/api/me')
  assert.equal(options.headers.Authorization, 'Bearer test-token')
  assert.equal(options.body, undefined)
})

test('현재 계정 조회에서 유효하지 않은 계정을 거부한다', async () => {
  mock.method(globalThis, 'fetch', async () => Response.json({ ...user, is_active: false }))
  await assert.rejects(getCurrentUser('test-token'), /유효한 로그인 정보/)
})
