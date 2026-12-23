<script setup>
import { useTemplateRef, watch } from 'vue'
import { useStudioStream } from '../hooks/useStudioStream'

const props = defineProps({
  broadcastKey: { type: [String, Number], required: true },
  isPreview: Boolean,
})
const emit = defineEmits(['change'])
const video = useTemplateRef('video')
const { stream, viewer, handlePlaying, toggleAudio } = useStudioStream(
  props.broadcastKey, video, props,
)

watch(viewer, () => emit('change', { ...viewer }), { immediate: true })
defineExpose({ toggleAudio })
</script>

<template>
  <video
    v-show="viewer.isLive"
    ref="video"
    class="stage__stream"
    :srcObject="stream"
    :muted="viewer.isMuted"
    playsinline
    @playing="handlePlaying"
  />
</template>
