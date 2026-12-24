// 제품 코드를 바꾸지 않고 화질을 고정하고 WebRTC 통계를 수집한다.
(() => {
  const MAX_BITRATE = 2_500_000
  const peers = []
  const NativePeer = window.RTCPeerConnection
  if (!NativePeer) return

  const devices = navigator.mediaDevices
  if (devices?.getUserMedia) {
    const getUserMedia = devices.getUserMedia.bind(devices)
    devices.getUserMedia = (constraints) => getUserMedia({
      ...constraints,
      video: { width: { exact: 1280 }, height: { exact: 720 }, frameRate: { ideal: 30 } },
    })
  }

  window.RTCPeerConnection = class extends NativePeer {
    constructor(...args) {
      super(...args)
      const entry = { id: peers.length, peer: this, createdAt: performance.now(), firstFrameAt: null }
      peers.push(entry)
      const timer = setInterval(async () => {
        if (this.connectionState === 'closed') return clearInterval(timer)
        for (const stat of (await this.getStats()).values()) {
          if (stat.type === 'inbound-rtp' && stat.kind === 'video' && stat.framesDecoded > 0) {
            entry.firstFrameAt ??= performance.now()
            clearInterval(timer)
          }
          if (stat.type === 'outbound-rtp') clearInterval(timer)
        }
      }, 100)
    }

    addTrack(track, ...streams) {
      const sender = super.addTrack(track, ...streams)
      if (track.kind === 'video') {
        const parameters = sender.getParameters()
        for (const encoding of parameters.encodings) encoding.maxBitrate = MAX_BITRATE
        sender.setParameters(parameters).catch((error) => { window.__liveStreamError = String(error) })
      }
      return sender
    }
  }

  window.__liveStreamStats = async () => {
    const rows = []
    for (const { id, peer, createdAt, firstFrameAt } of peers) {
      if (peer.connectionState === 'closed') continue
      const stats = await peer.getStats()
      for (const stat of stats.values()) {
        if (!['inbound-rtp', 'outbound-rtp'].includes(stat.type) || stat.kind !== 'video') continue
        const limits = stat.qualityLimitationDurations ?? {}
        rows.push({
          peer: id,
          state: peer.connectionState,
          direction: stat.type === 'inbound-rtp' ? 'in' : 'out',
          stats_ms: stat.timestamp,
          first_frame_ms: firstFrameAt,
          join_ms: firstFrameAt === null ? null : firstFrameAt - createdAt,
          codec: stats.get(stat.codecId)?.mimeType,
          width: stat.frameWidth,
          height: stat.frameHeight,
          frames: stat.type === 'inbound-rtp' ? stat.framesDecoded : stat.framesEncoded,
          bytes: stat.type === 'inbound-rtp' ? stat.bytesReceived : stat.bytesSent,
          packets: stat.packetsReceived ?? stat.packetsSent,
          lost: stat.packetsLost,
          freeze_s: stat.totalFreezesDuration,
          limit_reason: stat.qualityLimitationReason,
          limit_cpu_s: limits.cpu,
          limit_bandwidth_s: limits.bandwidth,
          encoder: stat.encoderImplementation ?? stat.decoderImplementation,
        })
      }
    }
    return rows
  }
})()
