import { computed, ref, watch } from 'vue'
import { readSession } from '../../auth/data/session.js'
import { useToast } from '../../../shared/hooks/useToast.js'
import { useSession } from '../../auth/hooks/useSession.js'
import { fetchBroadcastLikes, toggleBroadcastLike } from '../api/liveBroadcasts.js'
import { requestVideoLikes } from '../api/videoAssets.js'

const EMOJIS = ['❤️', '💖', '💗', '💜', '🧡', '💛']
const MAX_HEARTS = 36
const random = (min, max) => Math.floor(Math.random() * (max - min + 1)) + min
const isLikeCount = (count) => Number.isInteger(count) && count >= 0

export function useLikes(item, hasStreamEnded = () => false) {
  const { showToast } = useToast()
  const { user } = useSession()
  const { type, routeId } = item
  const isLive = type === 'live'
  const isLikeDisabled = computed(() => isLive && Boolean(item.isEnded || hasStreamEnded()))
  const clientId = item.type === 'live' && !item.isEnded
    ? globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random()}`
    : undefined
  const likes = ref(null)
  const isLiked = ref(false)
  const hearts = ref([])
  let nextId = 0
  let isSaving = false
  let hasLikeState = false
  let socketVersion = 0
  let stateController

  function applyLikes(result, versionAtRequest) {
    if (!result.ok || typeof result.data?.is_liked !== 'boolean'
      || !isLikeCount(result.data.like_count)) return false
    if (socketVersion === versionAtRequest) likes.value = result.data.like_count
    isLiked.value = result.data.is_liked
    hasLikeState = true
    return true
  }

  function onLikes({ type, like_count, client_ids }) {
    if (!clientId || (type !== 'ready' && type !== 'like') || !isLikeCount(like_count)) return
    socketVersion += 1
    likes.value = like_count
    if (type !== 'like' || !Array.isArray(client_ids)) return
    for (const id of client_ids) {
      if (hearts.value.length >= MAX_HEARTS) break
      if (typeof id === 'string' && id.length > 0 && id.length <= 64 && id !== clientId) {
        spawnHeart(false)
      }
    }
  }

  watch(() => user.value?.login_id, async (_, __, onCleanup) => {
    const controller = new AbortController()
    stateController = controller
    onCleanup(() => controller.abort())
    if (socketVersion === 0) likes.value = null
    isLiked.value = false
    hasLikeState = false
    const token = readSession()?.access_token
    const versionAtRequest = socketVersion
    try {
      const result = isLive
        ? await fetchBroadcastLikes(routeId, token, controller.signal)
        : await requestVideoLikes(type, routeId, token, { signal: controller.signal })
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
    if (isLikeDisabled.value) return showToast('방송이 끝나 좋아요를 누를 수 없어요.')
    if (isSaving) return
    const token = readSession()?.access_token
    const loginMessage = '로그인 후 좋아요를 누를 수 있어요.'
    if (!token) return showToast(loginMessage)
    if (!hasLikeState) return showToast('좋아요 상태를 불러오지 못했어요.')
    isSaving = true
    const { signal } = stateController
    const versionAtRequest = socketVersion
    try {
      const result = isLive
        ? await toggleBroadcastLike(routeId, token, clientId)
        : await requestVideoLikes(type, routeId, token, { method: 'POST' })
      if (signal.aborted || readSession()?.access_token !== token) return
      if (result.status === 401) return showToast(loginMessage)
      if (result.status === 429) return showToast('잠시 후 다시 눌러 주세요.')
      if (!applyLikes(result, versionAtRequest)) throw new Error()
      if (isLiked.value) spawnHeart(true)
    } catch {
      if (!signal.aborted && readSession()?.access_token === token) {
        showToast('좋아요를 반영하지 못했어요.')
      }
    } finally {
      isSaving = false
    }
  }

  return { likes, isLiked, isLikeDisabled, hearts, like, removeHeart, onLikes }
}
