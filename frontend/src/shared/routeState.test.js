import assert from 'node:assert/strict'
import test from 'node:test'
import {
  changeQuery, closeOverlay, consumeKeepScroll, keepsScrollRestoration,
  overlayBackStep, pageCount, playerOrigin, queryLocation,
} from './routeState.js'

test('쿼리만 바꾸고 빈 값은 제거한다', () => {
  const route = { path: '/', hash: '#clip', query: { category: 'food', q: ['a', 'b'], tab: 'notice', cart: '1' } }
  assert.deepEqual(queryLocation(route, { category: '', tab: null, cart: undefined, sheet: 1 }), {
    path: '/', hash: '#clip', query: { q: ['a', 'b'], sheet: 1 },
  })
  assert.equal(route.query.cart, '1')
})

test('플레이어에 들어온 위치를 이어 주고 플레이어끼리 이동한 기록은 출발점으로 쓰지 않는다', () => {
  assert.equal(playerOrigin('/shorts/2', { position: 5, back: '/?category=food#clip' }), 4)
  assert.equal(playerOrigin('/shorts/2', { position: 8, back: '/shorts/1', playerFrom: 4 }), 4)
  assert.equal(playerOrigin('/shorts/2', { position: 8, back: '/shorts/1' }), undefined)
  assert.equal(playerOrigin('/search', { position: 8, playerFrom: 4 }), undefined)
})

test('더보기 복원 횟수는 1~10 범위의 정수로 읽는다', () => {
  assert.equal(pageCount(['3', '4']), 3)
  assert.equal(pageCount('200'), 10)
  assert.equal(pageCount('-2'), 1)
  assert.equal(pageCount('2.5'), 1)
  assert.equal(pageCount('invalid'), 1)
})

test('팝업을 연 위치가 현재 기록보다 앞일 때만 사용한다', () => {
  assert.equal(overlayBackStep({ position: 8, overlayFrom: 5 }), -3)
  assert.equal(overlayBackStep({ position: 8, overlayFrom: 8 }), 0)
  assert.equal(overlayBackStep({ position: 8, overlayFrom: null }), 0)
})

test('같은 주소는 건너뛰고 팝업 표시와 스크롤 유지 요청은 이동할 때만 보낸다', async (t) => {
  const route = { path: '/live/a', query: {}, hash: '', fullPath: '/live/a' }
  const moves = []
  const router = {
    currentRoute: { value: route },
    resolve: ({ query }) => ({ fullPath: query.cart ? '/live/a?cart=1' : '/live/a' }),
    push: (target) => {
      moves.push(target)
      assert.equal(consumeKeepScroll({ fullPath: route.fullPath }), false)
      assert.equal(consumeKeepScroll({ fullPath: '/live/a?cart=1' }), true)
      assert.equal(consumeKeepScroll({ fullPath: '/live/a?cart=1' }), false)
    },
  }
  globalThis.window = { history: { state: { position: 4, back: '/#live' } } }
  t.after(() => { delete globalThis.window })
  await changeQuery(router, { cart: null })
  await closeOverlay(router, ['cart'])
  assert.equal(moves.length, 0)
  await changeQuery(router, { cart: '1' }, { overlay: true })
  assert.deepEqual(moves[0].state, { playerFrom: 3, overlayFrom: 4 })
})

test('이동이 성공하면 스크롤 유지 요청을 남기고 실패하면 지운다', async (t) => {
  const target = { fullPath: '/?sort=views' }
  const router = {
    currentRoute: { value: { path: '/', query: {}, fullPath: '/' } },
    resolve: () => target,
    push: async () => undefined,
  }
  globalThis.window = { history: { state: {} } }
  t.after(() => { delete globalThis.window })

  await changeQuery(router, { sort: 'views' })
  assert.equal(keepsScrollRestoration(target), false)
  assert.equal(consumeKeepScroll(target), true)
  assert.equal(consumeKeepScroll(target), false)

  router.replace = async () => undefined
  await changeQuery(router, { sort: 'views' }, { replace: true, restoreScroll: true })
  assert.equal(keepsScrollRestoration(target), true)
  assert.equal(consumeKeepScroll(target), true)
  assert.equal(keepsScrollRestoration(target), false)

  const failure = new Error('이동 취소')
  router.replace = async () => failure
  assert.equal(await changeQuery(router, { sort: 'views' }, { replace: true }), failure)
  assert.equal(consumeKeepScroll(target), false)

  router.push = async () => { throw failure }
  await assert.rejects(changeQuery(router, { sort: 'views' }), failure)
  assert.equal(consumeKeepScroll(target), false)
})

test('팝업 연속 닫기는 이동이 끝날 때까지 한 번만 되돌린다', (t) => {
  const route = { path: '/live/a', query: { cart: '1' }, hash: '', fullPath: '/live/a?cart=1' }
  const moves = []
  let finish
  const router = {
    currentRoute: { value: route },
    resolve: () => ({ fullPath: '/live/a' }),
    afterEach: (callback) => {
      finish = callback
      return () => { finish = undefined }
    },
    go: (step) => moves.push(step),
    back: () => moves.push('back'),
  }
  const state = { position: 8, overlayFrom: 5, back: '/live/a?tab=notice' }
  globalThis.window = { history: { state } }
  t.after(() => { delete globalThis.window })
  closeOverlay(router, ['cart'])
  closeOverlay(router, ['cart'])
  assert.deepEqual(moves, [-3])
  finish()

  state.overlayFrom = null
  state.back = '/live/a'
  closeOverlay(router, ['cart'])
  assert.deepEqual(moves, [-3, 'back'])
  finish()
})

test('직접 연 팝업은 쿼리와 표시값만 지우고 현재 기록을 갱신한다', async (t) => {
  const route = { path: '/', query: { create: '1', q: '라이브' }, hash: '', fullPath: '/?create=1&q=라이브' }
  const moves = []
  const router = {
    currentRoute: { value: route },
    resolve: () => ({ fullPath: '/?q=라이브' }),
    replace: (target) => {
      moves.push(target)
      assert.equal(consumeKeepScroll({ fullPath: '/?q=라이브' }), true)
    },
  }
  globalThis.window = { history: { state: { position: 0 } } }
  t.after(() => { delete globalThis.window })
  await closeOverlay(router, ['create'])
  assert.deepEqual(moves, [{ path: '/', query: { q: '라이브' }, hash: '', state: { overlayFrom: null } }])
})
