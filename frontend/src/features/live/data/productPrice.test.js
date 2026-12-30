import assert from 'node:assert/strict'
import test from 'node:test'
import { priceInfo } from './productPrice.js'

test('할인 상품은 할인율과 정가를 함께 돌려준다', () => {
  assert.deepEqual(
    priceInfo({ sale_price: 89100, list_price: 99000, discount_rate: 10 }),
    { price: 89100, rate: 10, original: 99000 },
  )
})

test('할인이 없으면 판매가만 돌려준다', () => {
  const plain = { price: 5000, rate: null, original: null }
  assert.deepEqual(priceInfo({ price: 5000, list_price: 5000, discount_rate: 0 }), plain)
  assert.deepEqual(priceInfo({ price: 5000 }), plain)
  // 할인율이 있어도 판매가가 정가와 같으면 깎인 것처럼 보이지 않게 한다.
  assert.deepEqual(priceInfo({ price: 5000, list_price: 5000, discount_rate: 5 }), plain)
})

test('판매가 0원을 정가로 바꾸지 않는다', () => {
  assert.deepEqual(
    priceInfo({ sale_price: 0, list_price: 1000, discount_rate: 100 }),
    { price: 0, rate: 100, original: 1000 },
  )
})
