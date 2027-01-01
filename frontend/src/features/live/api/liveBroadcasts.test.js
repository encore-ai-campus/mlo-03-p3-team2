import assert from 'node:assert/strict'
import { test } from 'node:test'
import { fetchLiveBroadcasts, recordWatch } from './liveBroadcasts.js'

test('홈은 진행 중인 방송만 최대 100개 요청한다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json({ items: [] }))
  await fetchLiveBroadcasts()
  assert.equal(fetch.mock.calls[0].arguments[0], '/api/live/broadcasts?is_live=true&limit=100')
})

function mockStorage(t) {
  const items = new Map()
  const original = Object.getOwnPropertyDescriptor(globalThis, 'localStorage')
  Object.defineProperty(globalThis, 'localStorage', {
    configurable: true,
    value: { getItem: (key) => items.get(key) ?? null, setItem: (key, id) => items.set(key, id) },
  })
  t.after(() => {
    if (original) Object.defineProperty(globalThis, 'localStorage', original)
    else delete globalThis.localStorage
  })
}

test('시청 기록은 같은 브라우저 ID를 계속 보낸다', async (t) => {
  mockStorage(t)
  const fetch = t.mock.method(globalThis, 'fetch', async () => new Response(null, { status: 204 }))
  await recordWatch('a/1')
  await recordWatch('b')
  const [[path, options], [, second]] = fetch.mock.calls.map((call) => call.arguments)
  assert.equal(path, '/api/live/broadcasts/a%2F1/watches')
  assert.equal(options.method, 'POST')
  assert.match(JSON.parse(options.body).browser_id, /^[0-9a-f-]{36}$/)
  assert.equal(options.body, second.body)
})

test('시청 기록에 실패해도 오류를 던지지 않는다', async (t) => {
  mockStorage(t)
  t.mock.method(globalThis, 'fetch', async () => { throw new TypeError('연결 실패') })
  await recordWatch('a')
})
