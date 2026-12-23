import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  applyTempShorts, assignStartTimes, broadcasts, findBroadcast, findBroadcastByRoute, loadTempShorts,
} from './broadcastCatalog.js'

test('경로 번호와 기존 ID로 같은 방송을 찾는다', () => {
  assert.equal(findBroadcastByRoute('101'), findBroadcast('l1'))
  assert.equal(findBroadcastByRoute(402).type, 'replay')
  assert.equal(findBroadcastByRoute('999'), undefined)
  for (const [type, items] of Object.entries(broadcasts)) {
    assert.ok(items.length > 0)
    assert.ok(items.every((item) => item.type === type))
  }
})

test('쇼츠가 없거나 썸네일이 빠지면 기존 값을 유지한다', () => {
  const clips = [{ cover: 1 }, { cover: 2 }, { cover: 3, video: '/demo.mp4' }]
  applyTempShorts(clips, [])
  assert.deepEqual(clips, [{ cover: 1 }, { cover: 2 }, { cover: 3, video: '/demo.mp4' }])
  applyTempShorts(clips, [
    { video_url: '/1.mp4', thumbnail_url: '/1.jpg' },
    { video_url: '/2.mp4', thumbnail_url: null },
  ])
  assert.deepEqual(clips, [
    { cover: '/1.jpg', video: '/1.mp4' },
    { cover: 2, video: '/2.mp4' },
    { cover: 3, video: '/demo.mp4' },
  ])
})

test('쇼츠 요청이 실패하면 다음 방문에 다시 요청한다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => new Response(null, { status: 503 }))
  await loadTempShorts()
  await loadTempShorts()
  assert.equal(fetch.mock.callCount(), 2)
})

test('홈과 클립 상세가 한 번 요청한 쇼츠를 공유한다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json([
    { video_url: '/1.mp4' },
  ]))
  await Promise.all([loadTempShorts(), loadTempShorts()])
  await loadTempShorts()
  assert.equal(fetch.mock.callCount(), 1)
  assert.equal(findBroadcastByRoute('301').video, '/1.mp4')
})

test('예고 시각은 다음 정각부터 배정하고 새벽 시간을 건너뛴다', () => {
  const schedule = [{}, {}, {}, {}]
  assignStartTimes(schedule, new Date(2026, 11, 22, 21, 30))
  assert.deepEqual(
    schedule.map(({ startAt }) => startAt),
    [
      new Date(2026, 11, 22, 22, 0),
      new Date(2026, 11, 22, 23, 0),
      new Date(2026, 11, 23, 10, 0),
      new Date(2026, 11, 23, 11, 30),
    ].map(Number),
  )
})
