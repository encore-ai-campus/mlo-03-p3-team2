<script setup>
import { useTemplateRef, watch } from 'vue'
import { useLiveStream } from '../hooks/useLiveStream'

const props = defineProps({
  routeKey: { type: String, required: true },
  isPreview: Boolean,
})
const emit = defineEmits(['change'])
const video = useTemplateRef('video')
const { viewer, handlePlaying, handleWaiting, toggleAudio, end } = useLiveStream(props.routeKey, video, props)

watch(viewer, () => emit('change', { ...viewer }), { immediate: true })
defineExpose({ toggleAudio, end })
</script>

<template>
  <video
    v-show="viewer.isLive"
    ref="video"
    class="stage__stream"
    :muted="viewer.isMuted"
    playsinline
    @playing="handlePlaying"
    @waiting="handleWaiting"
  />
</template>
