function gatherCandidates(peer) {
  if (peer.iceGatheringState === 'complete') return undefined
  return new Promise((resolve) => {
    peer.onicegatheringstatechange = () => {
      if (peer.iceGatheringState === 'complete') resolve()
    }
    setTimeout(resolve, 1000)
  })
}

// WHIP 송출과 WHEP 시청의 연결 과정은 같다. 만든 세션의 주소를 반환한다.
export async function exchangeSdp(peer, url) {
  await peer.setLocalDescription(await peer.createOffer())
  await gatherCandidates(peer)
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/sdp' },
    body: peer.localDescription.sdp,
  })
  if (response.status !== 201) throw new Error(`영상 서버 응답 ${response.status}`)
  await peer.setRemoteDescription({ type: 'answer', sdp: await response.text() })
  return response.headers.get('Location')
}
