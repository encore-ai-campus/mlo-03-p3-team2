import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import { createStoredLists } from './storedLists.js'

const values = new Map()
globalThis.localStorage = {
  getItem: (key) => values.get(key) ?? null,
  setItem: (key, value) => values.set(key, value),
}

function openTab() {
  const tab = { cart: [] }
  const list = { get: () => tab.cart, set: (value) => { tab.cart = value } }
  return Object.assign(tab, createStoredLists({ cart: list }))
}

beforeEach(() => values.clear())

test('다른 탭에서 저장한 항목을 유지하고 변경을 더한다', () => {
  const [first, second] = [openTab(), openTab()]
  second.update(() => second.cart.push('b'))
  first.update(() => first.cart.push('a'))
  assert.deepEqual(JSON.parse(values.get('cart')), ['b', 'a'])
  second.reload()
  assert.deepEqual(second.cart, ['b', 'a'])
})

test('저장된 값이 잘못되면 빈 목록으로 읽는다', () => {
  const tab = openTab()
  for (const invalid of ['{', '{}', 'null']) {
    values.set('cart', invalid)
    tab.reload()
    assert.deepEqual(tab.cart, [])
  }
})

test('저장할 수 없으면 현재 화면에서만 유지한다', (t) => {
  const deny = () => { throw new Error('denied') }
  for (const method of ['getItem', 'setItem']) {
    const denied = t.mock.method(globalThis.localStorage, method, deny)
    const tab = openTab()
    tab.update(() => tab.cart.push('a'))
    tab.update(() => tab.cart.push('b'))
    assert.deepEqual(tab.cart, ['a', 'b'])
    denied.mock.restore()
  }
})
