import test from 'node:test'
import assert from 'node:assert/strict'
import { fetchAdminSecurityOverview } from './security.js'

const session = { access_token: 'test', user: { login_id: 'test' }, expires_at: Date.now() + 60000 }
globalThis.sessionStorage = { getItem: () => JSON.stringify(session) }

test('보안 관제 요청에 인증과 선택한 기간만 전달한다', async t => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json({ summary: { total_alerts: 0 } }))
  const { signal } = new AbortController()
  await fetchAdminSecurityOverview()
  await fetchAdminSecurityOverview({ startDate: '2026-01-01', endDate: '2026-01-07', signal })
  await fetchAdminSecurityOverview({ endDate: '2026-01-31' })
  const path = '/api/admin/security/overview'
  assert.deepEqual(fetch.mock.calls.map(call => call.arguments[0]), [
    path, path + '?start_date=2026-01-01&end_date=2026-01-07', path + '?end_date=2026-01-31',
  ])
  assert.equal(fetch.mock.calls[0].arguments[1].headers.Authorization, 'Bearer test')
  assert.equal(fetch.mock.calls[1].arguments[1].signal, signal)
})

test('보안 관제 HTTP 상태와 연결 오류를 그대로 전달한다', async t => {
  const fetch = t.mock.method(globalThis, 'fetch')
  for (const status of [404, 503]) {
    fetch.mock.mockImplementationOnce(async () => new Response('', { status }))
    await assert.rejects(fetchAdminSecurityOverview(), { status })
  }
  const failure = new TypeError('연결 실패')
  fetch.mock.mockImplementationOnce(async () => { throw failure })
  await assert.rejects(fetchAdminSecurityOverview(), error => error === failure)
})
