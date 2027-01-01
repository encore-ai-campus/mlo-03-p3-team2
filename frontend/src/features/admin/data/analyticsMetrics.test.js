import test from 'node:test'
import assert from 'node:assert/strict'
import { broadcastCell, broadcastStatsCards, broadcastStatsState, sum, previousPeriod, previousPeriodLabel, dailySales, summarize, change, dashboard, sortedRows, format, positiveCardsFirst } from './analyticsMetrics.js'

const period = { start_date: '2026-01-01', end_date: '2026-01-03' }

test('송출 전과 송출 중은 종료 방송 집계 기준을 적용하지 않는다', () => {
  const now = Date.parse('2026-01-02T12:00:00Z')
  assert.equal(broadcastStatsState(null, null, [], period, now), 'none')
  assert.equal(broadcastStatsState('2026-01-02T13:00:00', null, [], period, now), 'none')
  assert.equal(broadcastStatsState('2026-01-02T11:00:00', null, [], period, now), 'live')
})

test('현재 방송의 Gold 시각과 종료 후 2시간·24시간 경계를 확인한다', () => {
  const start = '2026-01-01T22:00:00Z'
  const end = '2026-01-02T09:00:00.123456+09:00'
  const endMs = Date.parse(end)
  const hour = 3600000
  const query = { ...period, broadcast_key: 'live-a' }
  const priorRows = [
    { broadcast_key: 'live-a', gold_updated_at: '2026-01-02T00:00:00.123455' },
    { broadcast_key: 'live-b', gold_updated_at: '2026-01-02T01:00:00' },
  ]
  assert.equal(broadcastStatsState(start, end, priorRows, query, endMs + 2 * hour - 1), 'interim')
  assert.equal(broadcastStatsState(start, end, priorRows, query, endMs + 2 * hour), 'late')
  assert.equal(broadcastStatsState(start, end, priorRows, query, endMs + 24 * hour), 'none')
  const rows = [...priorRows, { broadcast_key: 'live-a', gold_updated_at: '2026-01-02T00:00:00.123456' }]
  assert.equal(broadcastStatsState(start, end, rows, query, endMs + 24 * hour), 'done')
})

test('조회 기간은 UTC 날짜 대신 종료일의 KST 날짜로 판단한다', () => {
  const start = '2026-01-03T14:00:00Z'
  const end = '2026-01-03T15:00:00'
  const now = Date.parse('2026-01-03T16:00:00Z')
  assert.equal(broadcastStatsState(start, end, [], period, now), 'none')
  assert.equal(broadcastStatsState(start, end, [], { ...period, end_date: '2026-01-04' }, now), 'interim')
})

test('방송 통계 표시에서 미집계·조회 실패·실제 0을 구분한다', () => {
  const row = { likes: null, duration: null, updated: null, amount: 0 }
  assert.equal(broadcastCell(row, { key: 'likes' }), '미집계')
  assert.equal(broadcastCell(row, { key: 'duration', unit: '시간' }), '—')
  assert.equal(broadcastCell(row, { key: 'duration', unit: '시간' }, true), '조회 실패')
  assert.equal(broadcastCell(row, { key: 'updated' }), '수집 전')
  assert.equal(broadcastCell(row, { key: 'amount', unit: '원' }), '0원')
})

test('직전 기간은 연도와 윤년 경계를 포함해 같은 일수다', () => {
  assert.deepEqual(previousPeriod(period), { start_date: '2025-12-29', end_date: '2025-12-31' })
  assert.equal(previousPeriod({ start_date: '2024-03-01', end_date: '2024-03-01' }).start_date, '2024-02-29')
})

test('비교 기간 표기는 7일, 하루, 연말, 윤년 날짜를 월/일로 표시한다', () => {
  const cases = [
    ['2026-12-25', '2026-12-31', '12/18~12/24'],
    ['2026-07-02', '2026-07-02', '07/01~07/01'],
    ['2026-01-03', '2026-01-09', '12/27~01/02'],
    ['2024-03-01', '2024-03-07', '02/23~02/29'],
  ]
  for (const [start_date, end_date, expected] of cases) {
    assert.equal(previousPeriodLabel({ start_date, end_date }), `직전 기간(${expected}) 대비`)
  }
})

test('빈 날, 수집 전, 실제 0과 합산', () => {
  assert.equal(sum([], 'n'), null)
  assert.equal(sum([{ n: null }], 'n'), null)
  const rows = [0, null, 2, 3].map((sales_amount, i) => ({
    metric_date: i ? period.end_date : period.start_date, sales_amount,
  }))
  assert.deepEqual(dailySales(rows, period).map(d => d.amount), [0, null, 5])
})

test('전환율에서 시청 기록이 없는 방송의 주문을 제외한다', () => {
  const rows = [
    { broadcast_key: 'a', watch_count: 10, paid_order_count: 2 },
    { broadcast_key: 'b', watch_count: 30, paid_order_count: 2 },
    { broadcast_key: 'c', watch_count: 0, paid_order_count: 5 },
    { broadcast_key: 'd', watch_count: null, paid_order_count: 3 },
  ]
  assert.equal(summarize(rows).conversion, 10)
})

test('전환율에 같은 방송의 다른 날짜 주문을 포함하고 반올림하지 않는다', () => {
  const rows = [
    { broadcast_key: 'a', metric_date: period.start_date, watch_count: 3 },
    { broadcast_key: 'a', metric_date: period.end_date, paid_order_count: 1 },
  ]
  assert.equal(summarize(rows).conversion, 1 / 3 * 100)
})

test('전환율은 대상 방송이 없는 경우와 주문이 없는 경우를 구분한다', () => {
  assert.equal(summarize([]).conversion, null)
  assert.equal(summarize([{ broadcast_key: 'a', watch_count: 0, paid_order_count: 1 }]).conversion, null)
  assert.equal(summarize([{ broadcast_key: 'a', watch_count: 5, paid_order_count: null }]).conversion, 0)
  assert.equal(summarize([{ broadcast_key: 'a', watch_count: 5 }]).conversion, 0)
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
  const { amount, quantity, chats, updated } = summarize(rows)
  assert.deepEqual({ amount, quantity, chats, updated }, { amount: 100, quantity: 0, chats: 5, updated: null })
})

test('결제 지표는 수집된 값만 합산하고 평균 주문액은 원 단위로 반올림한다', () => {
  const fields = {
    gross_sales_amount: 101, paid_order_count: 2,
    refund_amount: 20, refunded_order_count: 1, cancelled_order_count: 0,
  }
  const rows = [{ broadcast_key: 'a', ...fields }, { broadcast_key: 'a', gross_sales_amount: 2 }]
  const { gross, orders, refund, refunds, cancelled, average } = summarize(rows)
  assert.deepEqual({ gross, orders, refund, refunds, cancelled, average }, {
    gross: 103, orders: 2, refund: 20, refunds: 1, cancelled: 0, average: 52,
  })
  const [broadcast] = dashboard(rows, [{ route_key: 'a' }], period).table
  assert.deepEqual([broadcast.gross, broadcast.refund, broadcast.orders], [103, 20, 2])
})

test('새 결제 지표는 미수집과 실제 0을 구분한다', () => {
  const keys = {
    gross: 'gross_sales_amount', orders: 'paid_order_count', refund: 'refund_amount',
    refunds: 'refunded_order_count', cancelled: 'cancelled_order_count',
  }
  for (const value of [null, 0]) {
    const row = Object.fromEntries(Object.values(keys).map(key => [key, value]))
    const summary = summarize([row])
    for (const key of Object.keys(keys)) assert.equal(summary[key], value)
    assert.equal(summary.average, null)
  }
  assert.equal(summarize([{ paid_order_count: 2 }]).average, null)
  assert.equal(summarize([{ gross_sales_amount: 0, paid_order_count: 2 }]).average, 0)
})

test('마지막 집계 시각은 시간대가 없으면 UTC로 읽고 가장 늦은 값을 사용한다', () => {
  const rows = ['2026-12-30T07:30:12', null, '2026-12-30T16:00:00+09:00']
    .map(gold_updated_at => ({ gold_updated_at }))
  assert.equal(summarize(rows).updated, Date.parse('2026-12-30T07:30:12Z'))
  assert.equal(summarize([{ gold_updated_at: null }]).updated, null)
})

test('목록 밖 결과는 합계·차트·표에서 빠지고 목록 조회 실패 시 키로 표시한다', () => {
  const shows = [{ route_key: 'a', title: '방송 A' }]
  const rows = [
    { broadcast_key: 'a', metric_date: period.start_date, sales_amount: 100, chat_count: 2 },
    { broadcast_key: 'x', metric_date: period.start_date, sales_amount: 900, chat_count: 8 },
  ]
  const result = dashboard(rows, shows, period)
  assert.deepEqual(result.rows, [rows[0]])
  assert.equal(result.chats, 2)
  assert.equal(dailySales(result.rows, period)[0].amount, 100)
  assert.deepEqual(result.table.map(row => row.title), ['방송 A'])

  const failed = dashboard(rows, null, period)
  assert.equal(failed.chats, 10)
  assert.equal(dailySales(failed.rows, period)[0].amount, 1000)
  assert.deepEqual(failed.table.map(row => row.title), ['a', 'x'])
  assert.deepEqual(dashboard(rows, [], period).rows, [])

  const selected = dashboard(rows, shows, { ...period, broadcast_key: 'x' })
  assert.deepEqual(selected.rows, [])
  assert.deepEqual(selected.table, [])
  const [detail] = dashboard(rows, shows, { ...period, broadcast_key: 'a' }).table
  assert.equal(detail.chats, 2)
})

test('기간 안에 시작하고 종료된 방송 중 집계 결과가 있는 방송만 건수와 시간에 더한다', () => {
  const start = '2025-12-31T15:00:00'
  const end = '2026-01-01T00:01:00+09:00'
  const shows = [
    ['a', start, end], ['b', end, start], ['c', start], ['d', null],
    ['e', '2026-01-03T15:00:00Z', end], ['f', '2025-12-31T14:59:59Z', end],
    ['g', start], ['h', '2026-01-03T14:59:59Z', '2026-01-03T15:00:00Z'],
  ].map(([route_key, started_at, ended_at]) => ({ route_key, started_at, ended_at }))
  const rows = ['b', 'c', 'd', 'f', 'h'].map(broadcast_key => ({ broadcast_key }))
  const result = dashboard(rows, shows, period)
  assert.equal(result.count, 2)
  assert.equal(result.duration, 1000)
  assert.deepEqual(Object.fromEntries(result.table.map(r => [r.title, r.status])), {
    a: '집계 전', b: '집계완료', c: '방송 중', d: '방송 전',
    f: '집계완료', g: '방송 중', h: '집계완료',
  })
  assert.equal(result.table.find(row => row.key === 'a').duration, 60000)
  assert.equal(result.table.find(row => row.key === 'b').duration, null)
})

test('집계 카드는 기본 순서를 유지하고 선택 시 양수 지표만 앞으로 보낸다', () => {
  const row = { chats: 0, likes: 1, duration: 2000, status: '집계완료', amount: -10, orders: 2, start: 1, updated: 2 }
  const keys = cards => cards.map(card => card.key)
  assert.deepEqual(keys(broadcastStatsCards(row, 7)), [
    'chats', 'likes', 'duration', 'status', 'amount', 'orders', 'quantity', 'views', 'gross', 'refund', 'start', 'updated',
    'watches', 'productViews',
  ])
  assert.deepEqual(keys(broadcastStatsCards(row, 7, true)), [
    'likes', 'duration', 'orders', 'views', 'chats', 'status', 'amount', 'quantity', 'gross', 'refund', 'start', 'updated',
    'watches', 'productViews',
  ])
  const cards = broadcastStatsCards(row, 0)
  assert.equal(cards.find(card => card.key === 'orders').label, '결제 주문 수')
  assert.equal(cards.find(card => card.key === 'views').empty, true)
  assert.equal(cards.find(card => card.key === 'amount').empty, false)
})

test('집계 결과가 없어도 조회수를 표시한다', () => {
  const [card] = broadcastStatsCards(null, 12)
  assert.equal(card.label, '조회수')
  assert.equal(card.value, '12회')
  assert.equal(card.empty, false)
})

test('양방향 정렬에서 빈 값은 마지막이고 원본은 유지된다', () => {
  const rows = [null, 0, 3, ''].map(n => ({ n }))
  assert.deepEqual(sortedRows(rows, 'n', true).map(r => r.n), [3, 0, null, ''])
  assert.deepEqual(sortedRows(rows, 'n', false).map(r => r.n), [0, 3, null, ''])
  assert.equal(rows[0].n, null)
})


test('방송 좋아요는 미집계와 취소 후 0을 구분한다', () => {
  assert.equal(summarize([{ like_count: null }]).likes, null)
  assert.equal(summarize([{ like_count: null }, { like_count: 0 }]).likes, 0)
  assert.equal(summarize([{ like_count: 2 }, { like_count: null }]).likes, 2)
})

test('누적 시청은 미수집과 0을 구분해 합산한다', () => {
  assert.equal(summarize([{ watch_count: null }]).watches, null)
  assert.equal(summarize([{ watch_count: null }, { watch_count: 0 }]).watches, 0)
  assert.equal(summarize([{ watch_count: 2 }, { watch_count: 3 }]).watches, 5)
})

test('상품 조회수는 미수집과 0을 구분해 합산한다', () => {
  assert.equal(summarize([{ product_view_count: null }]).productViews, null)
  assert.equal(summarize([{ product_view_count: null }, { product_view_count: 0 }]).productViews, 0)
  assert.equal(summarize([{ product_view_count: 2 }, { product_view_count: 3 }]).productViews, 5)
})

test('진행 시간은 초를 버리고 시간·분으로 표시한다', () => {
  assert.equal(format(0, '시간'), '0분')
  assert.equal(format(59999, '시간'), '1분 미만')
  assert.equal(format(60000, '시간'), '1분')
  assert.equal(format(45 * 60000 + 59000, '시간'), '45분')
  assert.equal(format(61 * 60000 + 59000, '시간'), '1시간 1분')
  assert.equal(format(120 * 60000 + 59000, '시간'), '2시간')
})

test('양수 카드가 먼저 오고 각 묶음의 순서가 유지된다', () => {
  const values = [0, 3, null, 1, -1, 2]
  assert.deepEqual(positiveCardsFirst(values, value => value > 0), [3, 1, 2, 0, null, -1])
  assert.deepEqual(values, [0, 3, null, 1, -1, 2])
  const row = { likes: 1, orders: 3 }
  assert.deepEqual(broadcastStatsCards(row, 7, true, true), broadcastStatsCards(row, 7))
})

const broadcastSortRows = [
  { key: 'no-start', status: '집계완료', updated: 5, gross: 100 },
  { key: 'finished', status: '집계완료', start: 8, updated: 9, gross: 20 },
  { key: 'live', status: '방송 중', start: 5, updated: null, gross: null },
  { key: 'pending', status: '집계 전', start: 10, updated: null, gross: 200 },
  { key: 'older-live', status: '방송 중', start: 4, updated: null, gross: 0 },
  { key: 'older-finished', status: '집계완료', start: 6, updated: 7, gross: 10 },
]

test('방송 중인 행은 집계 전에라도 기본 정렬 맨 위에 최신 시작순으로 표시한다', () => {
  const originalOrder = broadcastSortRows.map(row => row.key)
  assert.deepEqual(sortedRows(broadcastSortRows).map(row => row.key),
    ['live', 'older-live', 'finished', 'older-finished', 'pending', 'no-start'])
  assert.deepEqual(broadcastSortRows.map(row => row.key), originalOrder)
})

test('양방향 정렬에서 시작 시각 누락과 집계 전 비라이브 행은 최하단에서 같은 기준으로 정렬한다', () => {
  assert.deepEqual(sortedRows(broadcastSortRows, 'gross', true).map(row => row.key),
    ['finished', 'older-finished', 'older-live', 'live', 'pending', 'no-start'])
  assert.deepEqual(sortedRows(broadcastSortRows, 'gross', false).map(row => row.key),
    ['older-live', 'older-finished', 'finished', 'live', 'no-start', 'pending'])
})

test('방송 목록 조회 실패로 시작 시각이 모두 없어도 열 정렬을 적용한다', () => {
  const rows = [
    { key: 'first', updated: 1, gross: null },
    { key: 'second', updated: 2, gross: 10 },
  ]
  assert.deepEqual(sortedRows(rows), rows)
  assert.deepEqual(sortedRows(rows, 'gross').map(row => row.key), ['second', 'first'])
})
