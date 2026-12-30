<script setup>
import { computed, onMounted, onUnmounted, ref, shallowRef } from 'vue'
import { readSession } from '../../auth/data/session.js'
import { endSession, startSession } from '../api/studio.js'
import { publishStream } from '../webrtc/whipPublisher.js'

const props = defineProps({
  routeKey: { type: String, required: true },
  startedAt: { type: String, default: null },
  endedAt: { type: String, default: null },
})
// 방송 상태가 바뀌면 알린다. 상위 화면에서 방송 정보를 다시 조회한다.
const emit = defineEmits(['change'])

const labels = {
  idle: '송출 전',
  opening: '카메라와 마이크를 여는 중',
  connecting: '송출 연결 중',
  live: '송출 중',
  reconnecting: '연결이 끊겨 다시 연결하는 중',
  waiting: '이전 송출을 정리하는 중 · 최대 1분 걸릴 수 있습니다',
  occupied: '다른 화면에서 이미 송출 중',
  ended: '종료된 방송',
}

const state = ref(props.endedAt ? 'ended' : 'idle')
const stream = shallowRef(null)
const isMuted = ref(false)
const isEnding = ref(false)
const error = ref('')
let publisher
let startId = 0

const hasStarted = ref(Boolean(props.startedAt))
const isSending = computed(() => ['connecting', 'live', 'reconnecting', 'waiting'].includes(state.value))
const isBusy = computed(() => state.value === 'opening' || isSending.value)
const startLabel = computed(() => {
  if (state.value === 'occupied') return '다시 시도'
  return hasStarted.value ? '송출 재개' : '송출 시작'
})

function accessToken() {
  const session = readSession()
  if (!session) throw new Error('관리자 계정으로 다시 로그인해 주세요.')
  return session.access_token
}

function stopSending() {
  startId += 1
  publisher?.stop()
  publisher = undefined
  for (const track of stream.value?.getTracks() ?? []) {
    track.onended = null
    track.stop()
  }
  stream.value = null
  isMuted.value = false
}

function handleState(next) {
  state.value = next
  if (next === 'live' && !hasStarted.value) {
    hasStarted.value = true
    emit('change')
  }
  if (next === 'occupied') stopSending()
}

async function openCamera() {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error('HTTPS 주소에서 열어야 카메라를 사용할 수 있습니다.')
  }
  try {
    return await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 1280 }, height: { ideal: 720 }, frameRate: { ideal: 30 } },
      audio: true,
    })
  } catch (cause) {
    if (cause.name === 'NotAllowedError') throw new Error('브라우저에서 카메라와 마이크 사용을 허용해 주세요.')
    if (cause.name === 'NotFoundError') throw new Error('연결된 카메라와 마이크를 찾지 못했습니다.')
    throw new Error('카메라나 마이크를 열지 못했습니다. 다른 프로그램에서 사용 중인지 확인해 주세요.')
  }
}

async function start() {
  if (isBusy.value) return
  const current = ++startId
  error.value = ''
  state.value = 'opening'
  try {
    const token = accessToken()
    const media = await openCamera()
    if (current !== startId) {
      for (const track of media.getTracks()) track.stop()
      return
    }
    stream.value = media
    for (const track of media.getTracks()) {
      track.onended = () => {
        stopSending()
        state.value = 'idle'
        error.value = '카메라나 마이크 연결이 끊겼습니다. 장치를 확인한 뒤 송출을 재개해 주세요.'
      }
    }
    await startSession(props.routeKey, token)
    if (current !== startId) return
    publisher = publishStream(props.routeKey, media, handleState)
  } catch (cause) {
    if (current !== startId) return
    stopSending()
    state.value = 'idle'
    error.value = cause.message
  }
}

async function end() {
  if (isEnding.value) return
  if (!window.confirm('송출을 종료할까요?\n종료한 방송은 다시 송출할 수 없습니다.')) return
  isEnding.value = true
  error.value = ''
  try {
    const token = accessToken()
    // 새로고침한 뒤에도 종료할 수 있도록 진행 중인 세션을 다시 받아온다.
    const session = await startSession(props.routeKey, token)
    await endSession(session.id, token)
    stopSending()
    state.value = 'ended'
    emit('change')
  } catch (cause) {
    error.value = cause.message
  } finally {
    isEnding.value = false
  }
}

function toggleMute() {
  isMuted.value = !isMuted.value
  for (const track of stream.value?.getAudioTracks() ?? []) track.enabled = !isMuted.value
}

function confirmLeave(event) {
  if (isSending.value) event.preventDefault()
}

function handlePageHide() {
  if (!isBusy.value) return
  stopSending()
  state.value = 'idle'
}

onMounted(() => {
  window.addEventListener('beforeunload', confirmLeave)
  window.addEventListener('pagehide', handlePageHide)
})
onUnmounted(() => {
  window.removeEventListener('beforeunload', confirmLeave)
  window.removeEventListener('pagehide', handlePageHide)
  stopSending()
})
</script>

<template>
  <div class="publisher">
    <div class="publisher-screen">
      <video v-show="stream" :srcObject="stream" aria-label="카메라 미리보기" autoplay muted playsinline />
      <p v-if="!stream">{{ state === 'ended' ? '송출이 끝난 방송입니다.' : '송출을 시작하면 카메라 화면이 표시됩니다.' }}</p>
    </div>
    <p class="publisher-status" :class="{ 'is-live': state === 'live' }" role="status">
      {{ labels[state] }}<template v-if="isMuted"> · 마이크 꺼짐</template>
    </p>
    <p v-if="error" class="publisher-error" role="alert">{{ error }}</p>
    <div v-if="state !== 'ended'" class="publisher-actions">
      <button v-if="!isBusy" class="is-primary" type="button" :disabled="isEnding" @click="start">{{ startLabel }}</button>
      <button v-if="stream" type="button" :aria-pressed="isMuted" @click="toggleMute">{{ isMuted ? '마이크 켜기' : '마이크 끄기' }}</button>
      <button v-if="hasStarted || isSending" type="button" :disabled="isEnding" @click="end">{{ isEnding ? '종료하는 중' : '송출 종료' }}</button>
    </div>
  </div>
</template>

<style scoped>
.publisher-screen { display: grid; width: min(100%, 360px, calc((100dvh - 48px) * 9 / 16)); aspect-ratio: 9 / 16; margin-inline: auto; place-items: center; overflow: hidden; border-radius: 10px; background: var(--player-bg); color: rgb(255 255 255 / 70%); font-size: 12px; }
.publisher-screen video { width: 100%; height: 100%; object-fit: cover; object-position: center; }
.publisher-status { margin-top: 16px; color: var(--text-muted); font-size: 13px; font-weight: 700; }
.publisher-status.is-live { color: var(--brand-strong); }
.publisher-error { margin-top: 8px; padding: 8px 12px; border: 1px solid color-mix(in srgb, var(--danger) 25%, transparent); border-radius: 8px; background: var(--danger-bg); color: var(--danger); font-size: 12px; }
.publisher-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.publisher-actions button { min-height: 38px; padding: 0 16px; border: 1px solid var(--line-strong); border-radius: 9px; background: #fff; color: var(--text-2); font-size: 12px; font-weight: 680; }
.publisher-actions button.is-primary { border-color: var(--brand-strong); background: var(--brand-strong); color: #fff; }
.publisher-actions button:focus-visible { outline: 0; border-color: var(--brand-strong); box-shadow: 0 0 0 3px color-mix(in srgb, var(--brand-strong) 24%, transparent); }
.publisher-actions button:disabled { border-color: var(--line-strong); background: var(--bg-soft); color: var(--text-muted); cursor: not-allowed; }
</style>
