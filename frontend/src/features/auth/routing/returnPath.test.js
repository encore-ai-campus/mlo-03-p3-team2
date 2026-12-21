import assert from 'node:assert/strict'
import test from 'node:test'
import { getReturnPath } from './returnPath.js'

test('앱 내부 경로는 그대로 돌려준다', () => {
  assert.equal(getReturnPath('/live/1'), '/live/1')
  assert.equal(getReturnPath('/shows?type=live'), '/shows?type=live')
})

test('비었거나 외부로 향하는 주소는 기본 경로로 바꾼다', () => {
  for (const value of [undefined, null, '', 'live/1', 'https://example.com', '//example.com', '/\\example.com']) {
    assert.equal(getReturnPath(value), '/')
  }
})

test('인증 화면으로 되돌아가지 않는다', () => {
  assert.equal(getReturnPath('/login'), '/')
  assert.equal(getReturnPath('/signup', '/shows'), '/shows')
})
