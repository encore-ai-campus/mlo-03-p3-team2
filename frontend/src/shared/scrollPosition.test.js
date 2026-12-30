import assert from 'node:assert/strict'
import { getEventListeners } from 'node:events'
import { test } from 'node:test'
import { restorePosition } from './scrollPosition.js'

test('저장 위치 복원과 대기 취소', async (t) => {
  t.mock.timers.enable({ apis: ['setInterval', 'setTimeout'] })
  globalThis.window = new EventTarget()
  window.innerHeight = 600
  globalThis.document = { documentElement: { scrollHeight: 900 } }
  t.after(() => {
    delete globalThis.window
    delete globalThis.document
  })

  const position = { left: 20, top: 300 }
  const controller = new AbortController()
  const restore = () => restorePosition(position, controller.signal)
  assert.equal(restore(), position)

  document.documentElement.scrollHeight = 600
  const pending = restore()
  t.mock.timers.tick(100)
  document.documentElement.scrollHeight = 900
  t.mock.timers.tick(50)
  assert.equal(await pending, position)

  document.documentElement.scrollHeight = 600
  const timeout = restore()
  t.mock.timers.tick(3000)
  assert.equal(await timeout, position)

  for (const type of ['wheel', 'touchmove', 'pointerdown', 'keydown']) {
    const waiting = restore()
    t.mock.timers.tick(2999)
    window.dispatchEvent(new Event(type))
    assert.equal(await waiting, false)
    assert.equal(getEventListeners(window, type).length, 0)
  }

  const leaving = restore()
  controller.abort()
  assert.equal(await leaving, false)
  assert.equal(getEventListeners(controller.signal, 'abort').length, 0)
})
