<script setup>
import { onMounted, onUnmounted, ref, shallowRef } from 'vue'
import { shopUrl } from '../../../shared/site'
import { readSession } from '../../auth/data/session'
import { createLiveBroadcast } from '../api/liveBroadcasts'
import { connectSignaling } from '../api/signaling'
import { createLivePeer } from '../webrtc/livePeer'

const title = ref('')
const broadcast = ref(null) // 송출할 때마다 서버가 새 번호를 발급한다.
const stream = shallowRef(null)
const status = ref('송출 대기 중')
const isStarting = ref(false)
const isPublishing = ref(false)
const isMuted = ref(false)
const viewerCount = ref(0)
const peers = new Map()
let signaling
let attempt = 0

function removeViewer(peerId) {
  peers.get(peerId)?.close()
  peers.delete(peerId)
  viewerCount.value = peers.size
}

function stopBroadcast(message = '송출을 종료했습니다.') {
  attempt += 1
  signaling?.close()
  signaling = undefined
  for (const id of peers.keys()) removeViewer(id)
  for (const track of stream.value?.getTracks() ?? []) track.stop()
  stream.value = null
  broadcast.value = null
  isMuted.value = false
  isStarting.value = false
  isPublishing.value = false
  status.value = message
}

function handleMessage(message) {
  const peerId = message.peer_id
  if (message.type === 'publishing') {
    isStarting.value = false
    isPublishing.value = true
    status.value = '송출 중'
  } else if (message.type === 'viewer_joined') {
    if (peers.has(peerId)) return
    const peer = createLivePeer({
      peerId,
      localStream: stream.value,
      send: (signal) => signaling?.send(signal),
      onState: (state) => {
        if (state === 'failed') {
          removeViewer(peerId)
          status.value = '송출 중 · 시청자 연결 실패'
        }
      },
      onError: () => {
        removeViewer(peerId)
        status.value = '송출 중 · 시청자 연결 실패'
      },
    })
    peers.set(peerId, peer)
    viewerCount.value = peers.size
    peer.offer()
  } else if (message.type === 'viewer_left') {
    removeViewer(peerId)
  } else {
    peers.get(peerId)?.receive(message)
  }
}

async function startBroadcast() {
  if (isStarting.value || isPublishing.value || !title.value.trim()) return
  if (!navigator.mediaDevices?.getUserMedia || typeof RTCPeerConnection === 'undefined') {
    status.value = '카메라를 사용할 수 있는 localhost 또는 HTTPS 주소에서 열어 주세요.'
    return
  }
  const currentAttempt = ++attempt
  isStarting.value = true
  status.value = '카메라와 마이크를 여는 중입니다.'

  try {
    const media = await navigator.mediaDevices.getUserMedia({ video: true, audio: true })
    if (currentAttempt !== attempt) {
      for (const track of media.getTracks()) track.stop()
      return
    }
    stream.value = media
    for (const track of media.getTracks()) {
      track.onended = () => stopBroadcast('카메라 또는 마이크 연결이 종료됐습니다.')
    }
  } catch {
    if (currentAttempt === attempt) {
      stopBroadcast('카메라와 마이크 권한 또는 장치 연결을 확인해 주세요.')
    }
    return
  }

  status.value = '새 방송을 만드는 중입니다.'
  try {
    const created = await createLiveBroadcast(title.value, readSession()?.access_token)
    if (currentAttempt !== attempt) return
    broadcast.value = created
  } catch (error) {
    if (currentAttempt === attempt) stopBroadcast(error.message)
    return
  }

  status.value = '시그널링 서버에 연결 중입니다.'
  try {
    signaling = connectSignaling({
      broadcastKey: broadcast.value.id,
      role: 'publisher',
      publisherKey: broadcast.value.publisher_key,
      onMessage: handleMessage,
      onClose: (event) => stopBroadcast(event.reason || '시그널링 서버 연결이 끊겼습니다.'),
    })
  } catch {
    stopBroadcast('시그널링 서버 주소를 확인해 주세요.')
  }
}

function toggleMute() {
  isMuted.value = !isMuted.value
  stream.value?.getAudioTracks().forEach((track) => { track.enabled = !isMuted.value })
}

function handlePageHide() {
  if (isStarting.value || isPublishing.value) stopBroadcast()
}

onMounted(() => window.addEventListener('pagehide', handlePageHide))
onUnmounted(() => {
  window.removeEventListener('pagehide', handlePageHide)
  handlePageHide()
})
</script>

<template>
  <main class="broadcast-studio">
    <h1>엔쇼라 스튜디오</h1>
    <p><RouterLink to="/">관리자 홈</RouterLink></p>
    <form @submit.prevent="startBroadcast">
      <label for="broadcast-title">방송 제목</label>
      <input
        id="broadcast-title"
        v-model="title"
        type="text"
        maxlength="100"
        placeholder="메인에 표시할 제목을 입력해 주세요"
        required
        :disabled="isStarting || isPublishing"
      />
      <video :srcObject="stream" aria-label="카메라 미리보기" autoplay muted playsinline />
      <p role="status">
        {{ status }}<span v-if="isPublishing"> · 시청 연결 {{ viewerCount }}개</span>
      </p>
      <div class="studio-actions">
        <button v-if="!isPublishing" type="submit" :disabled="isStarting || !title.trim()">
          송출 시작
        </button>
        <button v-if="isStarting || isPublishing" type="button" @click="stopBroadcast()">
          송출 종료
        </button>
        <button v-if="isPublishing" type="button" @click="toggleMute">
          {{ isMuted ? '마이크 켜기' : '마이크 끄기' }}
        </button>
      </div>
    </form>
    <p v-if="isPublishing">
      <a :href="shopUrl(`/live/${broadcast.id}`)" target="_blank">
        {{ broadcast.id }}번 방송 시청 화면 열기
      </a>
    </p>
  </main>
</template>

<style scoped>
.broadcast-studio {
  max-width: 640px;
  margin: 2rem auto;
  padding: 0 1rem;
}

.broadcast-studio > *,
form > * {
  margin-bottom: 1rem;
}

label {
  display: block;
}

input {
  display: block;
  width: 100%;
  padding: .5rem .75rem;
  border: 1px solid var(--line);
  border-radius: 8px;
}

a {
  text-decoration: underline;
}

video {
  display: block;
  width: min(100%, 17rem);
  aspect-ratio: 9 / 16;
  object-fit: cover;
  object-position: center;
  background: #171d19;
}

.studio-actions {
  display: flex;
  gap: .5rem;
}

button {
  padding: .5rem 1rem;
  border: 1px solid var(--line);
  border-radius: 8px;
}
</style>
