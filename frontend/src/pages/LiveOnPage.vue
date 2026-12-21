<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { watchStudio } from '../features/live/webrtc/studioViewer'

const props = defineProps({ broadcastId: String })
const frame = ref(null)
let closeViewer

function stopViewer() {
  closeViewer?.()
  closeViewer = undefined
}

function startViewer() {
  stopViewer()
  if (props.broadcastId !== '103') return
  const doc = frame.value?.contentDocument
  if (doc?.querySelector('#stageMedia')) closeViewer = watchStudio(doc)
}

function handlePageShow(event) {
  if (event.persisted) startViewer()
}

watch(() => props.broadcastId, stopViewer)
onMounted(() => {
  window.addEventListener('pagehide', stopViewer)
  window.addEventListener('pageshow', handlePageShow)
})
onBeforeUnmount(() => {
  window.removeEventListener('pagehide', stopViewer)
  window.removeEventListener('pageshow', handlePageShow)
  stopViewer()
})
</script>

<template>
  <iframe
    ref="frame"
    :key="broadcastId"
    class="liveon-page"
    :src="broadcastId ? `/liveon/index.html?broadcast=${broadcastId}` : '/liveon/index.html'"
    :title="broadcastId ? '라이브온 방송' : '라이브온 홈'"
    @load="startViewer"
  />
</template>

<style scoped>
.liveon-page {
  position: fixed;
  inset: 0;
  display: block;
  width: 100%;
  height: 100%;
  border: 0;
}
</style>
