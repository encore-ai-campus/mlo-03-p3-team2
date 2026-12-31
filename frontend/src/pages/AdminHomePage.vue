<script setup>
import { formatDateTime } from '../features/admin/data/adminTime'
import { computed, onScopeDispose, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AdminTopbar from '../features/admin/components/AdminTopbar.vue'
import AdminDashboard from '../features/admin/components/AdminDashboard.vue'
import { createBroadcast, fetchBroadcastList, fetchBroadcastOptions } from '../features/admin/api/console.js'
import { readSession } from '../features/auth/data/session.js'
import { categoryName, loadCategories } from '../features/live/data/broadcastCatalog.js'
import { queryText } from '../shared/query'
import { changeQuery, closeOverlay } from '../shared/routeState'

const router = useRouter()
const route = useRoute()
const broadcasts = ref([])
const statusFilter = computed({
  get() {
    const status = queryText(route.query.status)
    return ['waiting', 'live', 'ended'].includes(status) ? status : 'all'
  },
  set: (status) => changeQuery(router, { status: status === 'all' ? null : status }),
})
const query = computed({
  get: () => queryText(route.query.q, { trim: false }),
  set: (q) => changeQuery(router, { q }, { replace: true }),
})
const isLoading = ref(true)
const error = ref('')
const isCreateOpen = computed(() => route.path === '/' && queryText(route.query.create) === '1')
const isLoadingOptions = ref(false)
const isCreating = ref(false)
const createError = ref('')
const categories = ref([])
const newTitle = ref('')
const newCategoryId = ref('')
const isRecordingEnabled = ref(true)
let requestController

const stateOf = (item) => item.ended_at ? 'ended' : item.started_at ? 'live' : 'waiting'
const statusLabel = (state) => ({ live: '송출 중', waiting: '송출 전', ended: '종료' })[state]
const counts = computed(() => ({
  all: broadcasts.value.length,
  live: broadcasts.value.filter((item) => stateOf(item) === 'live').length,
  waiting: broadcasts.value.filter((item) => stateOf(item) === 'waiting').length,
  ended: broadcasts.value.filter((item) => stateOf(item) === 'ended').length,
}))
const visibleBroadcasts = computed(() => broadcasts.value.filter((item) => {
  const matchesState = statusFilter.value === 'all'
    || stateOf(item) === statusFilter.value
  const category = item.category ? `${item.category} ${categoryName(item.category)}` : ''
  const text = `${item.title} ${category}`.toLocaleLowerCase()
  return matchesState && text.includes(query.value.trim().toLocaleLowerCase())
}))

function dateLabel(value) {
  if (!value) return '시작 전'
  return value && !Number.isNaN(new Date(value).getTime()) ? formatDateTime(value) : '시간 정보 없음'
}

async function loadList() {
  requestController?.abort()
  requestController = new AbortController()
  isLoading.value = true
  error.value = ''
  broadcasts.value = []
  try {
    broadcasts.value = await fetchBroadcastList('live', requestController.signal)
  } catch (cause) {
    if (!requestController.signal.aborted) error.value = cause.message
  } finally {
    if (!requestController.signal.aborted) isLoading.value = false
  }
}

loadList()
loadCategories()
onScopeDispose(() => requestController?.abort())

function openCreateForm() {
  changeQuery(router, { create: '1' }, { overlay: true })
}

watch(isCreateOpen, async (open, _, onCleanup) => {
  if (!open) return
  createError.value = ''
  categories.value = []
  newTitle.value = ''
  newCategoryId.value = ''
  isRecordingEnabled.value = true
  const controller = new AbortController()
  const { signal } = controller
  onCleanup(() => controller.abort())
  isLoadingOptions.value = true
  try {
    const options = await fetchBroadcastOptions(signal)
    if (!signal.aborted) categories.value = options.categories
  } catch (cause) {
    if (!signal.aborted) createError.value = cause.message
  } finally {
    if (!signal.aborted) isLoadingOptions.value = false
  }
}, { immediate: true })

function closeCreateForm() {
  if (!isCreating.value && isCreateOpen.value) closeOverlay(router, ['create'])
}

async function submitBroadcast() {
  const session = readSession()
  const payload = {
    title: newTitle.value.trim(),
    category_id: Number(newCategoryId.value),
    is_recording_enabled: isRecordingEnabled.value,
  }
  if (!session?.access_token) {
    createError.value = '관리자 계정으로 다시 로그인해 주세요.'
    return
  }
  if (!payload.title || !Number.isInteger(payload.category_id) || payload.category_id < 1) {
    createError.value = '방송 제목과 카테고리를 모두 입력해 주세요.'
    return
  }

  isCreating.value = true
  createError.value = ''
  try {
    const created = await createBroadcast(payload, session.access_token)
    if (route.path !== '/') return
    const target = { path: `/broadcasts/${encodeURIComponent(created.route_key)}`, state: { overlayFrom: null } }
    await router[isCreateOpen.value ? 'replace' : 'push'](target)
  } catch (cause) {
    createError.value = cause.message
  } finally {
    isCreating.value = false
  }
}
</script>

<template>
  <div class="admin-console">
    <AdminTopbar active="live" />

    <main class="admin-main">
      <AdminDashboard />
      <div class="admin-page-head">
        <div>
          <p class="admin-eyebrow">ENSHORA CONSOLE</p>
          <h1>방송 목록</h1>
          <p class="admin-page-subtitle">방송 상태를 확인하고 관리하세요.</p>
        </div>
        <button
          class="admin-btn admin-btn--dark"
          type="button"
          @click="openCreateForm"
        >새 방송</button>
      </div>

      <section class="admin-panel" aria-label="방송 목록">
        <div class="admin-list-toolbar">
          <div class="admin-filters" role="group" aria-label="방송 상태">
            <button
              v-for="filter in [
                { id: 'all', name: '전체' },
                { id: 'live', name: '송출 중' },
                { id: 'waiting', name: '송출 전' },
                { id: 'ended', name: '종료' },
              ]"
              :key="filter.id"
              class="admin-filter"
              :class="{ 'is-selected': statusFilter === filter.id }"
              type="button"
              :aria-pressed="statusFilter === filter.id"
              @click="statusFilter = filter.id"
            >{{ filter.name }} <span>{{ isLoading ? '–' : counts[filter.id] }}</span></button>
          </div>
          <label class="admin-search">
            <span class="admin-search__icon" aria-hidden="true">⌕</span>
            <input
              v-model="query"
              type="search"
              placeholder="방송 제목 검색"
              aria-label="방송 제목 검색"
            />
          </label>
        </div>

        <span v-if="isLoading" class="loading-status" role="status">방송 목록을 불러오는 중</span>
        <div class="admin-table-wrap">
          <table class="admin-table">
            <thead>
              <tr>
                <th>상태</th><th>방송</th><th>대표 상품</th><th>시작 시각</th><th><span class="sr-only">관리</span></th>
              </tr>
            </thead>
            <tbody>
              <template v-if="isLoading">
                <tr v-for="n in 5" :key="n" aria-hidden="true">
                  <td v-for="column in 5" :key="column"><span class="skeleton-line skeleton-line--sub" /></td>
                </tr>
              </template>
              <tr v-else-if="error"><td colspan="5" class="admin-table-state admin-table-state--error">
                {{ error }} <button class="admin-inline-action" type="button" @click="loadList">다시 시도</button>
              </td></tr>
              <tr v-else-if="!visibleBroadcasts.length"><td colspan="5" class="admin-table-state">
                {{ query ? '검색 결과가 없습니다.' : '표시할 방송이 없습니다.' }}
              </td></tr>
              <tr v-for="item in visibleBroadcasts" v-else :key="item.id">
                <td>
                  <span class="admin-status" :class="`admin-status--${stateOf(item)}`">{{ statusLabel(stateOf(item)) }}</span>
                </td>
                <td class="admin-broadcast-cell">
                  <RouterLink :to="`/broadcasts/${encodeURIComponent(item.route_key)}`">{{ item.title }}</RouterLink>
                  <span v-if="item.category">{{ categoryName(item.category) }}</span>
                </td>
                <td>{{ item.representative_product?.name || '없음' }}</td>
                <td>{{ dateLabel(item.started_at) }}</td>
                <td class="admin-row-actions">
                  <RouterLink class="admin-btn admin-btn--small" :to="`/broadcasts/${encodeURIComponent(item.route_key)}`">관리</RouterLink>
                  <RouterLink class="admin-btn admin-btn--small" :to="{ path: `/broadcasts/${encodeURIComponent(item.route_key)}`, query: { panel: 'stats' } }">통계</RouterLink>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <footer class="admin-panel-foot">
          <span>{{ isLoading ? '불러오는 중' : `표시 ${visibleBroadcasts.length}개` }}</span>
        </footer>
      </section>
    </main>

    <div v-if="isCreateOpen" class="admin-dialog-backdrop" @click.self="closeCreateForm">
      <section class="admin-dialog" role="dialog" aria-modal="true" aria-labelledby="create-broadcast-title">
        <div class="admin-dialog-heading">
          <div><p class="admin-eyebrow">LIVE BROADCAST</p><h2 id="create-broadcast-title">새 방송 만들기</h2></div>
          <button class="admin-dialog-close" type="button" aria-label="닫기" :disabled="isCreating" @click="closeCreateForm">×</button>
        </div>
        <form class="admin-dialog-form" @submit.prevent="submitBroadcast">
          <label>
            <span>방송 제목</span>
            <input v-model="newTitle" maxlength="200" required placeholder="방송 제목을 입력해 주세요" :disabled="isLoadingOptions || isCreating" />
          </label>
          <label>
            <span>카테고리</span>
            <select v-model.number="newCategoryId" required :disabled="isLoadingOptions || isCreating">
              <option value="">카테고리 선택</option>
              <option v-for="category in categories" :key="category.id" :value="category.id">{{ categoryName(category.name) }}</option>
            </select>
          </label>
          <label class="admin-dialog-check">
            <input v-model="isRecordingEnabled" type="checkbox" :disabled="isCreating" />
            <span>녹화하고 다시보기로 저장</span>
          </label>
          <p v-if="!isRecordingEnabled" class="admin-dialog-status">계속 켜 두는 방송에 적합합니다. 만든 뒤에는 바꿀 수 없습니다.</p>
          <p v-if="isLoadingOptions" class="admin-dialog-status" role="status">카테고리를 불러오는 중…</p>
          <p v-else-if="createError" class="admin-dialog-error" role="alert">{{ createError }}</p>
          <div class="admin-dialog-actions">
            <button class="admin-btn" type="button" :disabled="isCreating" @click="closeCreateForm">취소</button>
            <button class="admin-btn admin-btn--dark" type="submit" :disabled="isLoadingOptions || isCreating || !categories.length">
              {{ isCreating ? '만드는 중…' : '방송 만들기' }}
            </button>
          </div>
        </form>
      </section>
    </div>
  </div>
</template>

<style scoped>
.admin-console { min-height: 100vh; color: var(--text); background: var(--admin-bg); }
.admin-main { width: min(1180px, calc(100% - 48px)); margin: 0 auto; padding: 32px 0 56px; }
.admin-page-head { display: flex; align-items: center; justify-content: space-between; gap: 20px; margin-bottom: 24px; }
.admin-eyebrow { margin-bottom: 8px; color: var(--text-muted); font-size: 12px; font-weight: 800; letter-spacing: .13em; }
.admin-page-head h1 { font-size: clamp(25px, 3vw, 31px); line-height: 1.2; letter-spacing: -.055em; }
.admin-page-subtitle { margin-top: 8px; color: var(--text-muted); font-size: 13px; }
.admin-btn { min-height: 38px; display: inline-flex; align-items: center; justify-content: center; padding: 0 16px; border: 1px solid var(--line-strong); border-radius: 10px; background: #fff; color: var(--text); font-size: 13px; font-weight: 680; white-space: nowrap; transition: .16s ease; }
.admin-btn:hover:not(:disabled) { border-color: var(--line-strong); background: var(--bg-soft); }
.admin-btn--dark { min-height: 42px; padding: 0 16px; border-color: var(--text); background: var(--text); color: #fff; }
.admin-btn--dark:hover:not(:disabled) { border-color: var(--line-strong); background: var(--text-2); }
.admin-btn--small { min-height: 34px; padding: 0 12px; }
.admin-panel { overflow: hidden; border: 1px solid var(--line); border-radius: 15px; background: #fff; }
.admin-list-toolbar { min-height: 78px; display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 16px 20px; }
.admin-filters { display: flex; flex-wrap: wrap; gap: 8px; }
.admin-filter { min-height: 38px; padding: 0 16px; border: 1px solid var(--line-strong); border-radius: 999px; background: #fff; color: var(--text-2); font-size: 13px; font-weight: 650; }
.admin-filter span { margin-left: 4px; color: var(--text-muted); font-variant-numeric: tabular-nums; }
.admin-filter:hover { border-color: var(--line-strong); }
.admin-filter.is-selected { border-color: var(--text); background: var(--text); color: #fff; }
.admin-filter.is-selected span { color: rgb(255 255 255 / 80%); }
.admin-search { width: min(270px, 34vw); min-height: 42px; display: flex; align-items: center; gap: 8px; padding: 0 12px; border: 1px solid var(--line-strong); border-radius: 10px; color: var(--text-muted); }
.admin-search:focus-within { border-color: var(--brand-strong); box-shadow: 0 0 0 3px color-mix(in srgb, var(--brand-strong) 18%, transparent); }
.admin-search__icon { font-size: 24px; line-height: 1; }
.admin-search input { width: 100%; min-width: 0; border: 0; outline: 0; background: transparent; color: var(--text); font-size: 13px; }
.admin-search input::placeholder { color: var(--text-muted); }
.admin-table-wrap { position: relative; overflow-x: auto; padding: 0 20px; }
.admin-table { width: 100%; border-collapse: collapse; text-align: left; }
.admin-table th { height: 44px; border-bottom: 1px solid var(--line); color: var(--text-muted); font-size: 12px; font-weight: 650; white-space: nowrap; }
.admin-table td { height: 78px; border-bottom: 1px solid var(--line); color: var(--text-2); font-size: 13px; }
.admin-table tbody tr:last-child td { border-bottom: 0; }
.admin-status { display: inline-flex; align-items: center; min-height: 27px; padding: 0 8px; border-radius: 8px; font-size: 12px; font-weight: 750; white-space: nowrap; }
.admin-status--live { color: var(--brand-strong); background: var(--brand-tint); }
.admin-status--waiting { color: var(--info); background: var(--info-bg); }
.admin-status--ended { color: var(--neutral); background: var(--neutral-bg); }
.admin-broadcast-cell a { display: block; width: fit-content; max-width: 300px; overflow: hidden; color: var(--text); font-weight: 750; text-overflow: ellipsis; white-space: nowrap; }
.admin-broadcast-cell a:hover { text-decoration: underline; text-underline-offset: 3px; }
.admin-broadcast-cell span { display: block; margin-top: 8px; color: var(--text-muted); font-size: 12px; }
.admin-row-actions { display: flex; align-items: center; justify-content: flex-end; gap: 8px; }
.admin-table-state { height: 160px !important; color: var(--text-muted) !important; text-align: center; }
.admin-table-state--error { color: var(--danger) !important; }
.admin-inline-action { margin-left: 8px; color: var(--text); font-weight: 700; text-decoration: underline; text-underline-offset: 3px; }
.admin-panel-foot { display: flex; justify-content: space-between; gap: 12px; padding: 16px 20px; border-top: 1px solid var(--line); color: var(--text-muted); font-size: 12px; }
.admin-dialog-backdrop { position: fixed; inset: 0; z-index: 20; display: grid; place-items: center; padding: 20px; background: rgb(20 22 27 / 48%); }
.admin-dialog { width: min(460px, 100%); padding: 24px; border: 1px solid var(--line); border-radius: 16px; background: #fff; box-shadow: 0 20px 70px rgb(0 0 0 / 18%); }
.admin-dialog-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; margin-bottom: 20px; }
.admin-dialog-heading h2 { font-size: 22px; letter-spacing: -.04em; }
.admin-dialog-close { width: 34px; height: 34px; border-radius: 8px; color: var(--text-muted); font-size: 24px; line-height: 1; }
.admin-dialog-form { display: grid; gap: 16px; }
.admin-dialog-form label { display: grid; gap: 8px; color: var(--text-2); font-size: 12px; font-weight: 700; }
.admin-dialog-form input, .admin-dialog-form select { width: 100%; min-height: 44px; padding: 0 12px; border: 1px solid var(--line-strong); border-radius: 9px; background: #fff; color: var(--text); font-size: 13px; }
.admin-dialog-form .admin-dialog-check { display: flex; align-items: center; }
.admin-dialog-form .admin-dialog-check input { width: 16px; min-height: 16px; accent-color: var(--brand-strong); }
.admin-dialog-form input:focus, .admin-dialog-form select:focus { outline: 0; border-color: var(--brand-strong); box-shadow: 0 0 0 3px color-mix(in srgb, var(--brand-strong) 18%, transparent); }
.admin-dialog-status, .admin-dialog-error { margin: 0; font-size: 12px; }
.admin-dialog-status { color: var(--text-muted); }
.admin-dialog-error { padding: 8px 12px; border: 1px solid color-mix(in srgb, var(--danger) 25%, transparent); background: var(--danger-bg); color: var(--danger); }
.admin-dialog-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 4px; }
.admin-dialog-actions button:disabled, .admin-dialog-close:disabled, .admin-dialog-form :disabled { border-color: var(--line); background: var(--bg-soft); color: var(--text-muted); }
.admin-dialog-actions button:disabled, .admin-dialog-close:disabled { cursor: wait; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; }
.admin-console :is(button, a):focus-visible { outline: 2px solid var(--brand-strong); box-shadow: 0 0 0 3px color-mix(in srgb, var(--brand-strong) 18%, transparent); }
@media (max-width: 760px) {
  .admin-main { width: calc(100% - 28px); }
  .admin-list-toolbar { align-items: stretch; flex-direction: column; }
  .admin-search { width: 100%; }
  .admin-table { min-width: 700px; }
}
</style>
