const clock = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit',
  hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
})

function clockParts(value) {
  if (value == null || value === '') return null
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return null
  return Object.fromEntries(
    clock.formatToParts(date).map(({ type, value }) => [type, value]),
  )
}

export function formatDateTime(value) {
  const parts = clockParts(value)
  if (!parts) return '—'
  const { year, month, day, hour, minute } = parts
  return `${year.slice(-2)}. ${month}. ${day}. ${hour}:${minute}`
}

export function runTimeTitles(runs, firstVisible = -1, lastVisible = -1) {
  const times = runs.map(run => clockParts(run.started_at))
  const dates = times.map(parts => parts && `${parts.year}-${parts.month}-${parts.day}`)
  const showDate = dates.map((date, index) => date !== null && date !== dates[index - 1])
  if (firstVisible >= 0 && firstVisible <= lastVisible &&
      !showDate.slice(firstVisible, lastVisible + 1).some(Boolean)) {
    showDate[firstVisible] = true
  }

  return times.map((parts, index) => {
    if (!parts) return '—'
    const { month, day, hour, minute } = parts
    const time = `${hour}:${minute}`
    return showDate[index] ? `${month}/${day} ${time}` : time
  })
}

export function runYearLabel(runs) {
  const years = runs.map(run => clockParts(run.started_at)?.year).filter(Boolean)
  if (!years.length) return ''
  const first = String(Math.min(...years)).slice(-2)
  const last = String(Math.max(...years)).slice(-2)
  return `(기준 연도: ${first === last ? first : first + '~' + last}년)`
}

export function formatDate(value) {
  if (!value) return '—'
  const [year, month, day] = value.split('-')
  return `${year.slice(-2)}. ${month}. ${day}.`
}
