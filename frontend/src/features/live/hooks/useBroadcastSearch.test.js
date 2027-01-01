import assert from 'node:assert/strict'
import test from 'node:test'
import { effectScope } from 'vue'
import { recordSearch, searchProducts } from '../api/catalog.js'
import { normalizeSearchBroadcast, useBroadcastSearch } from './useBroadcastSearch.js'

const live = {
  id: 1, route_key: 'one', broadcast_type: 'live', title: '사과 방송',
  started_at: '2026-01-01T00:00:00Z',
}
const now = Date.parse('2026-01-02T00:00:00Z')

test('검색 이벤트는 UUID와 입력값을 별도 POST로 전송한다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => new Response(null, { status: 204 }))
  await recordSearch('사과')
  const [path, request] = fetch.mock.calls[0].arguments
  const { event_id, keyword } = JSON.parse(request.body)
  assert.equal(fetch.mock.callCount(), 1)
  assert.equal(path, '/api/search-events')
  assert.equal(request.method, 'POST')
  assert.equal(request.keepalive, true)
  assert.match(event_id, /^[a-f0-9-]{36}$/)
  assert.equal(keyword, '사과')
})

test('진행 중·상시·시작 전·종료 방송을 검색 카드 상태로 변환한다', () => {
  assert.equal(normalizeSearchBroadcast(live, now).type, 'live')
  assert.equal(normalizeSearchBroadcast({ ...live, started_at: null }, now).type, 'scheduled')
  assert.equal(normalizeSearchBroadcast({ ...live, started_at: '2026-01-03T00:00:00Z' }, now).type, 'scheduled')
  assert.equal(normalizeSearchBroadcast({
    ...live, started_at: null, video_url: '/media/live-loops/apple.mp4',
  }, now).type, 'live')

  const ended = { ...live, ended_at: '2026-01-01T00:01:30Z' }
  const replay = normalizeSearchBroadcast(ended, now)
  assert.equal(replay.type, 'replay')
  assert.equal(replay.routeType, 'live')
  assert.equal(replay.routeId, 'one')
  assert.equal(replay.aired, '1월 1일')
  assert.equal(replay.sec, 90)
  assert.equal(normalizeSearchBroadcast({ ...ended, duration_sec: 42 }, now).sec, 42)
  assert.equal(normalizeSearchBroadcast({ ...live, broadcast_type: 'replay' }, now).sec, 0)
})

test('검색에 페이지별 offset을 보내고 취소된 응답은 무시한다', async (t) => {
  const scope = effectScope()
  const { results, search } = scope.run(useBroadcastSearch)
  t.after(() => scope.stop())
  const requests = []
  t.mock.method(globalThis, 'fetch', (url, { signal }) => (
    new Promise((resolve) => requests.push({ url, signal, resolve }))
  ))

  const first = search('사과', 1)
  const second = search('사과', 2)
  const product = searchProducts('사과', 3)
  assert.deepEqual(requests.map(({ url }) => new URLSearchParams(url.split('?')[1]).get('offset')), ['0', '20', '40'])
  assert.equal(requests[0].signal.aborted, true)
  requests[2].resolve(Response.json({ items: [] }))
  requests[1].resolve(Response.json({ items: [{ ...live, id: 2 }], total_count: 21 }))
  await Promise.all([second, product])
  requests[0].resolve(Response.json({ items: [live], total_count: 21 }))
  await first
  assert.deepEqual(results.items.map(({ id }) => id), ['2'])
  assert.equal(results.totalCount, 21)
})
