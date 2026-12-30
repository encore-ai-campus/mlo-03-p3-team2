import test from 'node:test'
import assert from 'node:assert/strict'
import { sum, previousPeriod, dailySales, summarize, change, dashboard, sortedRows } from './analyticsMetrics.js'

const period = { start_date: '2026-01-01', end_date: '2026-01-03' }

test('직전 기간은 연도와 윤년 경계를 포함해 같은 일수다', () => {
  assert.deepEqual(previousPeriod(period), { start_date: '2025-12-29', end_date: '2025-12-31' })
  assert.equal(previousPeriod({ start_date: '2024-03-01', end_date: '2024-03-01' }).start_date, '2024-02-29')
})

test('빈 날, 수집 전, 실제 0과 합산', () => {
  assert.equal(sum([], 'n'), null)
  assert.equal(sum([{ n: null }], 'n'), null)
  const rows = [0, null, 2, 3].map((sales_amount, i) => ({
    metric_date: i ? period.end_date : period.start_date, sales_amount,
  }))
  assert.deepEqual(dailySales(rows, period).map(d => d.amount), [0, null, 5])
})

test('증감과 직전 값 0 처리', () => {
  assert.equal(change(2, null), null)
  assert.equal(change(2, 0), null)
  assert.equal(change(2, 4), -50)
  assert.equal(change(0, 2), -100)
})

test('채팅 수는 수집 전과 0건을 구분하고 수집된 값만 합산한다', () => {
  assert.equal(summarize([{ chat_count: null }]).chats, null)
  assert.equal(summarize([{ chat_count: null }, { chat_count: 0 }]).chats, 0)
  const rows = [{ chat_count: 2, sales_amount: 100 }, { chat_count: null }, { chat_count: 3, sold_quantity: 0 }]
  assert.deepEqual(summarize(rows), { amount: 100, quantity: 0, chats: 5, updated: null })
})

test('마지막 집계 시각은 시간대가 없으면 UTC로 읽고 가장 늦은 값을 사용한다', () => {
  const rows = ['2026-12-30T07:30:12', null, '2026-12-30T16:00:00+09:00']
    .map(gold_updated_at => ({ gold_updated_at }))
  assert.equal(summarize(rows).updated, Date.parse('2026-12-30T07:30:12Z'))
  assert.equal(summarize([{ gold_updated_at: null }]).updated, null)
})

test('KST 시작 경계, 역전 시간, 미종료, 목록 밖 결과와 상태', () => {
  const start = '2025-12-31T15:00:00'
  const end = '2026-01-01T00:01:00+09:00'
  const shows = [
    ['a', start, end], ['b', end, start], ['c', start], ['d', null],
    ['e', '2026-01-03T15:00:00Z', end], ['f', '2025-12-31T14:59:59Z', end],
    ['g', start], ['h', '2026-01-03T14:59:59Z', '2026-01-03T15:00:00Z'],
  ].map(([route_key, started_at, ended_at]) => ({ route_key, started_at, ended_at }))
  const rows = ['b', 'c', 'd', 'x', 'f'].map(broadcast_key => ({ broadcast_key }))
  const result = dashboard(rows, shows, period)
  assert.equal(result.count, 3)
  assert.equal(result.duration, 61000)
  assert.deepEqual(Object.fromEntries(result.table.map(r => [r.title, r.status])), {
    a: '집계 전', b: '집계완료', c: '방송 중', d: '방송 전', x: '집계완료',
    f: '집계완료', g: '방송 중', h: '집계 전',
  })
  assert.equal(dashboard(rows, shows, { ...period, broadcast_key: 'x' }).table.length, 1)
})

test('양방향 정렬에서 빈 값은 마지막이고 원본은 유지된다', () => {
  const rows = [null, 0, 3, ''].map(n => ({ n }))
  assert.deepEqual(sortedRows(rows, 'n', true).map(r => r.n), [3, 0, null, ''])
  assert.deepEqual(sortedRows(rows, 'n', false).map(r => r.n), [0, 3, null, ''])
  assert.equal(rows[0].n, null)
})
