const stunUrl = import.meta.env.VITE_WEBRTC_STUN_URL?.trim()

export function createLivePeer({ peerId, localStream, send, onTrack, onState, onError }) {
  const peer = new RTCPeerConnection({ iceServers: stunUrl ? [{ urls: stunUrl }] : [] })
  const pendingCandidates = []
  let operation = Promise.resolve()
  let isClosed = false

  for (const track of localStream?.getTracks() ?? []) peer.addTrack(track, localStream)

  peer.onicecandidate = ({ candidate }) => {
    if (candidate && !isClosed) sendSignal('candidate', candidate.toJSON())
  }
  peer.ontrack = (event) => onTrack?.(event.streams[0])
  peer.onconnectionstatechange = () => onState?.(peer.connectionState)

  function sendSignal(type, payload) {
    if (!isClosed) send({ type, peer_id: peerId, payload })
  }

  function enqueue(action) {
    operation = operation.then(() => {
      if (!isClosed) return action()
    }).catch(() => {
      if (!isClosed) onError?.()
    })
  }

  return {
    offer() {
      enqueue(async () => {
        await peer.setLocalDescription(await peer.createOffer())
        sendSignal('offer', peer.localDescription.toJSON())
      })
    },
    receive({ type, payload }) {
      enqueue(async () => {
        if (type === 'candidate') {
          if (peer.remoteDescription) await peer.addIceCandidate(payload)
          else pendingCandidates.push(payload)
          return
        }

        await peer.setRemoteDescription(payload)
        for (const candidate of pendingCandidates.splice(0)) {
          await peer.addIceCandidate(candidate)
        }
        if (type === 'offer') {
          await peer.setLocalDescription(await peer.createAnswer())
          sendSignal('answer', peer.localDescription.toJSON())
        }
      })
    },
    close() {
      isClosed = true
      peer.onconnectionstatechange = null
      peer.ontrack = null
      peer.close()
    },
  }
}
