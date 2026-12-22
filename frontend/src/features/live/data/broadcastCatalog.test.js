import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  assignStartTimes, broadcasts, findBroadcast, findBroadcastByRoute,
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
