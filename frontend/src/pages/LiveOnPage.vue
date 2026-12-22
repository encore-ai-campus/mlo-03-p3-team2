<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { currentUser } from '../features/auth/state/session'
import { findStudioBroadcast } from '../features/live/data/studioBroadcasts'
import { watchStudio } from '../features/live/webrtc/studioViewer'

const props = defineProps({ broadcastId: String })
const frame = ref(null)
const homePath = `/liveon/index.html${window.location.search}${window.location.hash}`
let closeViewer

function stopViewer() {
  closeViewer?.()
  closeViewer = undefined
}

function startViewer() {
  stopViewer()
  if (!findStudioBroadcast(props.broadcastId)) return
  const doc = frame.value?.contentDocument
  if (doc?.querySelector('#stageMedia')) closeViewer = watchStudio(doc, props.broadcastId)
}

function handlePageShow(event) {
  if (event.persisted) startViewer()
}

function syncAccount() {
  if (props.broadcastId) return
  const button = frame.value?.contentDocument?.querySelector('button.btn-login')
  if (!button) return
  button.textContent = currentUser.value?.login_id ?? '로그인'
  button.dataset.action = currentUser.value ? 'logout' : 'login'
  const signupLink = button.parentElement?.querySelector('a.btn-login[href="/signup"]')
  if (signupLink) signupLink.hidden = Boolean(currentUser.value)
}

function syncHomeHash() {
  if (props.broadcastId) return
  const frameLocation = frame.value?.contentWindow?.location
  if (frameLocation && frameLocation.hash !== window.location.hash) {
    frameLocation.hash = window.location.hash
  }
}

function handleFrameLoad() {
  syncAccount()
  startViewer()
}

watch(() => props.broadcastId, stopViewer)
watch(currentUser, syncAccount)
onMounted(() => {
  window.addEventListener('hashchange', syncHomeHash)
  window.addEventListener('pagehide', stopViewer)
  window.addEventListener('pageshow', handlePageShow)
})
onBeforeUnmount(() => {
  window.removeEventListener('hashchange', syncHomeHash)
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
    :src="broadcastId ? `/liveon/index.html?broadcast=${broadcastId}` : homePath"
    :title="broadcastId ? '엔쇼라 방송' : '엔쇼라 홈'"
    @load="handleFrameLoad"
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
