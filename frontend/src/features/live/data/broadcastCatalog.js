import { computed, reactive } from 'vue'
import { formatDay } from '../../../shared/format.js'
import { fetchCategories, fetchPopularKeywords } from '../api/catalog.js'
import { fetchBroadcastDetail, fetchLiveBroadcasts } from '../api/liveBroadcasts.js'
import {
  fetchVideoClips, fetchVideoReplays, fetchVideoClipDetail, fetchVideoReplayDetail,
} from '../api/videoAssets.js'

export const categories = reactive([])
export const keywords = reactive([])
export const broadcasts = reactive({ live: [], clip: [], replay: [] })
const state = () => ({ isLoading: false, error: '' })
export const catalogState = reactive({
  categories: state(), keywords: state(),
  // 주기적으로 다시 조회하므로 첫 조회가 끝났는지를 따로 기록한다.
  live: { ...state(), isReady: false, isStarting: false },
  clip: { ...state(), nextAfterId: 0 },
  replay: { ...state(), nextAfterId: 0 },
})

export const categoryName = (code) => categories.find((c) => c.code === code)?.name || code || '미분류'

function mediaFields(item) {
  const date = item.ended_at || item.started_at || item.created_at
  return {
    routeId: String(item.route_key),
    title: item.title,
    description: item.description || '',
    cover: item.thumbnail_url,
    video: item.video_url,
    theme: [item.theme_color_primary || '#ffd6e0', item.theme_color_secondary || '#e8283f'],
    sec: item.duration_sec || 0,
    views: item.view_count || 0,
    likes: item.like_count || 0,
    aired: date ? formatDay(date) : '',
  }
}

export function normalizeProduct(p) {
  return {
    id: p.id, name: p.name, price: p.sale_price ?? p.price ?? p.list_price,
    list_price: p.list_price, discount_rate: p.discount_rate, stock: p.stock_qty,
    img: p.image_url, image_url: p.image_url,
  }
}

export function normalizeLive(item) {
  const isLoop = Boolean(item.video_url?.startsWith('/media/live-loops/'))
  const products = item.products ?? (item.representative_product ? [item.representative_product] : [])
  return {
    ...mediaFields(item),
    id: String(item.id),
    dbId: item.id,
    type: item.broadcast_type || 'live',
    featured: Boolean(item.is_featured),
    isLoop,
    loopVideo: isLoop ? item.video_url : null,
    isStudio: Boolean(!isLoop && item.started_at && !item.ended_at),
    isEnded: Boolean(item.ended_at),
    video: isLoop ? null : item.video_url,
    category: item.category || '',
    notice: item.notice_text || '',
    viewers: item.viewer_count || 0,
    startedAt: Date.parse(item.started_at) || 0,
    startedMin: item.started_at
      ? Math.max(0, Math.floor((Date.now() - Date.parse(item.started_at)) / 60000)) : 0,
    products: products.map(normalizeProduct),
  }
}

function normalizeVideo(item) {
  return {
    ...mediaFields(item),
    id: `v-${item.id}`,
    type: item.asset_type,
    broadcastId: item.broadcast_id,
    broadcastRouteKey: item.broadcast_key
      || (item.asset_type === 'replay' ? String(item.route_key) : null),
    get category() {
      return categories.find((c) => c.id === item.category_id)?.code || ''
    },
    products: [],
  }
}

async function load(key, action, message, signal) {
  const status = catalogState[key]
  status.isLoading = true
  const stop = () => { status.isLoading = false }
  signal?.addEventListener('abort', stop)
  if (key !== 'live') status.error = ''
  try {
    await action()
  } catch {
    if (!signal?.aborted) status.error = message
  } finally {
    signal?.removeEventListener('abort', stop)
    if (!signal?.aborted) stop()
  }
}

export function loadCategories() {
  return load('categories', async () => {
    const items = await fetchCategories()
    categories.splice(0, categories.length, { id: 'all', code: 'all', name: '전체', icon: '✨' },
      ...items.filter((c) => c.code !== 'all').map((c) => ({ ...c, icon: c.icon_emoji })))
  }, '카테고리를 불러오지 못했어요.')
}

export function loadKeywords() {
  return load('keywords', async () => {
    const items = await fetchPopularKeywords()
    keywords.splice(0, keywords.length, ...items.map((item) => item.keyword))
  }, '인기 검색어를 불러오지 못했어요.')
}

const BANNER_LIMIT = 5

// 새로고침할 때 라이브 영역이 보였다 접히지 않게, 첫 조회 전에는 지난번 방송 유무대로 그린다.
const HAS_LIVE_KEY = 'enshora.hasLive'
const hadLive = globalThis.localStorage?.getItem(HAS_LIVE_KEY) === 'true'

export const hideLive = computed(() => {
  const { isReady, error } = catalogState.live
  return !error && !(isReady ? broadcasts.live.length : hadLive)
})

export function bannerItems() {
  if (catalogState.live.isStarting && broadcasts.replay.length) {
    return broadcasts.replay.slice(0, BANNER_LIMIT)
  }
  if (!broadcasts.live.length) {
    return catalogState.live.isReady || catalogState.live.error
      ? broadcasts.replay.slice(0, BANNER_LIMIT) : []
  }
  const lives = broadcasts.live.slice()
    .sort((a, b) => Number(b.featured) - Number(a.featured) || b.startedAt - a.startedAt)
    .slice(0, BANNER_LIMIT)
  // 라이브가 적으면 한 화면에 보이는 4장까지 최근 다시보기로 채운다.
  return [...lives, ...broadcasts.replay.slice(0, Math.max(0, 4 - lives.length))]
}

export const replayProducts = reactive(new Map())

export async function loadReplayProduct({ routeId, broadcastRouteKey }) {
  if (replayProducts.has(routeId)) return
  replayProducts.set(routeId, null)
  const detail = await fetchBroadcastDetail(broadcastRouteKey).catch(() => null)
  const product = detail?.products?.[0] ?? detail?.representative_product
  if (product) replayProducts.set(routeId, normalizeProduct(product))
}

export function loadLiveBroadcasts(signal) {
  return load('live', async () => {
    const items = await fetchLiveBroadcasts(signal)
    if (signal?.aborted) return
    broadcasts.live = items.map(normalizeLive).filter((item) => item.isStudio)
    catalogState.live.error = ''
    catalogState.live.isReady = true
    globalThis.localStorage?.setItem(HAS_LIVE_KEY, broadcasts.live.length > 0)
  }, '라이브 목록을 불러오지 못했어요.', signal)
}

function loadVideos(type, fetchPage, afterId, { categoryId, signal } = {}) {
  const status = catalogState[type]
  if (status.isLoading || afterId == null) return
  return load(type, async () => {
    const page = await fetchPage(signal, { afterId, limit: 10, shuffle: type === 'clip', categoryId })
    if (signal?.aborted) return
    const items = page.items.map(normalizeVideo)
    if (afterId === 0) broadcasts[type] = items
    else if (type === 'clip') {
      const seen = new Set(broadcasts.clip.map((item) => item.routeId))
      for (const item of items) {
        if (seen.has(item.routeId)) continue
        seen.add(item.routeId)
        broadcasts.clip.push(item)
      }
    } else broadcasts[type].push(...items)
    status.nextAfterId = page.next_after_id
  }, '영상 목록을 불러오지 못했어요.', signal)
}

let clipController
let clipOptions

// 카테고리를 바꾸면 진행 중이던 조회를 취소하고 처음부터 다시 불러온다.
export function loadClips(categoryId) {
  clipController?.abort()
  clipController = new AbortController()
  clipOptions = { categoryId, signal: clipController.signal }
  return loadVideos('clip', fetchVideoClips, 0, clipOptions)
}
export const loadReplays = () => loadVideos('replay', fetchVideoReplays, 0)
export const loadMoreClips = () => loadVideos('clip', fetchVideoClips, catalogState.clip.nextAfterId, clipOptions)
export const loadMoreReplays = () => loadVideos('replay', fetchVideoReplays, catalogState.replay.nextAfterId)

// 영상에 없는 상품·공지·좋아요는 연결된 방송에서 가져온다.
function linkBroadcast(asset, broadcast) {
  const { products, notice, likes, routeId } = normalizeLive(broadcast)
  return Object.assign(normalizeVideo(asset), {
    products, notice, likes, broadcastRouteKey: routeId,
  })
}

export async function resolveBroadcastByRoute(routeKey, signal) {
  const live = await fetchBroadcastDetail(routeKey, signal)
  if (live) {
    // 종료된 라이브는 같은 주소로 등록된 다시보기를 보여준다.
    const isEndedLive = live.broadcast_type === 'live' && live.ended_at
    const replay = isEndedLive ? await fetchVideoReplayDetail(routeKey, signal) : null
    return replay ? linkBroadcast(replay, live) : normalizeLive(live)
  }

  const asset = await fetchVideoClipDetail(routeKey, signal)
    ?? await fetchVideoReplayDetail(routeKey, signal)
  if (!asset) return null

  const key = asset.broadcast_key || asset.broadcast_id
  const linked = key && String(key) !== String(routeKey)
    ? await fetchBroadcastDetail(key, signal)
    : null
  return linked ? linkBroadcast(asset, linked) : normalizeVideo(asset)
}
