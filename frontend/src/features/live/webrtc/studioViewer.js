import { connectSignaling } from '../api/signaling'
import { createLivePeer } from './livePeer'

export function watchStudio(doc, broadcastId) {
  const stageMedia = doc.querySelector('#stageMedia')
  const badge = doc.querySelector('#stBadge')
  const audio = doc.querySelector('#streamAudio')
  doc.querySelector('#stMeta').hidden = true

  const video = doc.createElement('video')
  video.className = 'stage__stream'
  video.muted = true
  video.playsInline = true
  video.hidden = true
  stageMedia.append(video)

  let peer
  let signaling

  function setStatus(message, isLive = false) {
    badge.textContent = message
    badge.className = isLive ? 'badge-live' : 'badge-gray'
    video.hidden = !isLive
    audio.hidden = !isLive
  }

  function disconnectPeer(message) {
    peer?.close()
    peer = undefined
    video.srcObject = null
    setStatus(message)
  }

  function toggleAudio() {
    video.muted = !video.muted
    audio.textContent = video.muted ? '소리 켜기' : '소리 끄기'
  }

  video.addEventListener('playing', () => setStatus('LIVE', true))
  audio.addEventListener('click', toggleAudio)
  setStatus('방송 연결 중')

  try {
    signaling = connectSignaling({
      broadcastKey: broadcastId,
      role: 'viewer',
      onMessage(message) {
        if (message.type === 'waiting' || message.type === 'broadcast_ended') {
          disconnectPeer(message.type === 'waiting' ? '방송 대기 중' : '방송 종료')
          return
        }
        if (message.type !== 'offer' && message.type !== 'candidate') return
        peer ??= createLivePeer({
          peerId: message.peer_id,
          send: (signal) => signaling.send(signal),
          onTrack(media) {
            video.srcObject = media
            video.play().catch(() => {
              if (video.srcObject !== media || video.muted) return
              toggleAudio()
              return video.play().catch(() => {})
            })
          },
          onState(state) {
            if (state === 'failed') disconnectPeer('영상 연결 실패')
          },
          onError: () => disconnectPeer('영상 연결 실패'),
        })
        peer.receive(message)
      },
      onClose: () => disconnectPeer('방송 서버 연결 안 됨'),
    })
  } catch {
    disconnectPeer('방송 서버 연결 안 됨')
  }

  return () => {
    signaling?.close()
    disconnectPeer('방송 연결 중')
    audio.removeEventListener('click', toggleAudio)
    audio.textContent = '소리 켜기'
    video.remove()
  }
}
