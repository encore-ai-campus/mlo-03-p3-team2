import { format, kstDate, sum, timestamp } from './analyticsMetrics.js'

export const MIN_SAMPLE = 30
export const PERIODS = [7, 30, 90]

export const FEATURE_STATES = {
  ready: { label: '사용 가능', tone: 'success' },
  partial: { label: '일부 비어 있음', tone: 'warning' },
  zero: { label: '대부분 0', tone: 'warning' },
  missing: { label: '값 없음', tone: 'neutral' },
}

export const FEATURES = [
  ['chats', '채팅 수', '방송에 올라온 채팅', 'chat', '건'],
  ['positiveRate', '긍정 비율', '긍정 ÷ 분석한 채팅', 'chat', '%'],
  ['negativeRate', '부정 비율', '부정 ÷ 분석한 채팅', 'chat', '%'],
  ['watches', '누적 시청 수', '시청을 시작한 횟수', 'recommend', '회'],
  ['productViews', '상품 조회수', '방송에서 상품을 연 횟수', 'recommend', '회'],
  ['viewRate', '시청당 상품 조회', '상품 조회수 ÷ 누적 시청 수', 'recommend', '%'],
  ['conversion', '전환율', '결제 주문 수 ÷ 누적 시청 수', 'recommend', '%'],
  ['likes', '방송 좋아요', '종료 방송의 좋아요 수', 'recommend', '개'],
  ['likeRate', '좋아요율', '방송 좋아요 ÷ 누적 시청 수', 'recommend', '%'],
  ['orders', '결제 주문 수', '테스트 결제 포함', 'refund', '건'],
  ['average', '평균 주문액', '총결제액 ÷ 결제 주문 수', 'refund', '원'],
  ['refundRate', '환불률', '환불 주문 수 ÷ 결제 주문 수', 'refund', '%'],
].map(([key, name, description, area, unit]) => ({ key, name, description, area, unit }))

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

function sentimentCounts(rows) {
  const analyzed = sum(rows, 'analyzed_chat_count')
  const total = sum(rows, 'total_chat_count')
  const counts = ['positive', 'neutral', 'negative'].map(key => sum(rows, `${key}_count`))
  const [positive, , negative] = counts
  return {
    analyzed,
    counts,
    rates: counts.map(count => percent(ratio(count, analyzed))),
    net: positive == null || negative == null ? null : percent(ratio(positive - negative, analyzed)),
    coverage: percent(ratio(analyzed, total)),
  }
}

function broadcastFeatures(rows, sentiment) {
  const watches = sum(rows, 'watch_count')
  const productViews = sum(rows, 'product_view_count')
  const likes = sum(rows, 'like_count')
  const orders = sum(rows, 'paid_order_count')
  const average = ratio(sum(rows, 'gross_sales_amount'), orders)
  return {
    chats: sum(rows, 'chat_count'),
    positiveRate: sentiment.rates[0],
    negativeRate: sentiment.rates[2],
    watches, productViews, likes, orders,
    viewRate: percent(ratio(productViews, watches)),
    conversion: percent(ratio(orders, watches)),
    likeRate: percent(ratio(likes, watches)),
    average: average == null ? null : Math.round(average),
    refundRate: percent(ratio(sum(rows, 'refunded_order_count'), orders)),
  }
}

export function featureStats(broadcasts, key) {
  const values = broadcasts
    .filter(show => show.values[key] != null)
    .map(({ key: broadcastKey, title, values }) => ({ key: broadcastKey, title, value: values[key] }))
    .sort((a, b) => b.value - a.value || a.key.localeCompare(b.key))
  const count = values.length
  const fill = ratio(count, broadcasts.length)
  const zeroRate = ratio(values.filter(row => row.value === 0).length, count)
  const state = !count ? 'missing' : fill < 0.8 ? 'partial' : zeroRate >= 0.8 ? 'zero' : 'ready'
  return {
    fill, zeroRate, state, values,
    missing: broadcasts.length - count,
    min: values.at(-1)?.value ?? null,
    avg: ratio(sum(values, 'value'), count),
    max: values[0]?.value ?? null,
  }
}

export function mlSummary(rows, shows = []) {
  const titles = new Map(shows.map(show => [show.route_key, show.title]))
  const latest = latestRow(rows, 'model_run_at')
  const groups = new Map()
  const sentimentRows = []
  let excluded = 0
  for (const row of rows) {
    if (!groups.has(row.broadcast_key)) groups.set(row.broadcast_key, { rows: [], sentiment: [] })
    const group = groups.get(row.broadcast_key)
    group.rows.push(row)
    if (!latest || row.analyzed_chat_count == null) continue
    if (row.model_name !== latest.model_name || row.model_version !== latest.model_version) {
      excluded++
      continue
    }
    group.sentiment.push(row)
    sentimentRows.push(row)
  }

  const broadcasts = Array.from(groups, ([key, group]) => {
    const sentiment = sentimentCounts(group.sentiment)
    return { key, title: titles.get(key) || key, sentiment, values: broadcastFeatures(group.rows, sentiment) }
  })
  const features = FEATURES.map(feature => ({ ...feature, ...featureStats(broadcasts, feature.key) }))
  const byBroadcast = broadcasts
    .filter(show => show.sentiment.analyzed != null)
    .map(({ key, title, sentiment }) => ({ key, title, ...sentiment, smallSample: sentiment.analyzed < MIN_SAMPLE }))
    .sort((a, b) => Number(a.smallSample) - Number(b.smallSample)
      || (b.rates[2] ?? -Infinity) - (a.rates[2] ?? -Infinity) || a.key.localeCompare(b.key))
  const refunds = sum(rows, 'refunded_order_count')
  const orders = sum(rows, 'paid_order_count')
  return {
    broadcastCount: broadcasts.length,
    rowCount: rows.length,
    averageFill: rows.length ? sum(features, 'fill') / features.length : null,
    updated: timestamp(latestRow(rows, 'gold_updated_at')?.gold_updated_at),
    features,
    sentiment: {
      ...sentimentCounts(sentimentRows), byBroadcast, excluded,
      modelName: latest?.model_name,
      modelVersion: latest?.model_version,
      modelRun: timestamp(latest?.model_run_at),
    },
    refunds, orders, refundRate: percent(ratio(refunds, orders)),
  }
}
