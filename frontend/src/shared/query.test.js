import assert from 'node:assert/strict'
import { test } from 'node:test'
import { legacySearchQuery } from './query.js'

test('예전 검색 주소의 검색어를 한 번만 디코딩한다', () => {
  assert.equal(legacySearchQuery('/#/search?q=C%2B%2B'), 'C++')
  assert.equal(legacySearchQuery('/#/search?q=A%26B'), 'A&B')
  assert.equal(legacySearchQuery('/#search?q=%ED%86%A0%EB%A7%88%ED%86%A0'), '토마토')
  assert.equal(legacySearchQuery('/#/search'), '')
})

test('예전 검색 주소가 아니면 null을 반환한다', () => {
  for (const path of ['/', '/#live', '/search?q=a', '/live/101#/search?q=a']) {
    assert.equal(legacySearchQuery(path), null)
  }
})
