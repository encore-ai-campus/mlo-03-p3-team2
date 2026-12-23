import { reactive } from 'vue'
import { formatAired } from '../../../shared/format.js'
import { fetchTempShorts } from '../api/tempShorts.js'
import demoData from './demoBroadcasts.js'

const FIRST_HOUR = 10

// 예고 방송은 다음 정각부터 순서대로 배정하고 자정부터 오전 9시대는 건너뛴다.
export function assignStartTimes(schedule, now = new Date()) {
  const time = new Date(now)
  time.setHours(time.getHours() + 1, 0, 0, 0)
  schedule.forEach((item, index) => {
    while (time.getHours() < FIRST_HOUR) time.setHours(time.getHours() + 1)
    item.startAt = time.getTime()
    time.setMinutes(time.getMinutes() + (index % 3 === 2 ? 90 : 60))
  })
}

assignStartTimes(demoData.SCHEDULE)
for (const replay of demoData.REPLAYS) replay.aired = formatAired(replay.daysAgo)

const GROUPS = {
  live: demoData.LIVES,
  upcoming: demoData.SCHEDULE,
  clip: demoData.CLIPS,
  replay: demoData.REPLAYS,
}
for (const [type, items] of Object.entries(GROUPS)) {
  for (const item of items) item.type = type
}

export const { CATEGORIES, CHANNELS, COUPONS, KEYWORDS } = demoData

// 시청자 수가 주기적으로 바뀌므로 반응형으로 제공한다.
export const broadcasts = reactive(GROUPS)

export function applyTempShorts(clips, shorts) {
  clips.forEach((clip, index) => {
    const short = shorts[index]
    if (!short) return
    clip.video = short.video_url
    if (short.thumbnail_url) clip.cover = short.thumbnail_url
  })
}

let tempShortsPromise
export function loadTempShorts() {
  tempShortsPromise ??= fetchTempShorts().then((shorts) => {
    if (!shorts.length) tempShortsPromise = undefined
    else applyTempShorts(broadcasts.clip, shorts)
  })
  return tempShortsPromise
}

const allBroadcasts = Object.values(broadcasts).flat()
const byId = new Map(allBroadcasts.map((item) => [item.id, item]))
const byRouteId = new Map(allBroadcasts.map((item) => [String(item.routeId), item]))

export const findBroadcast = (id) => byId.get(id)
export const findBroadcastByRoute = (routeId) => byRouteId.get(String(routeId))
export const channelOf = (item) => CHANNELS[item.channel]
export const categoryName = (id) => CATEGORIES.find((category) => category.id === id)?.name ?? ''
