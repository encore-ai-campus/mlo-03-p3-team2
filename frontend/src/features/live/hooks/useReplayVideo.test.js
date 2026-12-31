import assert from 'node:assert/strict'
import { test } from 'node:test'
import { useReplayVideo } from './useReplayVideo.js'

test('다시보기는 첫 재생에만 조회수를 기록하고 응답값을 반영한다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json({ view_count: 12 }))
  const item = { type: 'replay', routeId: 'replay+a', views: 5 }
  const { listeners } = useReplayVideo(item, () => null)

  const first = listeners.playing()
  await listeners.playing()
  await first
  assert.equal(item.views, 12)
  await listeners.playing()
  assert.equal(fetch.mock.callCount(), 1)
  const [url, options] = fetch.mock.calls[0].arguments
  assert.equal(url, '/api/video/replays/replay%2Ba/views')
  assert.equal(options.method, 'POST')
})

test('숏클립은 조회수를 기록하지 않는다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => new Response())
  const { listeners } = useReplayVideo({ type: 'clip' }, () => null)
  await listeners.playing()
  assert.equal(fetch.mock.callCount(), 0)
})

test('조회수 기록에 실패해도 기존 조회수를 유지하고 재시도하지 않는다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => { throw new Error('offline') })
  const item = { type: 'replay', routeId: 'replay-a', views: 5 }
  const { listeners } = useReplayVideo(item, () => null)
  await listeners.playing()
  await listeners.playing()
  assert.equal(fetch.mock.callCount(), 1)
  assert.equal(item.views, 5)
})
