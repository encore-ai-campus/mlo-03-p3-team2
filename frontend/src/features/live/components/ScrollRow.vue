<script setup>
import { nextTick, onMounted, onUnmounted, ref, useTemplateRef, watch } from 'vue'
import AppIcon from '../../../shared/components/AppIcon.vue'

const props = defineProps({
  arrowTop: { type: Number, required: true },
  resetKey: { type: String, default: '' }, // 값이 바뀌면 처음 위치로 돌아간다.
})
const track = useTemplateRef('track')
const canGoBack = ref(false)
const canGoNext = ref(false)
let observer

function updateArrows() {
  const { scrollLeft, clientWidth, scrollWidth } = track.value
  canGoBack.value = scrollLeft > 4
  canGoNext.value = scrollLeft + clientWidth < scrollWidth - 4
}

function scroll(direction) {
  track.value.scrollBy({ left: direction * track.value.clientWidth * 0.85, behavior: 'smooth' })
}

onMounted(() => {
  observer = new ResizeObserver(updateArrows)
  observer.observe(track.value)
  updateArrows()
})
onUnmounted(() => observer.disconnect())
watch(() => props.resetKey, async () => {
  await nextTick()
  if (!track.value) return
  track.value.scrollLeft = 0
  updateArrows()
})
</script>

<template>
  <div class="row" :style="{ '--arrow-top': `${arrowTop}px` }">
    <button
      class="row__arrow row__arrow--prev"
      type="button"
      aria-label="이전"
      :disabled="!canGoBack"
      @click="scroll(-1)"
    >
      <AppIcon name="chevL" />
    </button>
    <div ref="track" class="row__track" @scroll.passive="updateArrows"><slot /></div>
    <button
      class="row__arrow row__arrow--next"
      type="button"
      aria-label="다음"
      :disabled="!canGoNext"
      @click="scroll(1)"
    >
      <AppIcon name="chevR" />
    </button>
  </div>
</template>
