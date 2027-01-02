import assert from 'node:assert/strict'
import test from 'node:test'
import { countUsableBroadcasts, featureStats, mlPeriod, mlSummary, mlValue } from './mlFeatures.js'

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
  ], [
    { route_key: 'a', started_at: '2026-12-29T23:58:00Z', ended_at: '2026-12-30T00:02:00Z' },
    { route_key: 'b', started_at: '2026-12-30T00:00:00Z', ended_at: '2026-12-30T00:04:00Z' },
  ])
  assert.equal(data.broadcastCount, 2)
  assert.equal(data.rowCount, 3)
  assert.equal(data.updated, Date.parse('2026-12-31T00:00:00Z'))
  assert.equal(feature(data, 'chats').avg, 6)
  assert.deepEqual(data.broadcasts.map(show => show.chatRate), [1.5, null])
  const viewRate = feature(data, 'viewRate')
  assert.deepEqual([viewRate.min, viewRate.avg, viewRate.max], [0.1, 0.75, 1.4])
  assert.equal(feature(data, 'conversion').avg, 16)
  assert.equal(feature(data, 'likeRate').max, 40)
  assert.equal(feature(data, 'average').avg, 1334)
  assert.ok(Math.abs(feature(data, 'refundRate').max - 100 / 3) < 1e-10)
  assert.equal(viewRate.unit, '회')
  assert.equal(mlValue(1.333, viewRate.unit), '1.3회')
})

test('분당 채팅 수는 진행 시간이 유효할 때만 계산하고 실제 0을 보존한다', () => {
  const start = '2026-12-30T00:00:00Z'
  const end = '2026-12-30T00:01:00Z'
  const cases = [[null, end], [start, null], [start, start], [end, start], [start, end]]
  const rows = cases.map((_, index) => ({ broadcast_key: String(index), chat_count: index === 4 ? 0 : 5 }))
  const shows = cases.map(([started_at, ended_at], index) => ({ route_key: String(index), started_at, ended_at }))
  assert.deepEqual(mlSummary(rows, shows).broadcasts.map(show => show.chatRate), [null, null, null, null, 0])
})

test('분자가 없거나 분모가 없거나 0인 비율은 비워 두고 실제 0을 보존한다', () => {
  const data = mlSummary([
    { broadcast_key: 'missing-numerator', watch_count: 10, paid_order_count: 2 },
    { broadcast_key: 'missing-denominator', watch_count: null, product_view_count: 5 },
    { broadcast_key: 'zero-denominator', watch_count: 0, product_view_count: 9, paid_order_count: 0, gross_sales_amount: 5, refunded_order_count: 1 },
    { broadcast_key: 'zero-numerator', watch_count: 4, product_view_count: 0 },
  ])
  const result = feature(data, 'viewRate')
  assert.deepEqual([result.min, result.avg, result.max], [0, 0, 0])
  assert.equal(result.missingRate, 0.75)
  assert.equal(result.std, null)
  assert.equal(result.state, 'partial')
  assert.equal(feature(data, 'refundRate').avg, null)
  assert.equal(feature(data, 'average').avg, null)
})

const stats = values => featureStats(values.map(chats => ({ chats })), 'chats')

test('피처의 분류와 단위에 따른 데이터 타입을 표시한다', () => {
  const data = mlSummary([])
  const metadata = key => {
    const { category, type } = feature(data, key)
    return [category, type]
  }
  assert.deepEqual(metadata('positiveRate'), ['감성', '비율'])
  assert.deepEqual(metadata('likes'), ['행동', '정수'])
  assert.deepEqual(metadata('chatRate'), ['행동', '비율'])
  assert.deepEqual(metadata('viewRate'), ['행동', '비율'])
  assert.deepEqual(metadata('conversion'), ['전환', '비율'])
  assert.deepEqual(metadata('average'), ['전환', '금액'])
  assert.deepEqual(metadata('refundRate'), ['예측 대상', '비율'])
})

test('지정된 여섯 피처에만 계산식을 포함한다', () => {
  const { features } = mlSummary([])
  const withFormula = features.filter(item => Object.hasOwn(item, 'formula'))
  assert.deepEqual(Object.fromEntries(withFormula.map(({ key, formula }) => [key, formula])), {
    chatRate: '채팅 수 ÷ 방송 진행 시간(분)',
    viewRate: '상품 조회수 ÷ 누적 시청 수',
    conversion: '결제 주문 수 ÷ 누적 시청 수',
    likeRate: '방송 좋아요 ÷ 누적 시청 수',
    average: '총결제액 ÷ 결제 주문 수',
    refundRate: '환불 주문 수 ÷ 결제 주문 수',
  })
  assert.ok(features.every(item => !Object.hasOwn(item, 'description')))
})

test('값 없음, 채움률 80%, 0인 값 80% 경계를 구분한다', () => {
  assert.equal(stats([null, null]).state, 'missing')
  assert.equal(stats([0, 0, 0, null, null]).state, 'partial')
  assert.equal(stats([0, 1, 2, 3, null]).state, 'ready')
  assert.equal(stats([0, 0, 0, 0, 1]).state, 'zero')
  assert.equal(stats([0, 0, 0, 1, 1]).state, 'ready')
})

test('결측률은 전체 방송을 기준으로 하고 표본 표준편차는 실제 값만 사용한다', () => {
  assert.equal(stats([1, null, 3]).std, Math.sqrt(2))
  assert.equal(stats([0, 0]).std, 0)
  assert.equal(stats([1, null]).std, null)
  assert.equal(stats([null, null]).missingRate, 1)
  assert.equal(stats([1, 2]).missingRate, 0)
  assert.equal(stats([0, null]).missingRate, 0.5)
})

test('요구 피처가 모두 있는 방송만 세고 실제 0은 포함한다', () => {
  const { broadcasts } = mlSummary([
    { broadcast_key: 'a', like_count: 0 },
    { broadcast_key: 'a', watch_count: 5 },
    { broadcast_key: 'b', like_count: 1, watch_count: 0 },
    { broadcast_key: 'c', watch_count: 5 },
  ])
  assert.equal(countUsableBroadcasts(broadcasts, ['likes', 'watches']), 2)
  assert.equal(countUsableBroadcasts(broadcasts, ['likes', 'likeRate']), 1)
  assert.equal(countUsableBroadcasts(broadcasts, ['likes', 'orders']), 0)
  assert.equal(countUsableBroadcasts([], ['likes']), 0)
})

test('전환율과 좋아요율은 100%까지 사용하고 초과 값은 결측으로 세지 않는다', () => {
  const broadcasts = [
    { conversion: 0, likeRate: 0, refundRate: 101 },
    { conversion: 100, likeRate: 100 },
    { conversion: 101, likeRate: 150 },
    { conversion: null, likeRate: null },
  ]
  for (const key of ['conversion', 'likeRate']) {
    assert.deepEqual(featureStats(broadcasts, key), {
      state: 'check', min: 0, avg: 50, max: 100, std: Math.sqrt(5000), missingRate: 0.25,
    })
    assert.deepEqual(featureStats(broadcasts.slice(2, 3), key), {
      state: 'check', min: null, avg: null, max: null, std: null, missingRate: 0,
    })
  }
  assert.equal(countUsableBroadcasts(broadcasts, ['conversion', 'likeRate']), 2)
  assert.equal(featureStats(broadcasts, 'refundRate').max, 101)
  assert.equal(countUsableBroadcasts(broadcasts, ['refundRate']), 1)
})

test('목록 밖 방송은 집계 시각에만 반영하고 목록 조회 실패 시에는 포함한다', () => {
  const included = {
    broadcast_key: 'a', chat_count: 2, analyzed_chat_count: 2, total_chat_count: 3,
    model_name: 'included', model_run_at: '2026-12-29T00:00:00Z',
  }
  const excluded = {
    broadcast_key: 'b', chat_count: 8, analyzed_chat_count: 8, total_chat_count: 10,
    model_name: 'excluded', model_run_at: '2026-12-30T00:00:00Z',
    gold_updated_at: '2026-12-31T00:00:00Z',
  }
  const rows = [included, excluded, excluded]
  const filtered = mlSummary(rows, [{ route_key: 'a', title: '방송 A' }])
  assert.equal(filtered.broadcastCount, 1)
  assert.equal(filtered.rowCount, 1)
  assert.equal(filtered.excludedCount, 1)
  assert.equal(filtered.testCount, 0)
  assert.equal(filtered.updated, Date.parse(excluded.gold_updated_at))
  assert.equal(feature(filtered, 'chats').avg, 2)
  assert.equal(filtered.sentiment.modelName, 'included')
  assert.equal(filtered.sentiment.analyzed, 2)
  assert.deepEqual(filtered.sentiment.byBroadcast.map(show => show.title), ['방송 A'])
  assert.equal(mlSummary(rows, []).rowCount, 0)
  assert.equal(mlSummary(rows, []).excludedCount, 2)

  const fallback = mlSummary(rows, null)
  assert.deepEqual(fallback.broadcasts.map(show => show.chatRate), [null, null])
  assert.equal(fallback.broadcastCount, 2)
  assert.equal(fallback.rowCount, 3)
  assert.equal(fallback.excludedCount, 0)
  assert.equal(fallback.sentiment.modelName, 'excluded')
  assert.equal(fallback.sentiment.byBroadcast[0].title, 'b')
})

test('제목 앞에 테스트 표시가 있는 방송을 모델 선정과 집계에서 제외한다', () => {
  const normal = {
    broadcast_key: 'normal', chat_count: 4, analyzed_chat_count: 4, total_chat_count: 5,
    positive_count: 3, neutral_count: 0, negative_count: 1, refunded_order_count: 2,
    model_name: 'current', model_run_at: '2026-12-29T00:00:00Z',
  }
  const testRow = { ...normal, broadcast_key: 'test', chat_count: 100, refunded_order_count: 10 }
  const replay = {
    ...testRow, broadcast_key: 'replay', model_name: 'newest', model_run_at: '2026-12-30T00:00:00Z',
    gold_updated_at: '2026-12-31T00:00:00Z',
  }
  const rows = [normal, testRow, testRow, replay, { ...normal, broadcast_key: 'unknown' }]
  const filtered = mlSummary(rows, [
    { route_key: 'normal', title: '신상품 테스트 방송' },
    { route_key: 'test', title: '  [테스트] 라이브' },
    { route_key: 'replay', title: '[재방송 테스트] x' },
  ])

  assert.equal(filtered.broadcastCount, 1)
  assert.equal(filtered.rowCount, 1)
  assert.equal(filtered.excludedCount, 1)
  assert.equal(filtered.testCount, 2)
  assert.equal(filtered.refundedOrders, 2)
  assert.equal(filtered.updated, Date.parse(replay.gold_updated_at))
  assert.equal(feature(filtered, 'chats').avg, 4)
  assert.equal(feature(filtered, 'positiveRate').avg, 75)
  assert.equal(filtered.sentiment.modelName, 'current')
  assert.equal(filtered.sentiment.analyzed, 4)
  assert.equal(filtered.sentiment.total, 5)
  assert.deepEqual(filtered.sentiment.byBroadcast.map(show => show.title), ['신상품 테스트 방송'])

  const fallback = mlSummary(rows, null)
  assert.equal(fallback.broadcastCount, 4)
  assert.equal(fallback.rowCount, rows.length)
  assert.equal(fallback.testCount, 0)
  assert.equal(fallback.sentiment.modelName, 'newest')
})

test('환불 주문 수를 합산하고 실제 0과 미집계 값을 구분한다', () => {
  const refunds = count => ({ broadcast_key: 'a', refunded_order_count: count })
  assert.equal(mlSummary([refunds(2), refunds(null), refunds(3)]).refundedOrders, 5)
  assert.equal(mlSummary([refunds(null), refunds(0)]).refundedOrders, 0)
  assert.equal(mlSummary([refunds(null), refunds(undefined)]).refundedOrders, null)
})

test('최근 모델의 이름과 버전이 같은 감성만 합산한다', () => {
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
  ], [{ route_key: 'a', title: '방송 A' }, ...['old', 'b', 'c', 'd'].map(route_key => ({ route_key }))])
  const { sentiment } = data
  assert.equal(sentiment.modelName, 'model')
  assert.equal(sentiment.modelVersion, 'new')
  assert.equal(sentiment.modelRun, Date.parse('2026-12-30T00:00:00.123Z'))
  assert.equal(sentiment.analyzed, 99)
  assert.equal(sentiment.total, 198)
  assert.deepEqual(sentiment.byBroadcast.map(({ key, title, analyzed, smallSample }) =>
    [key, title, analyzed, smallSample]), [
    ['b', 'b', 40, false], ['a', '방송 A', 30, false], ['c', 'c', 29, true],
  ])
  assert.deepEqual(sentiment.byBroadcast[2].rates, [0, 0, 100])
  assert.equal(feature(data, 'negativeRate').min, 10 / 30 * 100)
  assert.equal(feature(data, 'negativeRate').max, 100)
  assert.ok(Math.abs(feature(data, 'positiveRate').missingRate - 2 / 5) < 1e-10)
})

test('분석 결과 0건과 미분석 상태를 구분한다', () => {
  const data = mlSummary([{
    broadcast_key: 'a', analyzed_chat_count: 0, total_chat_count: 0,
    model_name: 'model', model_version: 'new', model_run_at: '2026-12-30T00:00:00Z',
  }])
  assert.equal(data.sentiment.analyzed, 0)
  assert.equal(data.sentiment.total, 0)
  assert.deepEqual(data.sentiment.byBroadcast, [
    { key: 'a', title: 'a', analyzed: 0, rates: [null, null, null], smallSample: true },
  ])
  assert.equal(feature(data, 'positiveRate').avg, null)
})

test('빈 배열에서 집계된 방송과 행은 0, 미측정 지표는 null이다', () => {
  const data = mlSummary([])
  assert.equal(data.broadcastCount, 0)
  assert.equal(data.rowCount, 0)
  assert.equal(data.excludedCount, 0)
  assert.equal(data.updated, null)
  assert.equal(data.sentiment.analyzed, null)
  assert.equal(data.sentiment.total, null)
  assert.deepEqual(data.sentiment.byBroadcast, [])
  assert.deepEqual(data.broadcasts, [])
  assert.equal(data.features.length, 13)
  assert.ok(data.features.every(item => item.missingRate === null && item.std === null && item.state === 'missing'))
})

test('건수 평균은 소수 첫째 자리까지만 표시한다', () => {
  assert.equal(mlValue(156.222, '건'), '156.2건')
  assert.equal(mlValue(505, '건'), '505건')
  assert.equal(mlValue(51142.9, '원'), '51,143원')
})
