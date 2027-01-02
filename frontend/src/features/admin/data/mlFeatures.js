import { format, kstDate, sum, timestamp } from './analyticsMetrics.js'

export const TARGET_BROADCASTS = 100
export const PERIODS = [7, 30, 90]
const MIN_SAMPLE = 30
const PERCENT_LIMITS = { conversion: 100, likeRate: 100 }

export const FEATURE_STATES = {
  check: { label: '확인 필요', tone: 'warning' },
  ready: { label: '사용 가능', tone: 'success' },
  partial: { label: '일부 비어 있음', tone: 'warning' },
  zero: { label: '대부분 0', tone: 'warning' },
  missing: { label: '값 없음', tone: 'neutral' },
}

export const FEATURES = [
  ['chats', '채팅 수', 'chat', '건', '행동'],
  ['positiveRate', '긍정 비율', 'chat', '%', '감성'],
  ['negativeRate', '부정 비율', 'chat', '%', '감성'],
  ['chatRate', '분당 채팅 수', 'recommend', '건', '행동', '채팅 수 ÷ 방송 진행 시간(분)'],
  ['watches', '누적 시청 수', 'recommend', '회', '행동'],
  ['productViews', '상품 조회수', 'recommend', '회', '행동'],
  ['viewRate', '시청당 상품 조회', 'recommend', '회', '행동', '상품 조회수 ÷ 누적 시청 수'],
  ['conversion', '전환율', 'recommend', '%', '전환', '결제 주문 수 ÷ 누적 시청 수'],
  ['likes', '방송 좋아요', 'recommend', '개', '행동'],
  ['likeRate', '좋아요율', 'recommend', '%', '행동', '방송 좋아요 ÷ 누적 시청 수'],
  ['orders', '결제 주문 수', 'refund', '건', '전환'],
  ['average', '평균 주문액', 'refund', '원', '전환', '총결제액 ÷ 결제 주문 수'],
  ['refundRate', '환불률', 'refund', '%', '예측 대상', '환불 주문 수 ÷ 결제 주문 수'],
].map(([key, name, area, unit, category, formula]) => ({
  key, name, area, unit, category,
  ...(formula ? { formula } : {}),
  type: key === 'chatRate' || key === 'viewRate' || unit === '%' ? '비율' : unit === '원' ? '금액' : '정수',
}))

const DAY = 86400000

export function mlPeriod(days, now = Date.now()) {
  return { start_date: kstDate(now - (days - 1) * DAY), end_date: kstDate(now) }
}

function ratio(numerator, denominator) {
  return numerator == null || !denominator ? null : numerator / denominator
}

export function percent(value) {
  return value == null ? null : value * 100
}

export function mlValue(value, unit = '') {
  if (value == null) return '—'
  if (unit === '%') return `${value.toFixed(1)}%`
  return format(unit === '원' ? Math.round(value) : Math.round(value * 10) / 10, unit)
}

function latestRow(rows, field) {
  let latest = null
  let time = null
  let fraction = ''
  for (const row of rows) {
    const next = timestamp(row[field])
    if (next == null || next < time) continue
    const nextFraction = (row[field].match(/\.(\d+)/)?.[1] ?? '').padEnd(6, '0')
    if (next === time && nextFraction <= fraction) continue
    latest = row
    time = next
    fraction = nextFraction
  }
  return latest
}

function broadcastFeatures(rows, rates, durationMinutes) {
  const chats = sum(rows, 'chat_count')
  const watches = sum(rows, 'watch_count')
  const productViews = sum(rows, 'product_view_count')
  const likes = sum(rows, 'like_count')
  const orders = sum(rows, 'paid_order_count')
  const average = ratio(sum(rows, 'gross_sales_amount'), orders)
  return {
    chats,
    chatRate: ratio(chats, durationMinutes),
    positiveRate: rates[0],
    negativeRate: rates[2],
    watches, productViews, likes, orders,
    viewRate: ratio(productViews, watches),
    conversion: percent(ratio(orders, watches)),
    likeRate: percent(ratio(likes, watches)),
    average: average == null ? null : Math.round(average),
    refundRate: percent(ratio(sum(rows, 'refunded_order_count'), orders)),
  }
}

function isSuspicious(key, value) {
  return value > PERCENT_LIMITS[key]
}

export function featureStats(broadcasts, key) {
  const present = broadcasts.map(show => show[key]).filter(value => value != null)
  const values = present.filter(value => !isSuspicious(key, value))
  const count = values.length
  const fill = ratio(present.length, broadcasts.length)
  const zeroRate = ratio(values.filter(value => value === 0).length, count)
  const state = count < present.length ? 'check'
    : !count ? 'missing' : fill < 0.8 ? 'partial' : zeroRate >= 0.8 ? 'zero' : 'ready'
  const avg = ratio(values.reduce((total, value) => total + value, 0), count)
  const squaredDifferences = values.reduce((total, value) => total + (value - avg) ** 2, 0)
  return {
    state, avg,
    missingRate: fill == null ? null : 1 - fill,
    min: count ? Math.min(...values) : null,
    max: count ? Math.max(...values) : null,
    std: count < 2 ? null : Math.sqrt(squaredDifferences / (count - 1)),
  }
}

export function countUsableBroadcasts(broadcasts, keys) {
  return broadcasts.filter(show => keys.every(key => show[key] != null && !isSuspicious(key, show[key]))).length
}

export function mlSummary(allRows, shows = null) {
  const hasShows = Array.isArray(shows)
  const showsByKey = new Map(hasShows ? shows.map(show => [show.route_key, show]) : [])
  const excluded = new Set()
  const testBroadcasts = new Set()
  const rows = hasShows ? allRows.filter(({ broadcast_key: key }) => {
    if (!showsByKey.has(key)) {
      excluded.add(key)
      return false
    }
    if (/^\s*\[[^\]]*테스트[^\]]*\]/.test(showsByKey.get(key).title)) {
      testBroadcasts.add(key)
      return false
    }
    return true
  }) : allRows
  const latest = latestRow(rows, 'model_run_at')
  const groups = new Map()
  const sentimentRows = []
  for (const row of rows) {
    if (!groups.has(row.broadcast_key)) groups.set(row.broadcast_key, { rows: [], sentiment: [] })
    const group = groups.get(row.broadcast_key)
    group.rows.push(row)
    if (!latest || row.analyzed_chat_count == null) continue
    if (row.model_name !== latest.model_name || row.model_version !== latest.model_version) continue
    group.sentiment.push(row)
    sentimentRows.push(row)
  }

  const byBroadcast = []
  const broadcasts = Array.from(groups, ([key, group]) => {
    const show = showsByKey.get(key)
    const start = timestamp(show?.started_at)
    const end = timestamp(show?.ended_at)
    const durationMinutes = start != null && end != null && end > start ? (end - start) / 60000 : null
    const analyzed = sum(group.sentiment, 'analyzed_chat_count')
    const rates = ['positive_count', 'neutral_count', 'negative_count']
      .map(field => percent(ratio(sum(group.sentiment, field), analyzed)))
    if (analyzed != null) {
      byBroadcast.push({ key, title: show?.title || key, analyzed, rates, smallSample: analyzed < MIN_SAMPLE })
    }
    return broadcastFeatures(group.rows, rates, durationMinutes)
  })
  byBroadcast.sort((a, b) => Number(a.smallSample) - Number(b.smallSample)
    || (b.rates[2] ?? -Infinity) - (a.rates[2] ?? -Infinity) || a.key.localeCompare(b.key))
  return {
    broadcastCount: broadcasts.length,
    rowCount: rows.length,
    excludedCount: excluded.size,
    testCount: testBroadcasts.size,
    refundedOrders: sum(rows, 'refunded_order_count'),
    updated: timestamp(latestRow(allRows, 'gold_updated_at')?.gold_updated_at),
    broadcasts,
    features: FEATURES.map(feature => ({ ...feature, ...featureStats(broadcasts, feature.key) })),
    sentiment: {
      byBroadcast,
      analyzed: sum(sentimentRows, 'analyzed_chat_count'),
      total: sum(sentimentRows, 'total_chat_count'),
      modelName: latest?.model_name,
      modelVersion: latest?.model_version,
      modelRun: timestamp(latest?.model_run_at),
    },
  }
}
