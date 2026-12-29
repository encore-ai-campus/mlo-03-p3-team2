import { ref } from 'vue'
import { readSession } from '../../auth/data/session'
import { useToast } from '../../../shared/hooks/useToast'
import { toggleBroadcastLike } from '../api/liveBroadcasts'

const EMOJIS = ['❤️', '💖', '💗', '💜', '🧡', '💛']
const MAX_HEARTS = 36
const random = (min, max) => Math.floor(Math.random() * (max - min + 1)) + min

export function useLikes(item) {
  const { showToast } = useToast()
  const likes = ref(item.likes ?? 0)
  const hearts = ref([])
  let nextId = 0
  let isSaving = false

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
    isSaving = true
    try {
      const result = await toggleBroadcastLike(item.broadcastRouteKey || item.routeId, token)
      if (result.status === 401) return showToast(loginMessage)
      if (!result.ok || !Number.isFinite(result.data?.like_count)) throw new Error()
      if (result.data.like_count > likes.value) spawnHeart()
      likes.value = result.data.like_count
    } catch {
      showToast('좋아요를 반영하지 못했어요.')
    } finally {
      isSaving = false
    }
  }

  return { likes, hearts, like, removeHeart }
}
