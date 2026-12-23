import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'

const EMOJIS = ['❤️', '💖', '💗', '💜', '🧡', '💛']
const MAX_HEARTS = 36
const likesById = reactive(new Map())
const random = (min, max) => Math.floor(Math.random() * (max - min + 1)) + min

export function useLikes(item) {
  if (!likesById.has(item.id)) likesById.set(item.id, item.likes ?? random(500, 6000))
  const likes = computed(() => likesById.get(item.id))
  const hearts = ref([])
  const timers = new Set()
  let nextId = 0

  function later(action, ms) {
    const timer = setTimeout(() => {
      timers.delete(timer)
      action()
    }, ms)
    timers.add(timer)
  }

  const addLikes = (count) => likesById.set(item.id, likes.value + count)

  function spawnHeart(isMine) {
    if (hearts.value.length > MAX_HEARTS) return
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

  function like() {
    addLikes(1)
    for (let i = 0; i < 3; i += 1) later(() => spawnHeart(true), i * 90)
  }

  // 라이브 방송에서는 다른 시청자의 좋아요를 예시로 보여 준다.
  function simulate() {
    spawnHeart(false)
    addLikes(random(1, 3))
    later(simulate, random(350, 1300))
  }

  onMounted(() => { if (item.type === 'live' && !item.isStudio) later(simulate, 500) })
  onUnmounted(() => timers.forEach(clearTimeout))

  return { likes, hearts, like, removeHeart }
}
