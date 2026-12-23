import assert from 'node:assert/strict'
import { test } from 'node:test'
import { clampQuantity, couponDiscount, salePrice } from './cart.js'

test('할인가를 10원 단위로 반올림한다', () => {
  assert.equal(salePrice({ price: 38000, discount: 45 }), 20900)
  assert.equal(salePrice({ price: 29900, discount: 35 }), 19440)
})

test('할인율이 없으면 원래 가격을 그대로 쓴다', () => {
  assert.equal(salePrice({ price: 5391 }), 5391)
})

test('수량을 1~99로 제한한다', () => {
  assert.deepEqual([0, 5, 100].map(clampQuantity), [1, 5, 99])
})

test('조건을 만족하는 쿠폰 중 할인액이 큰 것을 적용한다', () => {
  const both = new Set(['cp1', 'cp4'])
  assert.equal(couponDiscount(29990, both).amount, 0)
  assert.equal(couponDiscount(49990, both).amount, 5000)
  assert.equal(couponDiscount(60000, both).amount, 6000)
  assert.equal(couponDiscount(500000, both).amount, 20000)
  assert.equal(couponDiscount(500000, new Set()).amount, 0)
})
