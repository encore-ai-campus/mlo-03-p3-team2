import { reactive } from 'vue'
import { formatAired } from '../../../shared/format.js'
import { fetchLiveBroadcasts } from '../api/liveBroadcasts.js'
import { fetchTempShorts } from '../api/tempShorts.js'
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

// 송출 중인 방송을 최근에 시작한 순서로 목업보다 앞에 둔다. 상품은 아직 표시하지 않는다.
export function applyLiveBroadcasts(items) {
  const demos = broadcasts.live.filter((item) => !item.isStudio)
  const onAir = items
    .filter((item) => item.started_at && !item.ended_at)
    .sort((a, b) => Date.parse(b.started_at) - Date.parse(a.started_at))
  const lives = onAir.map(({ route_key: routeKey, title, channel, started_at: startedAt }) => ({
    id: `s${routeKey}`,
    routeId: routeKey,
    type: 'live',
    isStudio: true,
    featured: true,
    channel: 'enshora',
    channelName: channel.name,
    categoryLabel: '실시간 방송',
    title,
    emoji: '🎥',
    theme: ['#ffc1cc', '#e8283f'],
    viewers: 0,
    likes: 0,
    startedMin: Math.max(0, Math.floor((Date.now() - Date.parse(startedAt)) / 60_000)),
    products: [],
  }))
  broadcasts.live = [...lives, ...demos]
}

export async function loadLiveBroadcasts(signal) {
  const items = await fetchLiveBroadcasts(signal)
  if (!signal?.aborted) applyLiveBroadcasts(items)
}

export function applyTempShorts(clips, shorts) {
  clips.forEach((clip, index) => {
    const short = shorts[index]
    if (!short) return
    clip.video = short.video_url
    if (short.thumbnail_url) clip.cover = short.thumbnail_url
    if (typeof short.title === 'string' && short.title) clip.title = short.title
    if (typeof short.description === 'string' && short.description) {
      clip.description = short.description
    }
    if (typeof short.category === 'string' && short.category) {
      clip.categoryLabel = short.category
      clip.category = 'food'
    }
    if (typeof short.channel_name === 'string' && short.channel_name) {
      clip.channelName = short.channel_name
    }
    if (typeof short.notice === 'string' && short.notice) clip.notice = short.notice
    if (Number.isFinite(short.duration_sec) && short.duration_sec > 0) {
      clip.sec = short.duration_sec
    }
    if (Number.isFinite(short.views) && short.views >= 0) clip.views = short.views
    if (Number.isFinite(short.likes) && short.likes >= 0) clip.likes = short.likes
    if (typeof short.product_name === 'string' && short.product_name) {
      const prev = clip.products?.[0] ?? {}
      clip.products = [{
        ...prev,
        name: short.product_name,
        price: Number.isFinite(short.product_price) && short.product_price >= 0
          ? short.product_price
          : (prev.price ?? 19900),
        stock: Number.isFinite(short.product_stock) && short.product_stock >= 0
          ? short.product_stock
          : (prev.stock ?? 50),
        emoji: (typeof short.product_emoji === 'string' && short.product_emoji)
          || prev.emoji
          || '🍽️',
        image_url: short.thumbnail_url || undefined,
        img: short.thumbnail_url || clip.cover || prev.img,
      }]
    }
  })
}

export const tempShortsState = reactive({
  isLoading: false,
  isLoaded: false,
})

let tempShortsPromise
export function loadTempShorts() {
  if (!tempShortsPromise) {
    tempShortsState.isLoading = true
    tempShortsPromise = fetchTempShorts(undefined, {
      shuffle: true,
      limit: broadcasts.clip.length,
    }).then((shorts) => {
      if (!shorts.length) {
        tempShortsPromise = undefined
      } else {
        applyTempShorts(broadcasts.clip, shorts)
        tempShortsState.isLoaded = true
      }
    }).finally(() => {
      tempShortsState.isLoading = false
    })
  }
  return tempShortsPromise
}

export function appendTempShorts(clips, shorts, register) {
  const templates = clips.slice()
  let nextSeq = clips.reduce((max, item) => Math.max(max, Number(item.routeId) - 300 || 0), clips.length)
  const added = []
  for (const short of shorts) {
    nextSeq += 1
    const base = templates[(nextSeq - 1) % templates.length]
    const next = {
      ...base,
      id: `c${nextSeq}`,
      routeId: 300 + nextSeq,
      type: 'clip',
      products: (base.products ?? []).map((product) => ({ ...product })),
    }
    applyTempShorts([next], [short])
    clips.push(next)
    register?.(next)
    added.push(next)
  }
  return added
}

const allBroadcasts = Object.values(broadcasts).flat()
const byId = new Map(allBroadcasts.map((item) => [item.id, item]))
const byRouteId = new Map(allBroadcasts.map((item) => [String(item.routeId), item]))

function registerBroadcast(item) {
  byId.set(item.id, item)
  byRouteId.set(String(item.routeId), item)
}

// 숏클립 끝에 도달하면 다음 랜덤 10개를 이어 붙여 끊김 없이 재생한다.
let moreTempShortsPromise
export function loadMoreTempShorts(limit = 10) {
  moreTempShortsPromise ??= fetchTempShorts(undefined, {
    shuffle: true,
    limit,
  }).then((shorts) => (
    shorts.length ? appendTempShorts(broadcasts.clip, shorts, registerBroadcast) : []
  )).finally(() => {
    moreTempShortsPromise = undefined
  })
  return moreTempShortsPromise
}

export const findBroadcast = (id) => byId.get(id)
export const findBroadcastByRoute = (routeId) => (
  broadcasts.live.find((item) => item.isStudio && String(item.routeId) === String(routeId))
  ?? byRouteId.get(String(routeId))
)
export const channelOf = (item) => {
  const base = CHANNELS[item.channel]
  if (!item.channelName) return base
  return base
    ? { ...base, name: item.channelName }
    : { name: item.channelName, color: '#111', emoji: '🎬' }
}
export const categoryName = (id) => CATEGORIES.find((category) => category.id === id)?.name ?? ''
