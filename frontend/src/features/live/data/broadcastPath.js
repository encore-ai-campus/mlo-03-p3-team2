export const BROADCAST_PATHS = { live: '/live', clip: '/shorts', replay: '/replays' }

export const broadcastPath = (type, routeId) => (
  `${BROADCAST_PATHS[type]}/${encodeURIComponent(routeId)}`
)
