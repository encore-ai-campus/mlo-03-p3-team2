<script setup>
import { computed } from 'vue'
import { formatDuration } from '../../../shared/format'

const props = defineProps({
  position: { type: Number, required: true },
  duration: { type: Number, required: true },
})
const emit = defineEmits(['seek'])
const percent = computed(() => (props.position / props.duration) * 100)

function handleClick({ clientX, currentTarget }) {
  const { left, width } = currentTarget.getBoundingClientRect()
  emit('seek', ((clientX - left) / width) * props.duration)
}
</script>

<template>
  <div
    class="stage__progress"
    role="slider"
    tabindex="0"
    aria-label="재생 위치"
    aria-valuemin="0"
    :aria-valuemax="Math.floor(duration)"
    :aria-valuenow="Math.floor(position)"
    :aria-valuetext="`${formatDuration(position)} / ${formatDuration(duration)}`"
    @click="handleClick"
  >
    <i :style="{ width: `${percent}%` }" />
  </div>
</template>
