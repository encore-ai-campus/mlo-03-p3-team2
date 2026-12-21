<script setup>
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { connectMarketSignaling } from '../api/signaling'
import { createLivePeer } from '../webrtc/livePeer'

defineProps({
  poster: { type: String, required: true },
})

const video = ref(null)
const stream = ref(null)
const status = ref('시그널링 서버에 연결 중입니다.')
let signaling
let peer

watch(stream, (media) => {
  const player = video.value
  if (!player) return
  player.srcObject = media
  player.muted = false
  if (media) void playStream()
}, { flush: 'post' })

async function playStream() {
  const player = video.value
  const media = stream.value
  if (!player || !media) return

  try {
    await player.play()
  } catch (error) {
    if (stream.value !== media || video.value !== player || error.name === 'AbortError') return
    if (error.name === 'NotAllowedError' && !player.muted) {
      player.muted = true
      await playStream()
    } else {
      status.value = '자동 재생할 수 없습니다. 플레이어의 재생 버튼을 눌러 주세요.'
    }
  }
}

function clearPeer() {
  peer?.close()
  peer = undefined
  stream.value = null
}

function stopWatching(message = '시청을 종료했습니다.') {
  signaling?.close()
  signaling = undefined
  clearPeer()
  status.value = message
}

function startWatching() {
  if (signaling) return
  status.value = '시그널링 서버에 연결 중입니다.'

  try {
    signaling = connectMarketSignaling({
      role: 'viewer',
      onMessage(message) {
        if (message.type === 'waiting' || message.type === 'broadcast_ended') {
          clearPeer()
          status.value = '방송 시작을 기다리는 중입니다.'
          return
        }
        if (!peer) status.value = '영상 연결 중입니다.'
        peer ??= createLivePeer({
          peerId: message.peer_id,
          send: (signal) => signaling?.send(signal),
          onTrack: (media) => { stream.value = media },
          onState(state) {
            if (state === 'connected') status.value = '방송 연결 완료'
            if (state === 'disconnected') status.value = '영상 연결을 복구 중입니다.'
            if (state === 'failed') stopWatching('영상 연결에 실패했습니다. 새로고침해 주세요.')
          },
          onError: () => stopWatching('영상 연결에 실패했습니다. 새로고침해 주세요.'),
        })
        peer.receive(message)
      },
      onClose: () => stopWatching('시그널링 서버 연결이 끊겼습니다. 새로고침해 주세요.'),
    })
  } catch {
    stopWatching('시그널링 서버 주소를 확인해 주세요.')
  }
}

function handlePageHide() {
  stopWatching()
}

function handlePageShow(event) {
  if (event.persisted) startWatching()
}

onMounted(() => {
  window.addEventListener('pagehide', handlePageHide)
  window.addEventListener('pageshow', handlePageShow)
  startWatching()
})

onUnmounted(() => {
  window.removeEventListener('pagehide', handlePageHide)
  window.removeEventListener('pageshow', handlePageShow)
  stopWatching()
})
</script>

<template>
  <div class="player-stage">
    <video
      ref="video"
      :poster="poster"
      :controls="Boolean(stream)"
      aria-label="라이브 영상"
      playsinline
    />
    <div class="player-meta">
      <span class="status" :class="{ 'status--live': stream }">{{ stream ? 'LIVE' : '대기' }}</span>
    </div>
    <p v-if="!stream" class="media-notice" role="status">{{ status }}</p>
  </div>
  <div v-if="stream && status !== '방송 연결 완료'" class="transport">
    <span class="media-note" role="status">{{ status }}</span>
  </div>
</template>
