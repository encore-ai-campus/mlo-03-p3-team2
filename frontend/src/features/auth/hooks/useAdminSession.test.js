import assert from 'node:assert/strict'
import { test } from 'node:test'
import { readSession, saveSession } from '../data/session.js'
import { isSending } from '../../live/hooks/useSending.js'

globalThis.window = { location: { hostname: 'admin.enshora.kro.kr' } }
const { expireSession, needsLogin } = await import('./useAdminSession.js')

for (const sending of [true, false]) {
  test(sending ? '송출 중 만료되면 현재 화면에서 재로그인을 요청한다' : '송출 중이 아니면 로그인 화면으로 이동한다', (t) => {
    const storage = new Map()
    globalThis.sessionStorage = {
      getItem: (key) => storage.get(key) ?? null,
      setItem: (key, value) => storage.set(key, value),
      removeItem: (key) => storage.delete(key),
    }
    saveSession({ access_token: 'test-token', user: { login_id: 'admin' }, expires_at: Date.now() + 60000 })
    isSending.value = sending
    needsLogin.value = false
    const router = { replace: t.mock.fn() }

    expireSession(router)

    assert.equal(storage.size, 0)
    assert.equal(readSession(), null)
    assert.equal(needsLogin.value, sending)
    assert.deepEqual(router.replace.mock.calls.map(call => call.arguments), sending ? [] : [[{ name: 'admin-login' }]])
  })
}
