import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import { readSession, saveSession } from './session.js'

const values = new Map()
globalThis.sessionStorage = {
  getItem: (key) => values.get(key) ?? null,
  setItem: (key, value) => values.set(key, value),
  removeItem: (key) => values.delete(key),
}
const session = { access_token: 'test-token', expires_at: 2000, user: { login_id: 'tester' } }

beforeEach(() => values.clear())

test('유효한 세션을 그대로 읽는다', () => {
  saveSession(session)
  assert.deepEqual(readSession(1999), session)
})

test('만료되거나 형식이 잘못된 세션은 지운다', () => {
  for (const invalid of [
    session,
    { ...session, expires_at: '9999' },
    { ...session, access_token: '' },
    { ...session, user: {} },
  ]) {
    saveSession(invalid)
    assert.equal(readSession(2000), null)
    assert.equal(values.size, 0)
  }
  values.set('enshora.auth', '{')
  assert.equal(readSession(0), null)
  assert.equal(values.size, 0)
})
