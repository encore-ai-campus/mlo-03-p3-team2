import { ref, watch } from 'vue'
import { readSession } from '../../auth/data/session'
import { useToast } from '../../../shared/hooks/useToast'
import { useSession } from '../../auth/hooks/useSession'
import { fetchBroadcastLikes, toggleBroadcastLike } from '../api/liveBroadcasts'

const EMOJIS = ['❤️', '💖', '💗', '💜', '🧡', '💛']
const MAX_HEARTS = 36
const random = (min, max) => Math.floor(Math.random() * (max - min + 1)) + min

export function useLikes(item) {
  const { showToast } = useToast()
  const { user } = useSession()
  const routeKey = item.broadcastRouteKey || item.routeId
  const likes = ref(null)
  const isLiked = ref(false)
  const hearts = ref([])
  let nextId = 0
  let isSaving = false

  function applyLikes(result) {
    if (!result.ok || typeof result.data?.is_liked !== 'boolean'
      || !Number.isInteger(result.data.like_count) || result.data.like_count < 0) return false
    likes.value = result.data.like_count
    isLiked.value = result.data.is_liked
    return true
  }

  watch(() => user.value?.login_id, async (_, __, onCleanup) => {
    const controller = new AbortController()
    onCleanup(() => controller.abort())
    likes.value = null
    isLiked.value = false
    const token = readSession()?.access_token
    try {
      const result = await fetchBroadcastLikes(routeKey, token, controller.signal)
      if (!controller.signal.aborted && readSession()?.access_token === token) applyLikes(result)
    } catch {
      // 기존 서버 응답이나 조회 실패 시 클릭 누적 API를 호출하지 않는다.
    }
  }, { immediate: true, flush: 'sync' })

  function spawnHeart() {
    if (hearts.value.length > MAX_HEARTS) return
    hearts.value.push({
      id: nextId++,
      isMine: true,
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
    if (likes.value === null) return showToast('좋아요 상태를 불러오지 못했어요.')
    isSaving = true
    try {
      const result = await toggleBroadcastLike(routeKey, token)
      if (readSession()?.access_token !== token) return
      if (result.status === 401) return showToast(loginMessage)
      if (!applyLikes(result)) throw new Error()
      if (isLiked.value) spawnHeart()
    } catch {
      showToast('좋아요를 반영하지 못했어요.')
    } finally {
      isSaving = false
    }
  }

  return { likes, isLiked, hearts, like, removeHeart }
}
