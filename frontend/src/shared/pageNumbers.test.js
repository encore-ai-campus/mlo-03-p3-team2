import assert from 'node:assert/strict'
import test from 'node:test'
import { pageNumbers } from './pageNumbers.js'

test('페이지가 적으면 전체 번호를 표시한다', () => {
  assert.deepEqual(pageNumbers(2, 3), [1, 2, 3])
  assert.deepEqual(pageNumbers(1, 1), [1])
})

test('처음, 중간, 끝에서 현재 페이지 주변 번호를 최대 5개 표시한다', () => {
  assert.deepEqual(pageNumbers(1, 12), [1, 2, 3, 4, 5])
  assert.deepEqual(pageNumbers(6, 12), [4, 5, 6, 7, 8])
  assert.deepEqual(pageNumbers(12, 12), [8, 9, 10, 11, 12])
})
