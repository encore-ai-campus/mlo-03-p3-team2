<script setup>
import { useTemplateRef, watch } from 'vue'
import { useLoopStream } from '../hooks/useLoopStream'

const props = defineProps({
  src: { type: String, required: true },
  isPreview: Boolean,
})
const emit = defineEmits(['change'])
const video = useTemplateRef('video')
const { viewer, listeners, toggleAudio } = useLoopStream(props.src, video, props)

watch(viewer, () => emit('change', { ...viewer }), { immediate: true })
defineExpose({ toggleAudio })
</script>

<template>
  <video
    v-show="viewer.isLive"
    ref="video"
    class="stage__stream"
    :src="src"
    :muted="viewer.isMuted"
    loop
    playsinline
    preload="metadata"
    v-on="listeners"
  />
</template>
