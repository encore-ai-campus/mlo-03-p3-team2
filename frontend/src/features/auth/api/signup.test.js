import assert from 'node:assert/strict'
import { afterEach, mock, test } from 'node:test'
import { signup } from './signup.js'

const payload = {
  login_id: 'new-user',
  email: 'new@example.com',
  password: ' password-123! ',
}

afterEach(() => mock.restoreAll())

test('회원가입 API에 계약 필드만 전송하고 201 계정 응답을 반환한다', async () => {
  const user = { id: 3, login_id: payload.login_id, email: payload.email, role: 'user' }
  const request = mock.method(globalThis, 'fetch', async () =>
    Response.json(user, { status: 201 }),
  )

  const result = await signup({ ...payload, passwordConfirm: payload.password, role: 'admin' })
  assert.deepEqual(result, user)
  const [url, options] = request.mock.calls[0].arguments
  assert.equal(url, '/api/signup')
  assert.equal(options.method, 'POST')
  assert.equal(options.headers['Content-Type'], 'application/json')
  assert.deepEqual(JSON.parse(options.body), payload)
})

for (const [status, code, message] of [
  [409, 'ACCOUNT_ALREADY_EXISTS', '이미 사용 중인 아이디 또는 이메일입니다.'],
  [422, 'VALIDATION_ERROR', '요청 항목과 입력 형식을 확인해 주세요.'],
  [503, 'DATABASE_UNAVAILABLE', 'DB 요청을 처리할 수 없습니다.'],
]) {
  test(`${status} 오류를 가입 성공으로 처리하지 않고 서버 메시지를 전달한다`, async () => {
    mock.method(globalThis, 'fetch', async () =>
      Response.json({ error: { code, message } }, { status }),
    )

    await assert.rejects(signup(payload), { message })
  })
}

test('네트워크 연결 실패를 재시도 가능한 오류로 표시한다', async () => {
  mock.method(globalThis, 'fetch', async () => {
    throw new TypeError('Failed to fetch')
  })

  await assert.rejects(signup(payload), /서버에 연결할 수 없습니다/)
})

test('프록시가 반환한 HTML 오류 응답을 처리한다', async () => {
  mock.method(globalThis, 'fetch', async () =>
    new Response('<html>Bad Gateway</html>', { status: 502 }),
  )

  await assert.rejects(signup(payload), /회원가입 요청을 처리하지 못했습니다/)
})

for (const [status, body] of [
  [200, { id: 3, login_id: 'new-user' }],
  [201, {}],
  [201, null],
]) {
  test(`계정 생성이 확인되지 않은 응답(${status}, ${JSON.stringify(body)})은 거부한다`, async () => {
    mock.method(globalThis, 'fetch', async () => Response.json(body, { status }))

    await assert.rejects(signup(payload))
  })
}
