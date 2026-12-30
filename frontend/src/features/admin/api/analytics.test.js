import test from 'node:test'
import assert from 'node:assert/strict'
import { fetchAllAnalyticsResults, fetchAllBroadcasts } from './analytics.js'

const session = { access_token: 'test', user: { login_id: 'test' }, expires_at: Date.now() + 60000 }
globalThis.sessionStorage = { getItem: () => JSON.stringify(session) }
const filters = { start_date: '2026-01-01', end_date: '2026-01-02', broadcast_key: 'a' }

test('두 API 모두 끝까지 커서와 요청 취소 신호를 전달한다', async t => {
  const { signal } = new AbortController()
  const fetch = t.mock.method(globalThis, 'fetch', async (path, options) => {
    const url = new URL(path, 'http://localhost')
    const params = url.searchParams
    assert.equal(options.signal, signal)
    assert.equal(params.get('limit'), '100')
    if (url.pathname === '/api/admin/analytics/results') {
      for (const [key, value] of Object.entries(filters)) assert.equal(params.get(key), value)
    } else assert.equal(url.pathname, '/api/admin/broadcasts')
    const id = Number(params.get('after_id'))
    const item = url.pathname.endsWith('/results') ? { chat_count: id === 0 ? null : 0 } : id
    return Response.json({ items: [item], next_after_id: id === 0 ? 42 : null })
  })
  assert.deepEqual(await fetchAllAnalyticsResults(filters, signal), [{ chat_count: null }, { chat_count: 0 }])
  assert.deepEqual(await fetchAllBroadcasts(signal), [0, 42])
  assert.equal(fetch.mock.callCount(), 4)
})

test('멈춘 커서를 거부한다', async t => {
  t.mock.method(globalThis, 'fetch', async () => Response.json({ items: [], next_after_id: 0 }))
  await assert.rejects(fetchAllBroadcasts(), /커서/)
})

test('두 번째 페이지 실패 시 일부 결과를 반환하지 않는다', async t => {
  t.mock.method(globalThis, 'fetch', async path => path.includes('after_id=0')
    ? Response.json({ items: [1], next_after_id: 1 })
    : Response.json({ error: { message: '실패' } }, { status: 500 }))
  await assert.rejects(fetchAllAnalyticsResults(filters), /실패/)
})
