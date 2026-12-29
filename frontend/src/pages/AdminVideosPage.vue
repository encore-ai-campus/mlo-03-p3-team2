<script setup>
import { computed, nextTick, onScopeDispose, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import AdminTopbar from '../features/admin/components/AdminTopbar.vue'
import { fetchAdminVideos } from '../features/admin/api/console.js'
import { broadcastPath } from '../features/live/data/broadcastPath'

const route = useRoute()
const kind = computed(() => route.path === '/shorts' ? 'clip' : 'replay')
const label = computed(() => kind.value === 'clip' ? '숏클립' : '다시보기')
const items = ref([])
const query = ref('')
const nextAfterId = ref(null)
const isLoading = ref(false)
const error = ref('')
const preview = ref(null)
const previewItem = ref(null)
const statusLabels = { published: '게시 중', processing: '처리 중', archived: '보관됨', deleted: '삭제됨' }
let controller
const searchTerm = ref('')

async function openPreview(item) {
  previewItem.value = item
  await nextTick()
  preview.value.showModal()
}

function duration(seconds) {
  const minutes = Math.floor(seconds / 60)
  return String(minutes).padStart(2, '0') + ':' + String(seconds % 60).padStart(2, '0')
}

async function loadVideos(afterId = 0) {
  controller?.abort()
  controller = new AbortController()
  const { signal } = controller
  if (!afterId) {
    searchTerm.value = query.value.trim()
    items.value = []
    nextAfterId.value = null
  }
  isLoading.value = true
  error.value = ''
  try {
    const page = await fetchAdminVideos(kind.value, { afterId, q: searchTerm.value }, signal)
    if (signal.aborted) return
    items.value.push(...page.items)
    nextAfterId.value = page.next_after_id
  } catch (cause) {
    if (!signal.aborted) error.value = cause.message
  } finally {
    if (!signal.aborted) isLoading.value = false
  }
}

watch(kind, () => {
  preview.value?.close()
  query.value = ''
  loadVideos()
}, { immediate: true })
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
          <strong>표시 {{ items.length }}개</strong>
          <form role="search" @submit.prevent="loadVideos()">
            <label class="admin-search">
              <span aria-hidden="true">⌕</span>
              <input v-model="query" type="search" maxlength="80" :placeholder="label + ' 제목 검색'" :aria-label="label + ' 제목 검색'" />
            </label>
            <button class="admin-btn admin-btn--dark" type="submit">검색</button>
          </form>
        </div>

        <table v-if="items.length" class="admin-table">
          <thead>
            <tr><th>{{ label }}</th><th>연결 방송</th><th>재생 시간</th><th>조회수</th><th>상태</th><th>재생</th></tr>
          </thead>
          <tbody>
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
                {{ item.broadcast_title || (item.broadcast_route_key ? '' : '연결 방송 없음') }}
                <RouterLink v-if="item.broadcast_route_key" :to="'/broadcasts/' + encodeURIComponent(item.broadcast_route_key)">방송 관리</RouterLink>
              </td>
              <td>{{ duration(item.duration_sec) }}</td>
              <td>{{ item.view_count.toLocaleString('ko-KR') }}회</td>
              <td><span class="admin-status" :class="{ published: item.status === 'published' }">{{ statusLabels[item.status] || item.status }}</span></td>
              <td><button class="admin-btn" type="button" @click="openPreview(item)">미리보기</button></td>
            </tr>
          </tbody>
        </table>
        <footer>
          <p v-if="isLoading" role="status">{{ label }} 목록을 불러오는 중…</p>
          <p v-else-if="error" role="alert">
            {{ error }} <button class="admin-btn" type="button" @click="loadVideos(nextAfterId ?? 0)">다시 시도</button>
          </p>
          <p v-else-if="!items.length" role="status">{{ searchTerm ? '검색 결과가 없습니다.' : '표시할 영상이 없습니다.' }}</p>
          <button v-else-if="nextAfterId !== null" class="admin-btn" type="button" @click="loadVideos(nextAfterId)">더 보기</button>
        </footer>
      </section>
    </main>

    <dialog ref="preview" role="dialog" aria-labelledby="preview-title" @click.self="preview.close()" @close="previewItem = null">
      <div v-if="previewItem" class="preview-body">
        <div class="admin-dialog-heading">
          <h2 id="preview-title">{{ previewItem.title }}</h2>
          <button type="button" aria-label="미리보기 닫기" @click="preview.close()">×</button>
        </div>
        <video :src="previewItem.video_url" :poster="previewItem.thumbnail_url || undefined" controls autoplay playsinline></video>
        <a :href="'https://enshora.kro.kr' + broadcastPath(kind, previewItem.route_key)" target="_blank" rel="noopener noreferrer">스토어에서 보기 ↗</a>
      </div>
    </dialog>
  </div>
</template>

<style scoped>
.admin-console { min-height: 100vh; color: #17191d; background: #f4f5f7; }
.admin-main { width: min(1180px, calc(100% - 48px)); margin: 0 auto; padding: 34px 0 60px; }
.admin-page-head { margin-bottom: 22px; }
.admin-eyebrow { margin-bottom: 6px; color: #9a9da5; font-size: 10px; font-weight: 800; letter-spacing: .13em; }
h1 { font-size: clamp(25px, 3vw, 31px); line-height: 1.2; letter-spacing: -.055em; }
.admin-page-subtitle { margin-top: 8px; color: #828690; font-size: 13px; }
.admin-panel { padding: 0 22px; border: 1px solid #e5e6e9; border-radius: 15px; background: #fff; box-shadow: 0 4px 20px rgb(24 30 44 / 3%); }
.admin-list-toolbar, .admin-dialog-heading { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
.admin-list-toolbar { min-height: 78px; padding: 16px 0; font-size: 14px; }
form, .admin-search { display: flex; gap: 8px; }
.admin-search { width: 270px; min-height: 42px; align-items: center; padding: 0 12px; border: 1px solid #dfe1e5; border-radius: 10px; color: #9b9ea6; font-size: 24px; }
.admin-search:focus-within { border-color: #ad7e87; box-shadow: 0 0 0 3px rgb(219 49 82 / 8%); }
.admin-search input { width: 100%; min-width: 0; border: 0; outline: 0; background: transparent; color: #17191d; font-size: 13px; }
.admin-btn { min-height: 34px; padding: 0 12px; border: 1px solid #dadce1; border-radius: 10px; background: #fff; color: #24262b; font-size: 13px; font-weight: 680; white-space: nowrap; }
.admin-btn:hover { border-color: #db3152; }
.admin-btn--dark { padding: 0 19px; border-color: #17191d; background: #17191d; color: #fff; }
.admin-table { width: 100%; border-collapse: collapse; text-align: left; }
th { height: 44px; border-bottom: 1px solid #e5e6e9; color: #848892; font-size: 12px; font-weight: 650; }
td { padding: 16px 12px 16px 0; border-bottom: 1px solid #eeeef0; color: #30333a; font-size: 13px; white-space: nowrap; }
td:first-child, td:nth-child(2) { width: 40%; white-space: normal; overflow-wrap: anywhere; }
td:nth-child(2) { width: 20%; }
.video-info { display: flex; align-items: center; gap: 14px; }
.video-info p, small { display: block; margin-top: 5px; color: #747983; font-size: 12px; }
.thumbnail { position: relative; display: grid; place-items: center; flex: 0 0 96px; height: 64px; overflow: hidden; border-radius: 8px; background: #f7f8fa; color: #747983; font-size: 12px; }
.thumbnail img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.admin-status { display: inline-flex; align-items: center; min-height: 27px; padding: 0 10px; border-radius: 8px; font-size: 11px; font-weight: 750; background: #f0f1f3; }
.published { color: #bd2949; background: #fff0f3; }
a { display: block; width: fit-content; margin-top: 6px; color: #c7294a; font-size: 13px; font-weight: 700; }
a:hover { text-decoration: underline; }
footer { text-align: center; color: #747983; font-size: 13px; }
footer:not(:empty) { padding: 28px 0; }
[role="alert"] { color: #b42c49; }
dialog { width: min(740px, 94vw); margin: auto; padding: 0; border: 0; border-radius: 16px; background: #fff; box-shadow: 0 20px 70px rgb(0 0 0 / 18%); }
dialog::backdrop { background: rgb(20 22 27 / 48%); }
.preview-body { padding: 20px; }
h2 { font-size: 22px; letter-spacing: -.04em; overflow-wrap: anywhere; }
.admin-dialog-heading button { min-width: 34px; height: 34px; color: #747983; font-size: 24px; }
video { display: block; width: 100%; max-height: 65vh; margin: 16px 0; border-radius: 10px; background: #17191d; }
@media (max-width: 840px) {
  .admin-main { width: calc(100% - 28px); padding-top: 25px; }
  .admin-panel { padding: 0 14px; }
  .admin-list-toolbar { align-items: stretch; flex-direction: column; }
  .admin-search { width: 100%; min-width: 0; }
  thead { display: none; }
  table, tbody { display: block; }
  tr { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; padding: 16px 0; border-top: 1px solid #eeeef0; }
  td { border: 0; padding: 0; }
  td:first-child, td:nth-child(2) { width: 100%; }
  td:last-child { margin-left: auto; }
}
</style>
