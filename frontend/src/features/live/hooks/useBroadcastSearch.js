import { searchBroadcasts } from '../api/catalog.js'
import { normalizeLive } from '../data/broadcastCatalog.js'
import { useSearchResults } from './useSearchResults.js'

const broadcastDate = new Intl.DateTimeFormat('ko-KR', {
  timeZone: 'Asia/Seoul', month: 'long', day: 'numeric',
})

export function normalizeSearchBroadcast(row, now = Date.now()) {
  const item = normalizeLive(row)
  const airedAt = row.ended_at || row.started_at
  const elapsed = row.started_at && row.ended_at
    ? Math.floor((Date.parse(row.ended_at) - item.startedAt) / 1000) : 0
  if (item.type === 'replay' || item.isEnded) item.type = 'replay'
  else if (!item.isLoop && !(item.isStudio && item.startedAt <= now)) item.type = 'scheduled'
  return {
    ...item,
    routeType: row.broadcast_type,
    title: row.video_title || item.title,
    aired: airedAt ? broadcastDate.format(new Date(airedAt)) : '',
    sec: item.sec || Math.max(0, elapsed),
  }
}

export function useBroadcastSearch() {
  const { results, load, reset } = useSearchResults()

  function search(keyword, page) {
    if (!keyword) return reset()
    return load(async (signal) => {
      const data = await searchBroadcasts(keyword, page, signal)
      return { ...data, items: data.items.map((row) => normalizeSearchBroadcast(row)) }
    })
  }

  return { results, search }
}
