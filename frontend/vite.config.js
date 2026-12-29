import vue from '@vitejs/plugin-vue'
import { fileURLToPath } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import { replayMedia } from './replayMedia.js'

const root = fileURLToPath(new URL('.', import.meta.url))

function mediaDirs(mode) {
  const env = loadEnv(mode, root, ['REPLAY_', 'LIVE_LOOP_'])
  return { replayDir: env.REPLAY_MEDIA_DIR, liveLoopDir: env.LIVE_LOOP_MEDIA_DIR }
}

export default defineConfig(({ mode }) => ({
  plugins: [vue(), replayMedia(mediaDirs(mode))],
  server: {
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', ws: true },
      // 라이브 송출·시청은 로컬 MediaMTX로 보낸다. 다른 /media/ 파일은 replayMedia가 제공한다.
      '^/media/[^/]+/(whip|whep)': { target: 'http://127.0.0.1:8889' },
    },
  },
}))
