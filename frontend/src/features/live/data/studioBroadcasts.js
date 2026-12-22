export function findStudioBroadcast(broadcastId, lives = window.LO_DATA.LIVES) {
  return lives.find(({ routeId }) => String(routeId) === String(broadcastId))
}
