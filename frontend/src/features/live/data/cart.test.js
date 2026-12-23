import assert from 'node:assert/strict'
import { test } from 'node:test'
import { clampQuantity } from './cart.js'

test('수량을 1~99로 제한한다', () => {
  assert.deepEqual([0, 5, 100].map(clampQuantity), [1, 5, 99])
})
