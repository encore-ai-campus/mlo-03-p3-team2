import demoData from './demoBroadcasts.js'

export function findStudioBroadcast(broadcastId, lives = demoData.LIVES) {
  return lives.find(({ routeId }) => String(routeId) === String(broadcastId))
}
