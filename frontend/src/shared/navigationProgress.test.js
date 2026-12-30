import test from 'node:test'
import assert from 'node:assert/strict'
import { createProgress } from './navigationProgress.js'

test('같은 경로와 짧은 이동은 숨기고 마지막 이동만 표시한다', (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] })
  let visible
  const progress = createProgress((value) => { visible = value })
  const home = { path: '/' }
  const search = { path: '/search' }
  const orders = { path: '/orders' }

  progress.start({ ...home, hash: '#live', query: { q: 'a' } }, home)
  t.mock.timers.tick(300)
  assert.equal(visible, false)

  progress.start(search, home)
  t.mock.timers.tick(150)
  progress.start(orders, home)
  progress.finish(search)
  t.mock.timers.tick(199)
  assert.equal(visible, false)
  t.mock.timers.tick(1)
  assert.equal(visible, true)
  progress.finish(orders)
  assert.equal(visible, false)

  progress.start(search, home)
  progress.finish(search)
  t.mock.timers.tick(300)
  assert.equal(visible, false)
})
