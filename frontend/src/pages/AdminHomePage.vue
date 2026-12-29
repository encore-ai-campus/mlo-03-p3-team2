<script setup>
import { computed, onScopeDispose, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AdminTopbar from '../features/admin/components/AdminTopbar.vue'
import AdminDashboard from '../features/admin/components/AdminDashboard.vue'
import { createBroadcast, fetchBroadcastList, fetchBroadcastOptions } from '../features/admin/api/console.js'
import { readSession } from '../features/auth/data/session.js'

const route = useRoute()
const router = useRouter()
const isReplayPage = computed(() => route.path === '/replays')
const title = computed(() => isReplayPage.value ? '다시보기 관리' : '방송 목록')
const activeType = computed(() => isReplayPage.value ? 'replay' : 'live')
const broadcasts = ref([])
const statusFilter = ref('all')
const query = ref('')
const isLoading = ref(false)
const error = ref('')
const notice = ref('')
const isCreateOpen = ref(false)
const isLoadingOptions = ref(false)
const isCreating = ref(false)
const createError = ref('')
const channels = ref([])
const categories = ref([])
const newTitle = ref('')
const newChannelId = ref('')
const newCategoryId = ref('')
let requestController
let optionsController

const stateOf = (item) => item.ended_at ? 'ended' : item.started_at ? 'live' : 'waiting'
const statusLabel = (state) => ({ live: '송출 중', waiting: '송출 전', ended: '종료' })[state]
const counts = computed(() => ({
  all: broadcasts.value.length,
  live: broadcasts.value.filter((item) => stateOf(item) === 'live').length,
  waiting: broadcasts.value.filter((item) => stateOf(item) === 'waiting').length,
  ended: broadcasts.value.filter((item) => stateOf(item) === 'ended').length,
}))
const visibleBroadcasts = computed(() => broadcasts.value.filter((item) => {
  const matchesState = isReplayPage.value || statusFilter.value === 'all'
    || stateOf(item) === statusFilter.value
  const text = `${item.title} ${item.channel?.name ?? ''} ${item.category ?? ''}`.toLocaleLowerCase()
  return matchesState && text.includes(query.value.trim().toLocaleLowerCase())
}))

function dateLabel(value) {
  if (!value) return '시작 전'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '시간 정보 없음'
  return new Intl.DateTimeFormat('ko-KR', {
    month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false,
  }).format(date)
}

async function loadList() {
  requestController?.abort()
  requestController = new AbortController()
  isLoading.value = true
  error.value = ''
  broadcasts.value = []
  try {
    broadcasts.value = await fetchBroadcastList(activeType.value, requestController.signal)
  } catch (cause) {
    if (!requestController.signal.aborted) error.value = cause.message
  } finally {
    if (!requestController.signal.aborted) isLoading.value = false
  }
}

watch(activeType, loadList, { immediate: true })
onScopeDispose(() => {
  requestController?.abort()
  optionsController?.abort()
})

function unavailable(action) {
  if (action === 'stats') notice.value = '방송 통계 API가 아직 없어 통계를 표시할 수 없습니다.'
}

async function openCreateForm() {
  isCreateOpen.value = true
  createError.value = ''
  channels.value = []
  categories.value = []
  newTitle.value = ''
  newChannelId.value = ''
  newCategoryId.value = ''
  optionsController?.abort()
  optionsController = new AbortController()
  isLoadingOptions.value = true
  try {
    const options = await fetchBroadcastOptions(optionsController.signal)
    if (optionsController.signal.aborted) return
    channels.value = options.channels
    categories.value = options.categories
  } catch (cause) {
    if (!optionsController.signal.aborted) createError.value = cause.message
  } finally {
    if (!optionsController.signal.aborted) isLoadingOptions.value = false
  }
}

function closeCreateForm() {
  if (isCreating.value) return
  optionsController?.abort()
  isCreateOpen.value = false
}

async function submitBroadcast() {
  const session = readSession()
  const payload = {
    title: newTitle.value.trim(),
    channel_id: Number(newChannelId.value),
    category_id: Number(newCategoryId.value),
  }
  if (!session?.access_token) {
    createError.value = '관리자 계정으로 다시 로그인해 주세요.'
    return
  }
  if (!payload.title || !Number.isInteger(payload.channel_id) || payload.channel_id < 1
    || !Number.isInteger(payload.category_id) || payload.category_id < 1) {
    createError.value = '방송 제목, 채널, 카테고리를 모두 선택해 주세요.'
    return
  }

  isCreating.value = true
  createError.value = ''
  try {
    const created = await createBroadcast(payload, session.access_token)
    isCreateOpen.value = false
    await router.push(`/broadcasts/${encodeURIComponent(created.route_key)}`)
  } catch (cause) {
    createError.value = cause.message
  } finally {
    isCreating.value = false
  }
}
</script>

<template>
  <div class="admin-console">
    <AdminTopbar :active="isReplayPage ? 'replays' : 'live'" />

    <main class="admin-main">
      <AdminDashboard v-if="!isReplayPage" />
      <div class="admin-page-head">
        <div>
          <p class="admin-eyebrow">ENSHORA CONSOLE</p>
          <h1>{{ title }}</h1>
          <p class="admin-page-subtitle">
            {{ isReplayPage ? '라이브 송출이 끝난 방송 기록' : '실제 방송 API에서 불러온 운영 목록' }}
          </p>
        </div>
        <button
          v-if="!isReplayPage"
          class="admin-btn admin-btn--dark"
          type="button"
          @click="openCreateForm"
        >새 방송</button>
      </div>

      <p v-if="notice" class="admin-notice" role="status">
        <span>{{ notice }}</span><button type="button" aria-label="안내 닫기" @click="notice = ''">닫기</button>
      </p>

      <section class="admin-panel" :aria-label="title">
        <div class="admin-list-toolbar">
          <div v-if="!isReplayPage" class="admin-filters" role="group" aria-label="방송 상태">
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
            >{{ filter.name }} <span>{{ counts[filter.id] }}</span></button>
          </div>
          <p v-else class="admin-result-count">전체 {{ broadcasts.length }}개</p>
          <label class="admin-search">
            <span class="admin-search__icon" aria-hidden="true">⌕</span>
            <input
              v-model="query"
              type="search"
              :placeholder="isReplayPage ? '다시보기 제목 검색' : '방송 제목 검색'"
              :aria-label="isReplayPage ? '다시보기 제목 검색' : '방송 제목 검색'"
            />
          </label>
        </div>

        <div class="admin-table-wrap">
          <table class="admin-table">
            <thead>
              <tr v-if="isReplayPage">
                <th>다시보기</th><th>대표 상품</th><th>방송일</th><th><span class="sr-only">관리</span></th>
              </tr>
              <tr v-else>
                <th>상태</th><th>방송</th><th>대표 상품</th><th>시작 시각</th><th><span class="sr-only">관리</span></th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="isLoading"><td :colspan="isReplayPage ? 4 : 5" class="admin-table-state">방송 목록을 불러오는 중…</td></tr>
              <tr v-else-if="error"><td :colspan="isReplayPage ? 4 : 5" class="admin-table-state admin-table-state--error">
                {{ error }} <button class="admin-inline-action" type="button" @click="loadList">다시 시도</button>
              </td></tr>
              <tr v-else-if="!visibleBroadcasts.length"><td :colspan="isReplayPage ? 4 : 5" class="admin-table-state">
                {{ query ? '검색 결과가 없습니다.' : '표시할 방송이 없습니다.' }}
              </td></tr>
              <tr v-for="item in visibleBroadcasts" v-else :key="item.id">
                <td v-if="!isReplayPage">
                  <span class="admin-status" :class="`admin-status--${stateOf(item)}`">{{ statusLabel(stateOf(item)) }}</span>
                </td>
                <td class="admin-broadcast-cell">
                  <RouterLink :to="`/broadcasts/${encodeURIComponent(item.route_key)}`">{{ item.title }}</RouterLink>
                  <span>{{ item.channel?.name }}<template v-if="item.category"> · {{ item.category }}</template></span>
                </td>
                <td>{{ item.representative_product?.name || '없음' }}</td>
                <td>{{ dateLabel(isReplayPage ? item.ended_at || item.started_at : item.started_at) }}</td>
                <td class="admin-row-actions">
                  <RouterLink class="admin-btn admin-btn--small" :to="`/broadcasts/${encodeURIComponent(item.route_key)}`">관리</RouterLink>
                  <button class="admin-btn admin-btn--small" type="button" @click="unavailable('stats')">통계</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <footer class="admin-panel-foot">
          <span>표시 {{ visibleBroadcasts.length }}개</span>
          <span>방송 데이터: Live API</span>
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
            <span>채널</span>
            <select v-model.number="newChannelId" required :disabled="isLoadingOptions || isCreating">
              <option value="">채널 선택</option>
              <option v-for="channel in channels" :key="channel.id" :value="channel.id">{{ channel.name }}</option>
            </select>
          </label>
          <label>
            <span>카테고리</span>
            <select v-model.number="newCategoryId" required :disabled="isLoadingOptions || isCreating">
              <option value="">카테고리 선택</option>
              <option v-for="category in categories" :key="category.id" :value="category.id">{{ category.name }}</option>
            </select>
          </label>
          <p v-if="isLoadingOptions" class="admin-dialog-status" role="status">채널과 카테고리를 불러오는 중…</p>
          <p v-else-if="createError" class="admin-dialog-error" role="alert">{{ createError }}</p>
          <div class="admin-dialog-actions">
            <button class="admin-btn" type="button" :disabled="isCreating" @click="closeCreateForm">취소</button>
            <button class="admin-btn admin-btn--dark" type="submit" :disabled="isLoadingOptions || isCreating || !channels.length || !categories.length">
              {{ isCreating ? '만드는 중…' : '방송 만들기' }}
            </button>
          </div>
        </form>
      </section>
    </div>
  </div>
</template>

<style scoped>
.admin-console { min-height: 100vh; color: #17191d; background: #f4f5f7; }
.admin-main { width: min(1180px, calc(100% - 48px)); margin: 0 auto; padding: 34px 0 60px; }
.admin-page-head { display: flex; align-items: center; justify-content: space-between; gap: 20px; margin-bottom: 22px; }
.admin-eyebrow { margin-bottom: 6px; color: #9a9da5; font-size: 10px; font-weight: 800; letter-spacing: .13em; }
.admin-page-head h1 { font-size: clamp(25px, 3vw, 31px); line-height: 1.2; letter-spacing: -.055em; }
.admin-page-subtitle { margin-top: 8px; color: #828690; font-size: 13px; }
.admin-btn { min-height: 38px; display: inline-flex; align-items: center; justify-content: center; padding: 0 15px; border: 1px solid #dadce1; border-radius: 10px; background: #fff; color: #24262b; font-size: 13px; font-weight: 680; white-space: nowrap; transition: .16s ease; }
.admin-btn:hover { border-color: #b8bbc2; background: #fafafa; }
.admin-btn--dark { min-height: 42px; padding: 0 19px; border-color: #17191d; background: #17191d; color: #fff; }
.admin-btn--dark:hover { background: #33363c; }
.admin-btn--small { min-height: 34px; padding: 0 12px; }
.admin-panel { overflow: hidden; border: 1px solid #e5e6e9; border-radius: 15px; background: #fff; box-shadow: 0 4px 20px rgb(24 30 44 / 3%); }
.admin-list-toolbar { min-height: 78px; display: flex; align-items: center; justify-content: space-between; gap: 18px; padding: 16px 22px; }
.admin-filters { display: flex; flex-wrap: wrap; gap: 7px; }
.admin-filter { min-height: 38px; padding: 0 14px; border: 1px solid #e5e6e9; border-radius: 999px; background: #fff; color: #464a53; font-size: 13px; font-weight: 650; }
.admin-filter span { margin-left: 4px; color: #9a9da5; font-variant-numeric: tabular-nums; }
.admin-filter:hover { border-color: #c9cbd0; }
.admin-filter.is-selected { border-color: #17191d; background: #17191d; color: #fff; }
.admin-filter.is-selected span { color: #d8d9dc; }
.admin-result-count { font-size: 14px; font-weight: 700; }
.admin-search { width: min(270px, 34vw); min-height: 42px; display: flex; align-items: center; gap: 8px; padding: 0 12px; border: 1px solid #dfe1e5; border-radius: 10px; color: #9b9ea6; }
.admin-search:focus-within { border-color: #ad7e87; box-shadow: 0 0 0 3px rgb(219 49 82 / 8%); }
.admin-search__icon { font-size: 24px; line-height: 1; }
.admin-search input { width: 100%; min-width: 0; border: 0; outline: 0; background: transparent; color: #17191d; font-size: 13px; }
.admin-table-wrap { overflow-x: auto; padding: 0 22px; }
.admin-table { width: 100%; border-collapse: collapse; text-align: left; }
.admin-table th { height: 44px; border-bottom: 1px solid #e5e6e9; color: #848892; font-size: 12px; font-weight: 650; white-space: nowrap; }
.admin-table td { height: 78px; border-bottom: 1px solid #eeeef0; color: #30333a; font-size: 13px; }
.admin-table tbody tr:last-child td { border-bottom: 0; }
.admin-status { display: inline-flex; align-items: center; min-height: 27px; padding: 0 10px; border-radius: 8px; font-size: 11px; font-weight: 750; white-space: nowrap; }
.admin-status--live { color: #bd2949; background: #fff0f3; }
.admin-status--waiting { color: #3671b7; background: #eff6ff; }
.admin-status--ended { color: #6f737d; background: #f0f1f3; }
.admin-broadcast-cell a { display: block; width: fit-content; max-width: 300px; overflow: hidden; color: #202228; font-weight: 750; text-overflow: ellipsis; white-space: nowrap; }
.admin-broadcast-cell a:hover { text-decoration: underline; text-underline-offset: 3px; }
.admin-broadcast-cell span { display: block; margin-top: 6px; color: #92959d; font-size: 12px; }
.admin-row-actions { display: flex; justify-content: flex-end; gap: 7px; }
.admin-table-state { height: 160px !important; color: #7e828c !important; text-align: center; }
.admin-table-state--error { color: #b42c49 !important; }
.admin-inline-action { margin-left: 10px; color: #24262b; font-weight: 700; text-decoration: underline; text-underline-offset: 3px; }
.admin-panel-foot { display: flex; justify-content: space-between; gap: 12px; padding: 15px 22px; border-top: 1px solid #eeeef0; color: #91949c; font-size: 11px; }
.admin-notice { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin: -4px 0 16px; padding: 12px 15px; border: 1px solid #f0d8a7; border-radius: 10px; background: #fffaf0; color: #775c27; font-size: 13px; }
.admin-notice button { color: #775c27; font-size: 12px; font-weight: 700; text-decoration: underline; }
.admin-dialog-backdrop { position: fixed; inset: 0; z-index: 20; display: grid; place-items: center; padding: 20px; background: rgb(20 22 27 / 48%); }
.admin-dialog { width: min(460px, 100%); padding: 24px; border: 1px solid #e5e6e9; border-radius: 16px; background: #fff; box-shadow: 0 20px 70px rgb(0 0 0 / 18%); }
.admin-dialog-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; margin-bottom: 20px; }
.admin-dialog-heading h2 { font-size: 22px; letter-spacing: -.04em; }
.admin-dialog-close { width: 34px; height: 34px; border-radius: 8px; color: #747983; font-size: 24px; line-height: 1; }
.admin-dialog-form { display: grid; gap: 15px; }
.admin-dialog-form label { display: grid; gap: 7px; color: #565a64; font-size: 12px; font-weight: 700; }
.admin-dialog-form input, .admin-dialog-form select { width: 100%; min-height: 44px; padding: 0 12px; border: 1px solid #dfe1e5; border-radius: 9px; background: #fff; color: #17191d; font-size: 13px; }
.admin-dialog-form input:focus, .admin-dialog-form select:focus { outline: 0; border-color: #ad7e87; box-shadow: 0 0 0 3px rgb(219 49 82 / 8%); }
.admin-dialog-status, .admin-dialog-error { margin: 0; font-size: 12px; }
.admin-dialog-status { color: #747983; }
.admin-dialog-error { color: #b42c49; }
.admin-dialog-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 5px; }
.admin-dialog-actions button:disabled, .admin-dialog-close:disabled { cursor: wait; opacity: .6; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; }
@media (max-width: 760px) {
  .admin-main { width: calc(100% - 28px); padding-top: 25px; }
  .admin-list-toolbar { align-items: stretch; flex-direction: column; padding: 16px; }
  .admin-search { width: 100%; }
  .admin-table-wrap { padding: 0 14px; }
  .admin-table { min-width: 700px; }
  .admin-panel-foot { padding: 13px 15px; }
}
</style>
