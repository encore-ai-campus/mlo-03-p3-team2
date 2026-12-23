import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  broadcasts, findBroadcast, findBroadcastByRoute,
} from './broadcastCatalog.js'

test('경로 번호와 기존 ID로 같은 방송을 찾는다', () => {
  assert.equal(findBroadcastByRoute('101'), findBroadcast('l1'))
  assert.equal(findBroadcastByRoute(402).type, 'replay')
  assert.equal(findBroadcastByRoute('201'), undefined)
  assert.equal(findBroadcastByRoute('999'), undefined)
  for (const [type, items] of Object.entries(broadcasts)) {
    assert.ok(items.length > 0)
    assert.ok(items.every((item) => item.type === type))
  }
})
