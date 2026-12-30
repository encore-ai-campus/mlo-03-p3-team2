const DAY_MS = 864e5
const WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토']
const PEXELS = 'https://images.pexels.com/photos/'

export const formatNumber = (value) => Number(value).toLocaleString('ko-KR')

const dateFormat = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short' })

export function formatOrderDate(value) {
  // User DB 연결은 UTC를 사용한다. 오프셋이 없는 주문 시각도 UTC로 읽는다.
  const timestamp = /(?:Z|[+-]\d{2}:\d{2})$/.test(value) ? value : `${value}Z`
  const date = new Date(timestamp)
  return Number.isNaN(date.getTime()) ? null : dateFormat.format(date)
}

export function formatCompact(value) {
  const shorten = (unit, digits) => (value / unit).toFixed(digits).replace(/\.0$/, '')
  if (value >= 1e8) return `${shorten(1e8, 1)}억`
  if (value >= 1e4) return `${shorten(1e4, value >= 1e5 ? 0 : 1)}만`
  return formatNumber(value)
}

const pad = (value) => String(value).padStart(2, '0')

export function formatDuration(seconds) {
  const total = Math.max(0, Math.floor(seconds))
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  return hours
    ? `${hours}:${pad(minutes)}:${pad(total % 60)}`
    : `${minutes}:${pad(total % 60)}`
}

export function formatCountdown(ms) {
  const total = Math.max(0, Math.floor(ms / 1000))
  return [Math.floor(total / 3600), Math.floor((total % 3600) / 60), total % 60].map(pad).join(':')
}

const midnight = (date) => new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime()

export function formatDay(timestamp, now = Date.now()) {
  const date = new Date(timestamp)
  const days = Math.round((midnight(date) - midnight(new Date(now))) / DAY_MS)
  if (days === 0) return '오늘'
  if (days === 1) return '내일'
  return `${date.getMonth() + 1}.${date.getDate()}(${WEEKDAYS[date.getDay()]})`
}

export function formatDayTime(timestamp, now = Date.now()) {
  const date = new Date(timestamp)
  const hours = date.getHours()
  const time = `${hours < 12 ? '오전' : '오후'} ${hours % 12 || 12}:${pad(date.getMinutes())}`
  return `${formatDay(timestamp, now)} ${time}`
}

export function formatStart(timestamp, now = Date.now()) {
  const minutes = Math.ceil((timestamp - now) / 60000)
  if (minutes <= 0) return '곧 시작'
  if (minutes < 60) return `${minutes}분 후 시작`
  const date = new Date(timestamp)
  return `${formatDay(timestamp, now)} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function formatAired(daysAgo, now = Date.now()) {
  const date = new Date(now - daysAgo * DAY_MS)
  return `${date.getMonth() + 1}.${date.getDate()}`
}

// 숫자는 Pexels 사진 ID로, 그 외 값은 이미지 주소로 사용한다.
export function imageUrl(source, width, height) {
  if (!/^\d+$/.test(String(source))) return String(source)
  return `${PEXELS}${source}/pexels-photo-${source}.jpeg`
    + `?auto=compress&cs=tinysrgb&fit=crop&w=${width}&h=${height}`
}
