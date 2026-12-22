import { findStudioBroadcast } from './features/live/data/studioBroadcasts'
import { watchStudio } from './features/live/webrtc/studioViewer'

const broadcastId = window.location.pathname.match(/^\/live\/([^/]+)\/?$/)?.[1]
let closeViewer

function startViewer() {
  closeViewer?.()
  closeViewer = watchStudio(document, broadcastId)
}

function stopViewer() {
  closeViewer?.()
  closeViewer = undefined
}

if (findStudioBroadcast(broadcastId)) {
  // 빌드하면 이 모듈이 app.js보다 먼저 실행되므로 플레이어가 그려진 뒤 연결합니다.
  document.addEventListener('DOMContentLoaded', startViewer)
  window.addEventListener('pagehide', stopViewer)
  window.addEventListener('pageshow', (event) => {
    if (event.persisted) startViewer()
  })
}
