import assert from 'node:assert/strict'
import test from 'node:test'
import { featureStats, mlPeriod, mlSummary, mlValue } from './mlFeatures.js'

const feature = (summary, key) => summary.features.find(item => item.key === key)

test('KST 자정부터 오늘을 포함한 기간을 사용한다', () => {
  assert.deepEqual(mlPeriod(7, Date.parse('2026-12-30T15:00:00Z')), {
    start_date: '2026-12-25', end_date: '2026-12-31',
  })
  assert.deepEqual(mlPeriod(30, Date.parse('2026-12-30T14:59:59Z')), {
    start_date: '2026-12-01', end_date: '2026-12-30',
  })
})

test('일별 행을 방송별로 합친 뒤 피처를 계산하고 방송별 단순 평균을 낸다', () => {
  const data = mlSummary([
    { broadcast_key: 'a', metric_date: '2026-12-29', chat_count: 2, watch_count: 2, product_view_count: 6, like_count: 0, paid_order_count: 1, gross_sales_amount: 2200, refunded_order_count: 1, gold_updated_at: '2026-12-31T00:00:00' },
    { broadcast_key: 'a', metric_date: '2026-12-30', chat_count: 4, watch_count: 8, product_view_count: 8, like_count: 4, paid_order_count: 2, gross_sales_amount: 1801, refunded_order_count: 0, gold_updated_at: '2026-12-30T00:00:00' },
    { broadcast_key: 'b', metric_date: '2026-12-30', watch_count: 100, product_view_count: 10, paid_order_count: 2, refunded_order_count: 0 },
  ], [{ route_key: 'a', title: '방송 A' }, { route_key: 'c', title: '집계 전 방송' }])
  assert.equal(data.broadcastCount, 2)
  assert.equal(data.rowCount, 3)
  assert.equal(data.updated, Date.parse('2026-12-31T00:00:00Z'))
  assert.deepEqual(feature(data, 'chats').values, [{ key: 'a', title: '방송 A', value: 6 }])
  const viewRate = feature(data, 'viewRate')
  assert.deepEqual(viewRate.values.map(row => [row.title, row.value]), [['방송 A', 140], ['b', 10]])
  assert.deepEqual([viewRate.min, viewRate.avg, viewRate.max], [10, 75, 140])
  assert.equal(feature(data, 'conversion').avg, 16)
  assert.equal(feature(data, 'likeRate').max, 40)
  assert.equal(feature(data, 'average').avg, 1334)
  assert.equal(data.refundRate, 20)
  assert.equal(mlValue(viewRate.max, '%'), '140.0%')
})

test('분자가 없거나 분모가 없거나 0인 비율은 비워 두고 실제 0을 보존한다', () => {
  const data = mlSummary([
    { broadcast_key: 'missing-numerator', watch_count: 10, paid_order_count: 2 },
    { broadcast_key: 'missing-denominator', watch_count: null, product_view_count: 5 },
    { broadcast_key: 'zero-denominator', watch_count: 0, product_view_count: 9, paid_order_count: 0, gross_sales_amount: 5, refunded_order_count: 1 },
    { broadcast_key: 'zero-numerator', watch_count: 4, product_view_count: 0 },
  ])
  const result = feature(data, 'viewRate')
  assert.deepEqual(result.values.map(row => [row.key, row.value]), [['zero-numerator', 0]])
  assert.equal(result.fill, 0.25)
  assert.equal(result.missing, 3)
  assert.equal(result.state, 'partial')
  assert.equal(feature(data, 'refundRate').avg, null)
  assert.equal(feature(data, 'average').avg, null)
})

test('값 없음, 채움률 80%, 0인 값 80% 경계를 구분한다', () => {
  const stats = values => featureStats(values.map((value, key) => ({ key: String(key), values: { chats: value } })), 'chats')
  assert.equal(stats([null, null]).state, 'missing')
  assert.equal(stats([0, 0, 0, null, null]).state, 'partial')
  assert.equal(stats([0, 1, 2, 3, null]).fill, 0.8)
  assert.equal(stats([0, 1, 2, 3, null]).state, 'ready')
  assert.equal(stats([0, 0, 0, 0, 1]).zeroRate, 0.8)
  assert.equal(stats([0, 0, 0, 0, 1]).state, 'zero')
  assert.equal(stats([0, 0, 0, 1, 1]).state, 'ready')
})

test('최근 모델의 이름과 버전이 같은 감성만 합산하고 표본과 부정 비율로 정렬한다', () => {
  const daily = (key, positive, neutral, negative, extra = {}) => ({
    broadcast_key: key, model_name: 'model', model_version: 'new', model_run_at: '2026-12-30T00:00:00.123456Z',
    positive_count: positive, neutral_count: neutral, negative_count: negative,
    analyzed_chat_count: positive + neutral + negative,
    total_chat_count: (positive + neutral + negative) * 2,
    ...extra,
  })
  const olderRun = '2026-12-30T00:00:00.123455Z'
  const data = mlSummary([
    daily('old', 100, 0, 0, { model_version: 'old', model_run_at: olderRun }),
    daily('a', 10, 0, 5),
    daily('a', 10, 0, 5),
    daily('a', 0, 0, 100, { model_name: 'other', model_run_at: olderRun }),
    daily('b', 10, 1, 29),
    daily('c', 0, 0, 29),
    daily('d', 999, 0, 0, { analyzed_chat_count: null }),
  ])
  const { sentiment } = data
  assert.equal(sentiment.modelVersion, 'new')
  assert.equal(sentiment.excluded, 2)
  assert.deepEqual(sentiment.counts, [30, 1, 68])
  assert.equal(sentiment.analyzed, 99)
  assert.equal(sentiment.coverage, 50)
  assert.equal(sentiment.net, -38 / 99 * 100)
  assert.deepEqual(sentiment.byBroadcast.map(row => [row.key, row.analyzed, row.smallSample]), [
    ['b', 40, false], ['a', 30, false], ['c', 29, true],
  ])
  assert.deepEqual(feature(data, 'negativeRate').values.map(row => row.key), ['c', 'b', 'a'])
  assert.equal(feature(data, 'positiveRate').missing, 2)
})

test('빈 배열에서 집계된 방송과 행은 0, 미측정 지표는 null이다', () => {
  const data = mlSummary([])
  assert.equal(data.broadcastCount, 0)
  assert.equal(data.rowCount, 0)
  assert.equal(data.averageFill, null)
  assert.equal(data.updated, null)
  assert.equal(data.refundRate, null)
  assert.equal(data.sentiment.analyzed, null)
  assert.equal(data.sentiment.excluded, 0)
  assert.deepEqual(data.sentiment.byBroadcast, [])
  assert.equal(data.features.length, 12)
  assert.ok(data.features.every(item => item.fill === null && item.state === 'missing'))
})

test('건수 평균은 소수 첫째 자리까지만 표시한다', () => {
  assert.equal(mlValue(156.222, '건'), '156.2건')
  assert.equal(mlValue(505, '건'), '505건')
  assert.equal(mlValue(51142.9, '원'), '51,143원')
})
