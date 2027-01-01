import { formatDateTime } from './adminTime.js'

const day = 86400000
const iso = time => new Date(time).toISOString().slice(0, 10)
export const kstDate = time => iso(time + 9 * 3600000)

export function previousPeriod({ start_date, end_date, ...rest }) {
  const start = Date.parse(start_date)
  const length = Date.parse(end_date) - start + day
  return { ...rest, start_date: iso(start - length), end_date: iso(start - day) }
}

export function previousPeriodLabel(period) {
  const prior = previousPeriod(period)
  const monthDay = date => date.slice(5).replace('-', '/')
  return `직전 기간(${monthDay(prior.start_date)}~${monthDay(prior.end_date)}) 대비`
}

export function timestamp(value) {
  if (!value) return null
  const time = Date.parse(/(Z|[+-]\d\d:\d\d)$/i.test(value) ? value : value + 'Z')
  return Number.isFinite(time) ? time : null
}

export function broadcastStatsState(startedAt, endedAt, rows, period, now) {
  const start = timestamp(startedAt)
  if (start == null || start > now) return 'none'
  const end = timestamp(endedAt)
  if (end == null || end > now) return 'live'
  const date = kstDate(end)
  if (!period || date < period.start_date || date > period.end_date) return 'none'
  // DATETIME(6)은 밀리초 아래도 비교해야 같은 시각으로 잘리지 않는다.
  const fraction = value => (value.match(/\.(\d+)/)?.[1] ?? '').padEnd(6, '0')
  if (rows.some(row => {
    if (period.broadcast_key && row.broadcast_key !== period.broadcast_key) return false
    const updated = timestamp(row.gold_updated_at)
    return updated != null && (updated > end || (updated === end && fraction(row.gold_updated_at) >= fraction(endedAt)))
  })) return 'done'
  const elapsed = now - end
  if (elapsed >= day) return 'none'
  return elapsed >= 2 * 3600000 ? 'late' : 'interim'
}

export function sum(rows, key) {
  let total = null
  for (const row of rows) {
    if (row[key] != null) total = (total ?? 0) + Number(row[key])
  }
  return total
}

export function change(now, before) {
  if (now == null || before == null || before === 0) return null
  return (now - before) / before * 100
}

function groupBy(rows, key) {
  const groups = new Map()
  for (const row of rows) {
    const id = key(row)
    if (!groups.has(id)) groups.set(id, [])
    groups.get(id).push(row)
  }
  return groups
}

export function dailySales(rows, period) {
  const groups = groupBy(rows, row => row.metric_date)
  const days = []
  const end = Date.parse(period.end_date)
  for (let time = Date.parse(period.start_date); time <= end; time += day) {
    const date = iso(time)
    days.push({ date, amount: sum(groups.get(date) ?? [], 'sales_amount') })
  }
  return days
}

function conversionRate(rows) {
  let watches = 0
  let orders = 0
  for (const items of groupBy(rows, row => row.broadcast_key).values()) {
    const watchCount = sum(items, 'watch_count')
    if (watchCount > 0) {
      watches += watchCount
      orders += sum(items, 'paid_order_count') ?? 0
    }
  }
  return watches > 0 ? orders / watches * 100 : null
}

export function summarize(rows) {
  const gross = sum(rows, 'gross_sales_amount')
  const orders = sum(rows, 'paid_order_count')
  let updated = null
  for (const row of rows) {
    const time = timestamp(row.gold_updated_at)
    if (time != null && (updated == null || time > updated)) updated = time
  }
  return {
    amount: sum(rows, 'sales_amount'),
    gross,
    orders,
    refund: sum(rows, 'refund_amount'),
    refunds: sum(rows, 'refunded_order_count'),
    cancelled: sum(rows, 'cancelled_order_count'),
    average: gross != null && orders > 0 ? Math.round(gross / orders) : null,
    quantity: sum(rows, 'sold_quantity'),
    chats: sum(rows, 'chat_count'),
    likes: sum(rows, 'like_count'),
    watches: sum(rows, 'watch_count'),
    conversion: conversionRate(rows),
    productViews: sum(rows, 'product_view_count'),
    updated,
  }
}

function status(show, results) {
  if (show && !show.ended_at) return show.started_at ? '방송 중' : '방송 전'
  return results.length ? '집계완료' : '집계 전'
}

export function dashboard(results, broadcasts, period) {
  const { broadcast_key, start_date, end_date } = period
  const broadcastKeys = broadcasts && new Set(broadcasts.map(show => show.route_key))
  const rows = results.filter(row =>
    (!broadcast_key || row.broadcast_key === broadcast_key) &&
    (!broadcastKeys || broadcastKeys.has(row.broadcast_key)))
  const byKey = groupBy(rows, row => row.broadcast_key)
  const shows = new Map()
  const finished = []
  for (const show of broadcasts ?? []) {
    const key = show.route_key
    if (broadcast_key && key !== broadcast_key) continue
    const start = timestamp(show.started_at)
    const end = timestamp(show.ended_at)
    const date = start == null ? '' : kstDate(start)
    const inPeriod = date >= start_date && date <= end_date
    if (!inPeriod && !byKey.has(key)) continue
    const duration = start != null && end != null && end >= start ? end - start : null
    if (inPeriod && show.ended_at && byKey.has(key)) finished.push({ duration })
    shows.set(key, { ...show, start, duration })
    if (!byKey.has(key)) byKey.set(key, [])
  }
  const table = []
  for (const [key, items] of byKey) {
    const show = shows.get(key)
    table.push({
      key, title: show?.title || key, start: show?.start, duration: show?.duration,
      ...summarize(items), status: status(show, items),
    })
  }
  return {
    ...summarize(rows), rows, table, count: finished.length,
    duration: sum(finished, 'duration'),
  }
}

function isLive(row) {
  return row.status === '방송 중'
}

function isBottomRow(row) {
  return row.start == null || (!isLive(row) && row.updated == null)
}

function compareValues(left, right, descending) {
  const empty = value => value == null || value === ''
  if (empty(left) || empty(right)) return Number(empty(left)) - Number(empty(right))
  const order = typeof left === 'string' ? left.localeCompare(right, 'ko') : left - right
  return descending ? -order : order
}

export function sortedRows(rows, key = null, descending = true) {
  return [...rows].sort((a, b) => {
    const group = Number(isBottomRow(a)) - Number(isBottomRow(b))
    if (group) return group
    if (key) return compareValues(a[key], b[key], descending)
    return Number(isLive(b)) - Number(isLive(a)) || compareValues(a.start, b.start, true)
  })
}

export function format(value, unit = '') {
  if (value == null) return '수집 전'
  if (unit === '시간') {
    const minutes = Math.floor(value / 60000)
    if (value > 0 && minutes === 0) return '1분 미만'
    if (minutes < 60) return `${minutes}분`
    const hours = Math.floor(minutes / 60)
    const remainder = minutes % 60
    return remainder ? `${hours}시간 ${remainder}분` : `${hours}시간`
  }
  return value.toLocaleString('ko-KR') + unit
}

export function isEmptyMetric(value) {
  return value == null || value === 0
}

export const broadcastColumns = [
  { key: 'title', label: '라이브쇼핑명' },
  { key: 'start', label: '시작 시각' },
  { key: 'duration', label: '진행 시간', unit: '시간' },
  { key: 'gross', label: '총결제액', unit: '원', type: 'sales' },
  { key: 'refund', label: '환불액', unit: '원', type: 'sales' },
  { key: 'amount', label: '결제금액', unit: '원', type: 'sales' },
  { key: 'orders', label: '결제 주문 수', unit: '건', type: 'sales' },
  { key: 'quantity', label: '결제 상품 수', unit: '개', type: 'sales' },
  { key: 'likes', label: '종료 방송 좋아요', unit: '개', type: 'likes' },
  { key: 'watches', label: '누적 시청 수', unit: '회', type: 'all' },
  { key: 'productViews', label: '상품 조회수', unit: '회', type: 'sales' },
  { key: 'chats', label: '채팅 수', unit: '건', type: 'chat' },
  { key: 'updated', label: '마지막 집계' },
  { key: 'status', label: '상태' },
]

const statsKeys = [
  'chats', 'likes', 'duration', 'status',
  'amount', 'orders', 'quantity', 'views',
  'gross', 'refund', 'start', 'updated',
  'watches', 'productViews',
]
const statsColumns = statsKeys.map(key => key === 'views'
  ? { key, label: '조회수', unit: '회' }
  : broadcastColumns.find(column => column.key === key))

export function positiveCardsFirst(cards, isPositive) {
  return [...cards.filter(isPositive), ...cards.filter(card => !isPositive(card))]
}

export function broadcastStatsCards(row, views, valuesFirst = false, loading = false) {
  const values = { ...row, views }
  const cards = statsColumns
    .filter(({ key }) => row || loading || key === 'views')
    .map(column => ({
      ...column,
      value: broadcastCell(values, column),
      empty: column.unit ? isEmptyMetric(values[column.key]) : values[column.key] == null,
      positive: Boolean(column.unit && values[column.key] > 0),
    }))
  return valuesFirst && !loading ? positiveCardsFirst(cards, card => card.positive) : cards
}

export function broadcastCell(row, { key, unit }, failedShows = false) {
  if (failedShows && ['start', 'duration', 'status'].includes(key)) return '조회 실패'
  if (key === 'likes' && row.likes == null) return '미집계'
  if (key === 'duration' && row.duration == null) return '—'
  if (key === 'start') return formatDateTime(row.start)
  if (key === 'updated') return row.updated == null ? '수집 전' : formatDateTime(row.updated)
  return format(row[key], unit)
}
