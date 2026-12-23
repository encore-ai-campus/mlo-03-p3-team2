import { channelOf, findBroadcastByRoute } from './broadcastCatalog'

const DEMO_ID = /^demo-(\d+)-(\d+)$/

export function findDemoProduct(id) {
  const match = DEMO_ID.exec(String(id))
  if (!match) return null

  const broadcast = findBroadcastByRoute(match[1])
  const index = Number(match[2]) - 1
  const product = broadcast?.products[index]
  if (!broadcast || !product) return null

  return { id: String(id), product, broadcast, channel: channelOf(broadcast), index }
}

export function relatedDemoProducts(currentId, limit = 4) {
  const current = findDemoProduct(currentId)
  if (!current) return []

  return current.broadcast.products
    .map((product, index) => ({
      id: `demo-${current.broadcast.routeId}-${index + 1}`,
      product,
      broadcast: current.broadcast,
      channel: current.channel,
    }))
    .filter(({ id }) => id !== current.id)
    .slice(0, limit)
}
