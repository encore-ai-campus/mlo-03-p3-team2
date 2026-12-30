import { createReadStream } from 'node:fs'
import { stat } from 'node:fs/promises'
import { join } from 'node:path'
import { pipeline } from 'node:stream'

export const REPLAY_PATH = '/media/replays/'
export const LIVE_LOOP_PATH = '/media/live-loops/'
const CONTENT_TYPES = { mp4: 'video/mp4', jpg: 'image/jpeg', json: 'application/json' }

// 'bytes=시작-끝' 헤더 하나를 해석한다. 전체 응답이면 null, 범위를 벗어나면 false를 반환한다.
export function parseRange(header, size) {
  const match = /^bytes=(\d*)-(\d*)$/.exec(header ?? '')
  if (!match || (!match[1] && !match[2])) return null
  const [, first, last] = match
  const start = first ? Number(first) : Math.max(0, size - Number(last))
  const end = first && last ? Math.min(Number(last), size - 1) : size - 1
  if (first && last && Number(last) < start) return null
  return start < size ? { start, end } : false
}

export function createReplayHandler(mediaDir, basePath = REPLAY_PATH) {
  return async (req, res, next) => {
    const path = req.url.split('?')[0]
    if (!path.startsWith(basePath) || !['GET', 'HEAD'].includes(req.method)) return next()

    const fail = (status, headers = {}) => res.writeHead(status, headers).end()
    const name = path.slice(basePath.length)
    const extension = /^[\w-]+\.(mp4|jpg|json)$/.exec(name)?.[1]
    if (!mediaDir || !extension) return fail(404)

    const file = join(mediaDir, name)
    const info = await stat(file).catch(() => null)
    if (!info?.isFile()) return fail(404)

    const range = parseRange(req.headers.range, info.size)
    if (range === false) return fail(416, { 'Content-Range': `bytes */${info.size}` })
    const { start, end } = range ?? { start: 0, end: info.size - 1 }
    res.writeHead(range ? 206 : 200, {
      'Accept-Ranges': 'bytes',
      'Content-Type': CONTENT_TYPES[extension],
      'Content-Length': info.size ? end - start + 1 : 0,
      ...(range && { 'Content-Range': `bytes ${start}-${end}/${info.size}` }),
    })
    if (req.method === 'HEAD' || !info.size) return res.end()
    // 탐색하거나 페이지를 떠나 연결이 끊기면 파일 스트림도 함께 닫는다.
    pipeline(createReadStream(file, { start, end }), res, () => {})
  }
}

// 운영에서는 Nginx가 같은 경로를 제공하므로 로컬 dev·preview 서버에만 연결한다.
export function replayMedia({ replayDir, liveLoopDir }) {
  const attach = (server) => {
    server.middlewares.use(createReplayHandler(replayDir))
    server.middlewares.use(createReplayHandler(liveLoopDir, LIVE_LOOP_PATH))
  }
  return { name: 'replay-media', configureServer: attach, configurePreviewServer: attach }
}
