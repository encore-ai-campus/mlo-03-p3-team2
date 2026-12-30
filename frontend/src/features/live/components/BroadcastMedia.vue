<script setup>
import { computed, ref, useTemplateRef, watch } from 'vue'
import { imageUrl } from '../../../shared/format'
import { playerSound } from '../data/playerSound'

const props = defineProps({
  item: { type: Object, required: true },
  isPlayer: Boolean,
  coverOnly: Boolean,
  priority: Boolean,
  size: { type: Number, default: 480 }, // 9:16 썸네일의 요청 너비
})

const emit = defineEmits(['coverReady', 'buffering'])
const image = useTemplateRef('image')
const video = useTemplateRef('video')
const hasImageError = ref(false)
const hasVideoError = ref(false)
const cover = computed(() => (
  props.item.cover
    ? imageUrl(props.item.cover, props.size, Math.round((props.size * 16) / 9))
    : ''
))
const isReplay = computed(() => props.item.type === 'replay')
const isClip = computed(() => props.item.type === 'clip')
// 다시보기 영상은 용량이 커서 플레이어에서만 불러온다.
const hasVideo = computed(() => (
  !props.coverOnly && !hasVideoError.value && props.item.video && (props.isPlayer || !isReplay.value)
))
// 플레이어에서 숏클립은 한 번 재생이 끝나면 다음 영상으로 넘어가도록 반복을 끈다.
const shouldLoop = computed(() => !isReplay.value && !(props.isPlayer && isClip.value))
// 소리 버튼이 있는 다시보기·숏클립 플레이어에서만 소리를 낸다.
const isMuted = !(props.isPlayer && (isReplay.value || isClip.value)) || playerSound.isMuted

// 캐시에서 이미 내려받은 표지도 미리보기를 시작할 수 있다.
watch(image, (element) => {
  if (element?.complete && element.naturalWidth) emit('coverReady')
})

watch(cover, () => {
  hasImageError.value = false
})

watch(() => props.item.video, () => {
  hasVideoError.value = false
})

async function playWithSound(element) {
  try {
    await element.play()
  } catch (error) {
    if (error.name !== 'NotAllowedError' || element.muted) return
    // 브라우저가 소리 있는 자동 재생을 막으면 음소거로 다시 재생한다.
    element.muted = true
    element.play().catch(() => {})
  }
}

watch(video, (element, _, onCleanup) => {
  if (!element) return
  if (props.isPlayer) {
    playWithSound(element)
    return
  }
  const card = element.closest('.card')
  if (!card) return
  const playPreview = () => {
    emit('buffering', true)
    element.play().catch(() => emit('buffering', false))
  }
  const stopPreview = () => {
    emit('buffering', false)
    element.pause()
    element.currentTime = 0
    element.load()
  }
  card.addEventListener('mouseenter', playPreview)
  card.addEventListener('mouseleave', stopPreview)
  onCleanup(() => {
    emit('buffering', false)
    card.removeEventListener('mouseenter', playPreview)
    card.removeEventListener('mouseleave', stopPreview)
  })
})

defineExpose({ video })
</script>

<template>
  <video
    v-if="hasVideo"
    ref="video"
    class="media media--video"
    :src="item.video"
    :poster="cover || undefined"
    :loop="shouldLoop"
    :muted="isMuted"
    playsinline
    :preload="isPlayer ? 'metadata' : 'none'"
    @playing="emit('buffering', false)"
    @error="if (!isReplay) hasVideoError = true;"
  />
  <div
    v-else
    class="media"
    :class="{
      'media--photo': cover,
      'is-playing': isPlayer,
      'is-fallback': hasImageError,
    }"
    :style="{ '--c1': item.theme[0], '--c2': item.theme[1] }"
    aria-hidden="true"
  >
    <img
      v-if="cover && !hasImageError"
      ref="image"
      class="media__img"
      :loading="priority ? 'eager' : 'lazy'"
      :fetchpriority="priority ? 'high' : undefined"
      :src="cover"
      alt=""
      decoding="async"
      @load="emit('coverReady')"
      @error="hasImageError = true; emit('coverReady')"
    />
    <span class="media__blob media__blob--1" />
    <span class="media__blob media__blob--2" />
    <span class="media__host">
      <svg viewBox="0 0 100 100" aria-hidden="true">
        <circle cx="50" cy="30" r="15" fill="currentColor" />
        <path d="M14 100c0-30 15-52 36-52s36 22 36 52Z" fill="currentColor" />
      </svg>
    </span>
    <span class="media__emoji">{{ item.emoji }}</span>
    <span class="media__shine" />
  </div>
</template>
