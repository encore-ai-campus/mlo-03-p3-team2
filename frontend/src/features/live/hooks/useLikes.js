import { onMounted, onUnmounted, ref, watch } from 'vue'
import { useEventListener } from '../../../shared/hooks/useEventListener.js'
import { useToast } from '../../../shared/hooks/useToast.js'
import { readSession } from '../../auth/data/session.js'
import { useSession } from '../../auth/hooks/useSession.js'
import { connectLikes } from '../api/likeSocket.js'
import { fetchBroadcastLikes, toggleBroadcastLike } from '../api/liveBroadcasts.js'

const EMOJIS = ['❤️', '💖', '💗', '💜', '🧡', '💛']
const MAX_HEARTS = 36
const random = (min, max) => Math.floor(Math.random() * (max - min + 1)) + min
const isLikeCount = (value) => Number.isInteger(value) && value >= 0

export function useLikes(item) {
  const { showToast } = useToast()
  const { user } = useSession()
  const routeKey = item.broadcastRouteKey || item.routeId
  const clientId = globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random()}`
  const likes = ref(null)
  const isLiked = ref(false)
  const hearts = ref([])
  let nextId = 0
  let isSaving = false
  let hasLikeState = false
  let socketVersion = 0
  let connection

  function applyLikes(result, versionAtRequest) {
    if (!result.ok || typeof result.data?.is_liked !== 'boolean'
      || !isLikeCount(result.data.like_count)) return false
    if (socketVersion === versionAtRequest) likes.value = result.data.like_count
    isLiked.value = result.data.is_liked
    hasLikeState = true
    return true
  }

  function applySocketCount({ like_count }) {
    if (!isLikeCount(like_count)) return false
    socketVersion += 1
    likes.value = like_count
    return true
  }

  function connect() {
    connection?.close()
    connection = connectLikes(routeKey, {
      onReady: applySocketCount,
      onLike(event) {
        if (applySocketCount(event) && event.is_liked === true && event.client_id !== clientId) {
          spawnHeart(false)
        }
      },
    })
  }

  onMounted(connect)
  onUnmounted(() => connection?.close())
  useEventListener(() => window, 'pagehide', () => connection?.close())
  useEventListener(() => window, 'pageshow', (event) => { if (event.persisted) connect() })

  watch(() => user.value?.login_id, async (_, __, onCleanup) => {
    const controller = new AbortController()
    onCleanup(() => controller.abort())
    hasLikeState = false
    isLiked.value = false
    const token = readSession()?.access_token
    const versionAtRequest = socketVersion
    try {
      const result = await fetchBroadcastLikes(routeKey, token, controller.signal)
      if (!controller.signal.aborted && readSession()?.access_token === token) {
        applyLikes(result, versionAtRequest)
      }
    } catch {
      // 기존 서버 응답이나 조회 실패 시 클릭 누적 API를 호출하지 않는다.
    }
  }, { immediate: true, flush: 'sync' })

  function spawnHeart(isMine) {
    if (hearts.value.length >= MAX_HEARTS) return
    hearts.value.push({
      id: nextId++,
      isMine,
      emoji: EMOJIS[random(0, EMOJIS.length - 1)],
      style: {
        '--x': `${random(-46, 30)}px`,
        '--r': `${random(-30, 30)}deg`,
        '--d': `${random(1800, 2800)}ms`,
      },
    })
  }

  function removeHeart(id) {
    hearts.value = hearts.value.filter((heart) => heart.id !== id)
  }

  async function like() {
    if (isSaving) return
    const token = readSession()?.access_token
    const loginMessage = '로그인 후 좋아요를 누를 수 있어요.'
    if (!token) return showToast(loginMessage)
    if (!hasLikeState) return showToast('좋아요 상태를 불러오지 못했어요.')
    isSaving = true
    const versionAtRequest = socketVersion
    try {
      const result = await toggleBroadcastLike(routeKey, token, clientId)
      if (readSession()?.access_token !== token) return
      if (result.status === 401) return showToast(loginMessage)
      if (!applyLikes(result, versionAtRequest)) throw new Error()
      if (isLiked.value) spawnHeart(true)
    } catch {
      showToast('좋아요를 반영하지 못했어요.')
    } finally {
      isSaving = false
    }
  }

  return { likes, isLiked, hearts, like, removeHeart }
}
