import { formatKst } from './pipelineOverview.js'

const day = 86400000
const iso = time => new Date(time).toISOString().slice(0, 10)
export const kstDate = time => iso(time + 9 * 3600000)

export function previousPeriod({ start_date, end_date, ...rest }) {
  const start = Date.parse(start_date)
  const length = Date.parse(end_date) - start + day
  return { ...rest, start_date: iso(start - length), end_date: iso(start - day) }
}

export function timestamp(value) {
  if (!value) return null
  const time = Date.parse(/(Z|[+-]\d\d:\d\d)$/i.test(value) ? value : value + 'Z')
  return Number.isFinite(time) ? time : null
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
  const rows = results.filter(row => !broadcast_key || row.broadcast_key === broadcast_key)
  const byKey = groupBy(rows, row => row.broadcast_key)
  const shows = new Map()
  const finished = []
  for (const show of broadcasts) {
    const key = show.route_key
    if (broadcast_key && key !== broadcast_key) continue
    const start = timestamp(show.started_at)
    const end = timestamp(show.ended_at)
    const date = start == null ? '' : kstDate(start)
    const inPeriod = date >= start_date && date <= end_date
    if (!inPeriod && !byKey.has(key)) continue
    const duration = start != null && end != null && end >= start ? end - start : null
    if (inPeriod && show.ended_at) finished.push({ duration })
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

export function sortedRows(rows, key, descending) {
  return [...rows].sort((a, b) => {
    const left = a[key]
    const right = b[key]
    const empty = value => value == null || value === ''
    if (empty(left) || empty(right)) return Number(empty(left)) - Number(empty(right))
    const order = typeof left === 'string' ? left.localeCompare(right, 'ko') : left - right
    return descending ? -order : order
  })
}

export function format(value, unit = '') {
  if (value == null) return '수집 전'
  if (unit === '시간') {
    const seconds = Math.floor(value / 1000)
    return [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60]
      .map(n => String(n).padStart(2, '0')).join(':')
  }
  return value.toLocaleString('ko-KR') + unit
}

export const broadcastColumns = [
  { key: 'title', label: '라이브쇼핑명' },
  { key: 'start', label: '시작 시각(KST)' },
  { key: 'duration', label: '진행 시간', unit: '시간' },
  { key: 'gross', label: '총결제액', unit: '원', type: 'sales' },
  { key: 'refund', label: '환불액', unit: '원', type: 'sales' },
  { key: 'amount', label: '결제금액', unit: '원', type: 'sales' },
  { key: 'orders', label: '주문 수', unit: '건', type: 'sales' },
  { key: 'quantity', label: '결제 상품 수', unit: '개', type: 'sales' },
  { key: 'likes', label: '종료 방송 좋아요', unit: '개', type: 'likes' },
  { key: 'watches', label: '누적 시청 수', unit: '회', type: 'all' },
  { key: 'productViews', label: '상품 조회 수', unit: '회', type: 'sales' },
  { key: 'chats', label: '채팅 수', unit: '건', type: 'chat' },
  { key: 'updated', label: '마지막 집계' },
  { key: 'status', label: '상태' },
]

const dateTime = new Intl.DateTimeFormat('ko-KR', {
  timeZone: 'Asia/Seoul', dateStyle: 'short', timeStyle: 'medium',
})
export function broadcastCell(row, { key, unit }, failedShows = false) {
  if (failedShows && ['start', 'duration', 'status'].includes(key)) return '조회 실패'
  if (key === 'likes' && row.likes == null) return '미집계'
  if (key === 'duration' && row.duration == null) return '—'
  if (key === 'start') return row.start == null ? '—' : dateTime.format(row.start)
  if (key === 'updated') return row.updated == null ? '수집 전' : formatKst(new Date(row.updated))
  return format(row[key], unit)
}
