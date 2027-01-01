import assert from 'node:assert/strict'
import { test } from 'node:test'
import { omniUrl } from './omni.js'

const page = encodeURIComponent('상품 상세')

test('기본 OMNI 쇼핑몰의 상품 상세 주소를 만든다', () => {
  assert.equal(omniUrl({ product_key: 'omni-1' }), `https://www.omni.o-r.kr/?page=${page}&id=1`)
})

test('쇼핑몰 주소 끝의 슬래시를 제거한다', () => {
  assert.equal(
    omniUrl({ product_key: 'omni-42' }, 'https://shop.example///'),
    `https://shop.example/?page=${page}&id=42`,
  )
})

test('쇼핑몰 주소가 빈 문자열이면 연동을 끈다', () => {
  assert.equal(omniUrl({ product_key: 'omni-1' }, ''), null)
})

test('OMNI 상품 키가 유효하지 않으면 주소를 만들지 않는다', () => {
  for (const product_key of ['demo-1', 'omni-0', 'omni-abc', 'omni-01', null]) {
    assert.equal(omniUrl({ product_key }), null)
  }
  assert.equal(omniUrl(null), null)
})
