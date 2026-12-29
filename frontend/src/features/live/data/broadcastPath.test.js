import assert from 'node:assert/strict'
import { test } from 'node:test'
import { broadcastPath } from './broadcastPath.js'

test('영상 종류에 맞는 화면 주소를 만든다', () => {
  assert.equal(broadcastPath('live', '115'), '/live/115')
  assert.equal(broadcastPath('clip', 'px-1'), '/shorts/px-1')
  assert.equal(broadcastPath('replay', '415'), '/replays/415')
})
