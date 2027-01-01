<script setup>
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router'
import { readSession } from '../../auth/data/session.js'
import { endSession, startSession } from '../api/studio.js'
import { isSending as sharedIsSending } from '../hooks/useSending.js'
import { publishStream } from '../webrtc/whipPublisher.js'

const props = defineProps({
  routeKey: { type: String, required: true },
  startedAt: { type: String, default: null },
  endedAt: { type: String, default: null },
  isRecordingEnabled: Boolean,
})
// 방송 상태가 바뀌면 알린다. 상위 화면에서 방송 정보를 다시 조회한다.
const emit = defineEmits(['change'])

const labels = {
  idle: '연결 전',
  opening: '카메라와 마이크를 여는 중',
  loading: '영상 파일을 여는 중',
  ready: '아직 시청자에게 보이지 않습니다',
  connecting: '송출 연결 중',
  live: '송출 중',
  reconnecting: '연결이 끊겨 다시 연결하는 중',
  waiting: '이전 송출을 정리하는 중 · 최대 1분 걸릴 수 있습니다',
  occupied: '다른 화면에서 이미 송출 중',
  ended: '종료된 방송',
}

const state = ref(props.endedAt ? 'ended' : 'idle')
const stream = shallowRef(null)
const fileInput = ref(null)
const video = ref(null)
const fileUrl = ref('')
const isMuted = ref(false)
const micLevel = ref(0)
const isEnding = ref(false)
const error = ref('')
let publisher
let startId = 0

const hasStarted = ref(Boolean(props.startedAt))
const isSending = computed(() => ['connecting', 'live', 'reconnecting', 'waiting'].includes(state.value))
watch(isSending, (sending) => { sharedIsSending.value = sending }, { immediate: true, flush: 'sync' })

const canStart = computed(() => ['ready', 'occupied'].includes(state.value))
const startLabel = computed(() => {
  if (state.value === 'occupied') return '다시 시도'
  return hasStarted.value ? '송출 재개' : '송출 시작'
})

function accessToken() {
  const session = readSession()
  if (!session) throw new Error('관리자 계정으로 다시 로그인해 주세요.')
  return session.access_token
}

function closeSource() {
  startId += 1
  publisher?.stop()
  publisher = undefined
  for (const track of stream.value?.getTracks() ?? []) {
    track.onended = null
    track.stop()
  }
  stream.value = null
  video.value?.pause()
  URL.revokeObjectURL(fileUrl.value)
  fileUrl.value = ''
  isMuted.value = false
}

function selectFile(event) {
  const file = event.target.files[0]
  if (!file) return
  event.target.value = ''
  closeSource()
  error.value = ''
  state.value = 'loading'
  fileUrl.value = URL.createObjectURL(file)
}

function fileError() {
  disconnect()
  error.value = '이 영상은 재생할 수 없습니다. Chrome에서 열리는 mp4 파일을 골라 주세요.'
}

function handleState(next) {
  state.value = next
  if (next === 'live' && !hasStarted.value) {
    hasStarted.value = true
    emit('change')
  }
  if (next === 'occupied') {
    video.value?.pause()
    publisher = undefined
  }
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

async function connect() {
  const current = ++startId
  error.value = ''
  state.value = 'opening'
  try {
    const media = await openCamera()
    if (current !== startId) {
      for (const track of media.getTracks()) track.stop()
      return
    }
    for (const track of media.getTracks()) {
      track.onended = () => {
        disconnect()
        error.value = '카메라나 마이크 연결이 끊겼습니다. 장치를 확인한 뒤 다시 연결해 주세요.'
      }
    }
    stream.value = media
    state.value = 'ready'
  } catch (cause) {
    if (current !== startId) return
    state.value = 'idle'
    error.value = cause.message
  }
}

function disconnect() {
  closeSource()
  state.value = 'idle'
}

async function start() {
  const current = ++startId
  const file = video.value
  error.value = ''
  state.value = 'connecting'
  try {
    await startSession(props.routeKey, accessToken())
    if (current !== startId) return
    await file?.play()
    if (current !== startId) return
    publisher = publishStream(props.routeKey, file?.captureStream() ?? stream.value, handleState)
  } catch (cause) {
    if (current !== startId) return
    state.value = 'ready'
    error.value = cause.message
  }
}

function confirmEnd() {
  if (window.confirm('송출을 종료할까요?\n종료한 방송은 다시 송출할 수 없습니다.')) end()
}

async function end() {
  if (isEnding.value) return
  isEnding.value = true
  error.value = ''
  try {
    const token = accessToken()
    // 새로고침한 뒤에도 종료할 수 있도록 진행 중인 세션을 다시 받아온다.
    const session = await startSession(props.routeKey, token)
    await endSession(session.id, token)
    closeSource()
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
  if (video.value) {
    video.value.muted = isMuted.value
    return
  }
  for (const track of stream.value?.getAudioTracks() ?? []) track.enabled = !isMuted.value
}

function confirmLeave(event) {
  if (isSending.value) event.preventDefault()
}

function confirmNavigation() {
  if (isSending.value) {
    return window.confirm('이 화면을 벗어나면 송출이 끊깁니다.\n방송은 종료되지 않습니다. 이동할까요?')
  }
}

onBeforeRouteLeave(confirmNavigation)
onBeforeRouteUpdate((to, from) => {
  if (to.path !== from.path) return confirmNavigation()
})

function handlePageHide() {
  if (state.value !== 'ended') disconnect()
}

// 말할 때 움직이는 막대로 마이크가 들어오는지 확인한다.
watch(stream, (media, _, onCleanup) => {
  micLevel.value = 0
  if (!media) return
  const context = new AudioContext()
  const analyser = context.createAnalyser()
  const samples = new Float32Array(analyser.fftSize)
  context.createMediaStreamSource(media).connect(analyser)
  const timer = setInterval(() => {
    analyser.getFloatTimeDomainData(samples)
    micLevel.value = Math.min(1, Math.max(...samples.map(Math.abs)) * 2)
  }, 100)
  onCleanup(() => {
    clearInterval(timer)
    context.close()
  })
})

onMounted(() => {
  window.addEventListener('beforeunload', confirmLeave)
  window.addEventListener('pagehide', handlePageHide)
})
onBeforeUnmount(() => {
  window.removeEventListener('beforeunload', confirmLeave)
  window.removeEventListener('pagehide', handlePageHide)
  closeSource()
  sharedIsSending.value = false
})
</script>

<template>
  <div class="publisher">
    <div class="publisher-screen">
      <video v-show="stream" :srcObject="stream" aria-label="카메라 미리보기" autoplay muted playsinline />
      <video v-if="fileUrl" :key="fileUrl" ref="video" :src="fileUrl" :controls="!isSending" playsinline
        aria-label="영상 파일 미리보기" @loadedmetadata="state = 'ready'" @error="fileError"
        @volumechange="isMuted = $event.target.muted" @ended="isSending && end()" />
      <p v-if="!stream && !fileUrl">{{ state === 'ended' ? '송출이 끝난 방송입니다.' : '카메라를 연결하거나 영상 파일을 선택해 주세요.' }}</p>
      <span v-else class="publisher-badge" :class="{ 'is-live': state === 'live' }">{{ state === 'live' ? 'LIVE' : '미리보기' }}</span>
    </div>
    <dl v-if="stream" class="publisher-devices">
      <dt>카메라</dt><dd>연결됨</dd>
      <dt>마이크</dt><dd>{{ isMuted ? '꺼짐' : '연결됨' }}</dd>
      <dd class="publisher-meter" role="meter" aria-label="마이크 입력 크기" aria-valuemin="0" aria-valuemax="100" :aria-valuenow="Math.round(micLevel * 100)"><i :style="{ transform: `scaleX(${micLevel})` }" /></dd>
    </dl>
    <p class="publisher-status" :class="{ 'is-live': state === 'live' }" role="status">
      {{ labels[state] }}<template v-if="stream && isMuted"> · 마이크 꺼짐</template>
    </p>
    <p v-if="error" class="publisher-error" role="alert">{{ error }}</p>
    <div v-if="state !== 'ended'" class="publisher-actions">
      <input ref="fileInput" type="file" accept="video/mp4,video/webm" hidden @change="selectFile" />
      <button v-if="['idle', 'opening'].includes(state)" class="is-dark" type="button" :disabled="isEnding || state === 'opening'" @click="connect">{{ state === 'opening' ? '연결하는 중…' : '카메라·마이크 연결' }}</button>
      <button v-if="state === 'idle'" class="is-dark" type="button" :disabled="isEnding" @click="fileInput.click()">영상 파일 선택</button>
      <button v-if="!isSending" class="is-primary" type="button" :disabled="isEnding || !canStart" @click="start">{{ startLabel }}</button>
      <button v-if="stream" type="button" :aria-pressed="isMuted" @click="toggleMute">{{ isMuted ? '마이크 켜기' : '마이크 끄기' }}</button>
      <button v-if="fileUrl && isSending" type="button" :aria-pressed="isMuted" @click="toggleMute">{{ isMuted ? '내 화면 소리 켜기' : '내 화면 음소거' }}</button>
      <button v-if="fileUrl && canStart" type="button" :disabled="isEnding" @click="fileInput.click()">다른 파일 선택</button>
      <button v-else-if="canStart" type="button" :disabled="isEnding" @click="disconnect">연결 해제</button>
      <button v-if="hasStarted || isSending" type="button" :disabled="isEnding" @click="confirmEnd">{{ isEnding ? '종료하는 중' : '송출 종료' }}</button>
    </div>
    <p v-if="state === 'idle'" class="publisher-hint">카메라로 방송하거나, PC에 있는 영상을 골라 방송할 수 있습니다. 영상 파일은 PC의 Chrome에서 사용해 주세요.</p>
    <p v-if="fileUrl && canStart" class="publisher-hint">지금 보이는 위치부터 송출합니다.</p>
    <template v-if="fileUrl && isSending">
      <p class="publisher-hint">영상이 끝나면 방송도 바로 종료됩니다.</p>
      <p class="publisher-hint">창을 내리거나 다른 탭을 봐도 됩니다. 이 탭을 닫거나 새로고침하면 송출이 끊기고, PC가 절전에 들어가도 끊깁니다.</p>
      <p v-if="isRecordingEnabled" class="publisher-hint">종료하고 몇 분 뒤 다시보기에 등록됩니다. 1분보다 짧은 영상은 등록되지 않습니다.</p>
    </template>
  </div>
</template>

<style scoped>
.publisher-screen { position: relative; display: grid; width: min(100%, 360px, calc((100dvh - 48px) * 9 / 16)); aspect-ratio: 9 / 16; margin-inline: auto; place-items: center; overflow: hidden; border-radius: 10px; background: var(--player-bg); color: rgb(255 255 255 / 70%); font-size: 12px; }
.publisher-screen video { width: 100%; height: 100%; object-fit: cover; object-position: center; }
.publisher-badge { position: absolute; top: 12px; left: 12px; padding: 4px 8px; border-radius: 5px; background: rgb(0 0 0 / 60%); color: #fff; font-weight: 700; }
.publisher-badge.is-live { background: var(--brand-strong); }
.publisher-devices { display: grid; grid-template-columns: auto auto minmax(0, 1fr); align-items: center; gap: 8px 12px; margin-top: 16px; color: var(--text-2); font-size: 13px; }
.publisher-devices dt { grid-column: 1; font-weight: 700; }
.publisher-meter { height: 8px; overflow: hidden; border-radius: 999px; background: var(--neutral-bg); }
.publisher-meter i { display: block; height: 100%; background: var(--success); transform-origin: left; transition: transform .1s linear; }
.publisher-status { margin-top: 16px; color: var(--text-muted); font-size: 13px; font-weight: 700; }
.publisher-status.is-live { color: var(--brand-strong); }
.publisher-error { margin-top: 8px; padding: 8px 12px; border: 1px solid color-mix(in srgb, var(--danger) 25%, transparent); border-radius: 8px; background: var(--danger-bg); color: var(--danger); font-size: 12px; }
.publisher-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.publisher-actions button { min-height: 38px; padding: 0 16px; border: 1px solid var(--line-strong); border-radius: 9px; background: #fff; color: var(--text-2); font-size: 12px; font-weight: 680; }
.publisher-actions button.is-primary { border-color: var(--brand-strong); background: var(--brand-strong); color: #fff; }
.publisher-actions button.is-dark { border-color: var(--text); background: var(--text); color: #fff; }
.publisher-actions button:focus-visible { outline: 0; border-color: var(--brand-strong); box-shadow: 0 0 0 3px color-mix(in srgb, var(--brand-strong) 24%, transparent); }
.publisher-actions button:is(:disabled, .is-primary:disabled, .is-dark:disabled) { border-color: var(--line-strong); background: var(--bg-soft); color: var(--text-muted); cursor: not-allowed; }
.publisher-hint { margin-top: 12px; color: var(--text-muted); font-size: 12px; }
</style>
