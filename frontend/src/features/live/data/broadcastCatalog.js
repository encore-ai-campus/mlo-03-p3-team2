import { reactive } from 'vue'
import { formatAired } from '../../../shared/format.js'
import demoData from './demoBroadcasts.js'

for (const replay of demoData.REPLAYS) replay.aired = formatAired(replay.daysAgo)

const GROUPS = {
  live: demoData.LIVES,
  clip: demoData.CLIPS,
  replay: demoData.REPLAYS,
}
for (const [type, items] of Object.entries(GROUPS)) {
  for (const item of items) item.type = type
}

export const { CATEGORIES, CHANNELS, KEYWORDS } = demoData

// 시청자 수가 주기적으로 바뀌므로 반응형으로 제공한다.
export const broadcasts = reactive(GROUPS)

const allBroadcasts = Object.values(broadcasts).flat()
const byId = new Map(allBroadcasts.map((item) => [item.id, item]))
const byRouteId = new Map(allBroadcasts.map((item) => [String(item.routeId), item]))

export const findBroadcast = (id) => byId.get(id)
export const findBroadcastByRoute = (routeId) => byRouteId.get(String(routeId))
export const channelOf = (item) => CHANNELS[item.channel]
export const categoryName = (id) => CATEGORIES.find((category) => category.id === id)?.name ?? ''
