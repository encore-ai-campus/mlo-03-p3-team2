<script setup>
import { computed, onScopeDispose, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AdminTopbar from '../features/admin/components/AdminTopbar.vue'
import { fetchAdminVideos } from '../features/admin/api/console.js'
import LoadingSpinner from '../shared/components/LoadingSpinner.vue'
import { broadcastPath } from '../features/live/data/broadcastPath'
import { queryText } from '../shared/query'
import { changeQuery, closeOverlay, pageCount } from '../shared/routeState'

const route = useRoute()
const router = useRouter()
const isVideoList = computed(() => ['/shorts', '/replays'].includes(route.path))
const kind = computed(() => route.path === '/shorts' ? 'clip' : 'replay')
const label = computed(() => kind.value === 'clip' ? '숏클립' : '다시보기')
const items = ref([])
const query = ref('')
const nextAfterId = ref(null)
const isLoading = ref(false)
const error = ref('')
const preview = ref(null)
const previewId = computed(() => queryText(route.query.preview))
const previewItem = computed(() => items.value.find(item => String(item.id) === previewId.value))
const statusLabels = { published: '게시 중', processing: '처리 중', archived: '보관됨', deleted: '삭제됨' }
let controller
let loadedPages = 0
let requestedPages = 1
const searchTerm = computed(() => queryText(route.query.q))

function submitSearch() {
  const q = query.value.trim()
  if (q === searchTerm.value) resetList()
  else changeQuery(router, { q, pages: null, preview: null })
}

function openPreview(item) {
  changeQuery(router, { preview: item.id }, { overlay: true })
}

function closePreview() {
  closeOverlay(router, ['preview'])
}

function linkedBroadcastKey(item) {
  return item.broadcast_key || item.broadcast_route_key
}

function duration(seconds) {
  const minutes = Math.floor(seconds / 60)
  return String(minutes).padStart(2, '0') + ':' + String(seconds % 60).padStart(2, '0')
}

async function loadVideos(pages = requestedPages, savePages = false) {
  if (isLoading.value) return
  requestedPages = pages
  const { signal } = controller
  const path = route.path
  const videoKind = kind.value
  const q = searchTerm.value
  isLoading.value = true
  error.value = ''
  try {
    while (loadedPages < pages && nextAfterId.value !== null) {
      const page = await fetchAdminVideos(videoKind, { afterId: nextAfterId.value, q }, signal)
      if (signal.aborted || route.path !== path || searchTerm.value !== q) return
      items.value.push(...page.items)
      nextAfterId.value = page.next_after_id
      loadedPages += 1
    }
    if (savePages) changeQuery(router, { pages: loadedPages > 1 ? Math.min(loadedPages, 10) : null }, { replace: true })
  } catch (cause) {
    if (!signal.aborted) error.value = cause.message
  } finally {
    if (!signal.aborted) isLoading.value = false
  }
}

function resetList() {
  controller?.abort()
  controller = new AbortController()
  loadedPages = 0
  items.value = []
  nextAfterId.value = 0
  isLoading.value = false
  loadVideos(pageCount(route.query.pages))
}

watch([kind, searchTerm], () => {
  if (!isVideoList.value) return
  query.value = searchTerm.value
  resetList()
}, { immediate: true })
watch([previewId, previewItem, isLoading, preview], ([id, item, loading, dialog]) => {
  if (!dialog || !isVideoList.value) return
  if (item && !dialog.open) dialog.showModal()
  if (!item && dialog.open) dialog.close()
  if (id && !item && !loading && !error.value) changeQuery(router, { preview: null }, { replace: true })
}, { flush: 'post' })
onScopeDispose(() => controller?.abort())
</script>

<template>
  <div class="admin-console">
    <AdminTopbar :active="kind === 'clip' ? 'shorts' : 'replays'" />
    <main class="admin-main">
      <header class="admin-page-head">
        <p class="admin-eyebrow">ENSHORA CONSOLE</p>
        <h1>{{ label }} 관리</h1>
        <p class="admin-page-subtitle">영상 정보를 확인하고 연결된 방송을 관리하세요.</p>
      </header>

      <section class="admin-panel" :aria-label="label + ' 목록'">
        <div class="admin-list-toolbar">
          <strong>{{ isLoading && !items.length ? '불러오는 중' : `표시 ${items.length}개` }}</strong>
          <form role="search" @submit.prevent="submitSearch">
            <label class="admin-search">
              <span aria-hidden="true">⌕</span>
              <input v-model="query" type="search" maxlength="80" :placeholder="label + ' 제목 검색'" :aria-label="label + ' 제목 검색'" />
            </label>
            <button class="admin-btn admin-btn--dark" type="submit">검색</button>
          </form>
        </div>

        <table v-if="items.length || isLoading" class="admin-table">
          <thead>
            <tr><th>{{ label }}</th><th>연결 방송</th><th>재생 시간</th><th>조회수</th><th>상태</th><th>재생</th></tr>
          </thead>
          <tbody>
            <template v-if="!items.length">
              <tr v-for="n in 5" :key="n" aria-hidden="true">
                <td>
                  <div class="video-info">
                    <div class="thumbnail skeleton-box"><LoadingSpinner /></div>
                    <span class="skeleton-line skeleton-line--title" />
                  </div>
                </td>
                <td v-for="column in 5" :key="column"><span class="skeleton-line skeleton-line--sub" /></td>
              </tr>
            </template>
            <tr v-for="item in items" :key="item.id">
              <td>
                <div class="video-info">
                  <div class="thumbnail">
                    <span>{{ label }}</span>
                    <img v-if="item.thumbnail_url" :src="item.thumbnail_url" alt="" loading="lazy" @error="$event.target.hidden = true" />
                  </div>
                  <div>
                    <strong>{{ item.title }}</strong>
                    <p v-if="item.description">{{ item.description }}</p>
                    <small>{{ item.route_key }}</small>
                  </div>
                </div>
              </td>
              <td>
                {{ item.broadcast_title || (linkedBroadcastKey(item) ? '' : '연결 방송 없음') }}
                <RouterLink v-if="linkedBroadcastKey(item)" :to="'/broadcasts/' + encodeURIComponent(linkedBroadcastKey(item))">방송 관리</RouterLink>
              </td>
              <td>{{ duration(item.duration_sec) }}</td>
              <td>{{ item.view_count.toLocaleString('ko-KR') }}회</td>
              <td><span class="admin-status" :class="{ published: item.status === 'published' }">{{ statusLabels[item.status] || item.status }}</span></td>
              <td><button class="admin-btn" type="button" @click="openPreview(item)">미리보기</button></td>
            </tr>
          </tbody>
        </table>
        <footer>
          <p v-if="isLoading" role="status" :class="{ 'loading-status': !items.length }">{{ label }} 목록을 불러오는 중…</p>
          <p v-else-if="error" role="alert">
            {{ error }} <button class="admin-btn" type="button" @click="loadVideos(requestedPages, requestedPages > pageCount(route.query.pages))">다시 시도</button>
          </p>
          <p v-else-if="!items.length" role="status">{{ searchTerm ? '검색 결과가 없습니다.' : '표시할 영상이 없습니다.' }}</p>
          <button v-else-if="nextAfterId !== null" class="admin-btn" type="button" @click="loadVideos(loadedPages + 1, true)">더 보기</button>
        </footer>
      </section>
    </main>

    <dialog ref="preview" role="dialog" aria-labelledby="preview-title" @click.self="closePreview" @cancel.prevent="closePreview">
      <div v-if="previewItem" class="preview-body">
        <div class="admin-dialog-heading">
          <h2 id="preview-title">{{ previewItem.title }}</h2>
          <button type="button" aria-label="미리보기 닫기" @click="closePreview">×</button>
        </div>
        <video :src="previewItem.video_url" :poster="previewItem.thumbnail_url || undefined" controls autoplay playsinline></video>
        <a :href="'https://enshora.kro.kr' + broadcastPath(kind, previewItem.route_key)" target="_blank" rel="noopener noreferrer">스토어에서 보기 ↗</a>
      </div>
    </dialog>
  </div>
</template>

<style scoped>
.admin-console { min-height: 100vh; color: var(--text); background: var(--admin-bg); }
.admin-main { width: min(1180px, calc(100% - 48px)); margin: 0 auto; padding: 32px 0 56px; }
.admin-page-head { margin-bottom: 24px; }
.admin-eyebrow { margin-bottom: 8px; color: var(--text-muted); font-size: 12px; font-weight: 800; letter-spacing: .13em; }
h1 { font-size: clamp(25px, 3vw, 31px); line-height: 1.2; letter-spacing: -.055em; }
.admin-page-subtitle { margin-top: 8px; color: var(--text-muted); font-size: 13px; }
.admin-panel { padding: 0 20px; border: 1px solid var(--line); border-radius: 15px; background: #fff; }
.admin-list-toolbar, .admin-dialog-heading { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
.admin-list-toolbar { min-height: 78px; padding: 16px 0; font-size: 14px; }
form, .admin-search { display: flex; gap: 8px; }
.admin-search { width: 270px; min-height: 42px; align-items: center; padding: 0 12px; border: 1px solid var(--line-strong); border-radius: 10px; color: var(--text-muted); font-size: 24px; }
.admin-search:focus-within { border-color: var(--brand-strong); box-shadow: 0 0 0 3px color-mix(in srgb, var(--brand-strong) 18%, transparent); }
.admin-search input { width: 100%; min-width: 0; border: 0; outline: 0; background: transparent; color: var(--text); font-size: 13px; }
.admin-search input::placeholder { color: var(--text-muted); }
.admin-btn { min-height: 34px; padding: 0 12px; border: 1px solid var(--line-strong); border-radius: 10px; background: #fff; color: var(--text); font-size: 13px; font-weight: 680; white-space: nowrap; }
.admin-btn:hover { background: var(--bg-soft); }
.admin-btn--dark { padding: 0 16px; border-color: var(--text); background: var(--text); color: #fff; }
.admin-btn--dark:hover { border-color: var(--line-strong); background: var(--text-2); }
.admin-table { width: 100%; border-collapse: collapse; text-align: left; }
th { height: 44px; border-bottom: 1px solid var(--line); color: var(--text-muted); font-size: 12px; font-weight: 650; }
td { padding: 16px 12px 16px 0; border-bottom: 1px solid var(--line); color: var(--text-2); font-size: 13px; white-space: nowrap; }
td:first-child, td:nth-child(2) { width: 40%; white-space: normal; overflow-wrap: anywhere; }
td:nth-child(2) { width: 20%; }
.video-info { display: flex; align-items: center; gap: 16px; }
.video-info p, small { display: block; margin-top: 4px; color: var(--text-muted); font-size: 12px; }
.thumbnail { position: relative; display: grid; place-items: center; flex: 0 0 96px; height: 64px; overflow: hidden; border-radius: 8px; background: var(--bg-soft); color: var(--text-muted); font-size: 12px; }
.thumbnail img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.admin-status { display: inline-flex; align-items: center; min-height: 27px; padding: 0 8px; border-radius: 8px; font-size: 12px; font-weight: 750; color: var(--neutral); background: var(--neutral-bg); }
.published { color: var(--success); background: var(--success-bg); }
a { display: block; width: fit-content; margin-top: 8px; color: var(--brand-strong); font-size: 13px; font-weight: 700; }
a:hover { text-decoration: underline; }
footer { text-align: center; color: var(--text-muted); font-size: 13px; }
footer:not(:empty) { padding: 28px 0; }
[role="alert"] { padding-inline: 16px; border: 1px solid color-mix(in srgb, var(--danger) 25%, transparent); background: var(--danger-bg); color: var(--danger); }
dialog { width: min(740px, 94vw); margin: auto; padding: 0; border: 0; border-radius: 16px; background: #fff; box-shadow: 0 20px 70px rgb(0 0 0 / 18%); }
dialog::backdrop { background: rgb(20 22 27 / 48%); }
.preview-body { padding: 20px; }
h2 { font-size: 22px; letter-spacing: -.04em; overflow-wrap: anywhere; }
.admin-dialog-heading button { min-width: 34px; height: 34px; color: var(--text-muted); font-size: 24px; }
video { display: block; width: 100%; max-height: 65vh; margin: 16px 0; border-radius: 10px; background: var(--player-bg); }
.admin-console :is(button, a):focus-visible { outline: 2px solid var(--brand-strong); box-shadow: 0 0 0 3px color-mix(in srgb, var(--brand-strong) 18%, transparent); }
@media (max-width: 840px) {
  .admin-main { width: calc(100% - 28px); }
  .admin-list-toolbar { align-items: stretch; flex-direction: column; }
  .admin-search { width: 100%; min-width: 0; }
  thead { display: none; }
  table, tbody { display: block; }
  tr { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; padding: 16px 0; border-top: 1px solid var(--line); }
  td { border: 0; padding: 0; }
  td:first-child, td:nth-child(2) { width: 100%; }
  td:last-child { margin-left: auto; }
}
</style>
