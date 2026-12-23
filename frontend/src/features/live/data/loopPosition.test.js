import assert from 'node:assert/strict'
import { test } from 'node:test'
import { loopDrift, loopPosition } from './loopPosition.js'

test('같은 시각에는 언제 접속해도 같은 위치이고 영상이 끝나면 처음으로 돌아간다', () => {
  assert.equal(loopPosition(25_000, 60), 25)
  assert.equal(loopPosition(85_000, 60), 25)
  assert.equal(loopPosition(60_000, 60), 0)
  assert.equal(loopPosition(1000, NaN), 0)
})

test('반복 지점을 지나도 실제로 벌어진 시간만 차이로 본다', () => {
  assert.equal(loopDrift(10, 14, 60), 4)
  assert.equal(loopDrift(59, 1, 60), 2)
  assert.equal(loopDrift(1, 59, 60), 2)
})
