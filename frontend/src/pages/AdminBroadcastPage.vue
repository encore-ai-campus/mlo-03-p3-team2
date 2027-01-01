<script setup>
import { formatDateTime } from '../features/admin/data/adminTime'
import { computed, ref, useTemplateRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AdminBroadcastStats from '../features/admin/components/AdminBroadcastStats.vue'
import AdminTopbar from '../features/admin/components/AdminTopbar.vue'
import BroadcastProductPicker from '../features/admin/components/BroadcastProductPicker.vue'
import {
  fetchBroadcastDetail, fetchBroadcastList, fetchRecentChat, removeBroadcast, saveNotice,
  setRepresentativeProduct, unlinkProduct,
} from '../features/admin/api/console.js'
import { readSession } from '../features/auth/data/session.js'
import { connectChat } from '../features/chat/api/chatSocket.js'
import { categoryName, loadCategories } from '../features/live/data/broadcastCatalog.js'
import LivePublisher from '../features/live/components/LivePublisher.vue'
import ProductThumb from '../features/live/components/ProductThumb.vue'
import LoadingSpinner from '../shared/components/LoadingSpinner.vue'
import { formatNumber } from '../shared/format.js'
import { queryText } from '../shared/query'
import { changeQuery } from '../shared/routeState'

const MAX_MESSAGES = 60
loadCategories()

const props = defineProps({ routeKey: { type: String, required: true } })
const router = useRouter()
const route = useRoute()
const detail = ref(null)
const messages = ref([])
const broadcasts = ref([])
const loading = ref(true)
const listLoading = ref(false)
const error = ref('')
const listError = ref('')
const panel = computed({
  get: () => queryText(route.query.panel) === 'stats' ? 'stats' : 'broadcast',
  set: (value) => changeQuery(router, { panel: value === 'stats' ? 'stats' : null }),
})
const notice = ref('')
const chatDraft = ref('')
const chatStatus = ref('')
const chatError = ref('')
const isNoticeSaving = ref(false)
const canEditProducts = computed(() => detail.value?.broadcast_type === 'live' && !detail.value.ended_at)
const isChangingProduct = ref(false)
const productError = ref('')
const chatList = useTemplateRef('chatList')
const status = computed(() => detail.value?.ended_at
  ? '종료'
  : detail.value?.started_at ? '송출 중' : '송출 전')

function dateLabel(value) {
  return value && !Number.isNaN(new Date(value).getTime()) ? formatDateTime(value) : '시간 정보 없음'
}

function broadcastStatus(item) {
  if (item.ended_at) return '종료'
  return item.started_at ? '송출 중' : '송출 전'
}

async function loadBroadcasts(signal) {
  const type = detail.value?.broadcast_type
  if (type !== 'live' && type !== 'replay') return
  listLoading.value = true
  listError.value = ''
  try {
    broadcasts.value = await fetchBroadcastList(type, signal)
  } catch (cause) {
    if (!signal?.aborted) listError.value = cause.message
  } finally {
    if (!signal?.aborted) listLoading.value = false
  }
}

// 재접속 때 다시 받은 이력과 실시간 메시지가 겹치면 id로 한 번만 남긴다.
function addMessages(items) {
  const byId = new Map([...messages.value, ...items].map((message) => [message.id, message]))
  messages.value = [...byId.values()].sort((a, b) => a.id - b.id).slice(-MAX_MESSAGES)
}

async function loadMessages(routeKey, signal) {
  try {
    const items = await fetchRecentChat(routeKey, signal)
    if (!signal.aborted) addMessages(items)
  } catch (cause) {
    if (!signal.aborted) chatError.value = cause.message
  }
}

function openChat(routeKey, signal) {
  const connection = connectChat(routeKey, {
    onStatus: (status) => { chatStatus.value = status },
    onReady: () => {
      chatStatus.value = '실시간'
      loadMessages(routeKey, signal)
    },
    onMessage: (message) => addMessages([message]),
    onNotice: (body) => { detail.value.notice_text = body },
  }, { isReadOnly: true })
  signal.addEventListener('abort', connection.close, { once: true })
}

// body가 null이면 공지를 내린다.
async function changeNotice(body) {
  const { routeKey } = props
  const previous = detail.value.notice_text
  isNoticeSaving.value = true
  chatError.value = ''
  try {
    await saveNotice(routeKey, body, readSession()?.access_token)
    if (routeKey !== props.routeKey) return
    detail.value.notice_text = body
    if (body) chatDraft.value = ''
    else if (!chatDraft.value.trim()) chatDraft.value = previous
  } catch (cause) {
    if (routeKey === props.routeKey) chatError.value = cause.message
  } finally {
    isNoticeSaving.value = false
  }
}

watch(() => messages.value.at(-1)?.id, () => {
  if (chatList.value) chatList.value.scrollTop = chatList.value.scrollHeight
}, { flush: 'post' })

watch(() => props.routeKey, async (routeKey, _, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  loading.value = true
  error.value = ''
  listError.value = ''
  notice.value = ''
  productError.value = ''
  listLoading.value = false
  chatDraft.value = ''
  chatError.value = ''
  detail.value = null
  broadcasts.value = []
  messages.value = []
  try {
    const broadcast = await fetchBroadcastDetail(routeKey, controller.signal)
    if (controller.signal.aborted) return
    detail.value = broadcast
  } catch (cause) {
    if (!controller.signal.aborted) error.value = cause.message
  } finally {
    if (!controller.signal.aborted) loading.value = false
  }
  const broadcastType = detail.value?.broadcast_type
  if (controller.signal.aborted || (broadcastType !== 'live' && broadcastType !== 'replay')) return
  if (broadcastType === 'live') openChat(routeKey, controller.signal)
  loadBroadcasts(controller.signal)
}, { immediate: true })

function refreshBroadcasts() {
  loadBroadcasts()
}

function returnToList(path) {
  const back = window.history.state?.back
  if (back && router.resolve(back).path === path) router.back()
  else router.push(path)
}

async function remove() {
  if (!window.confirm(`'${detail.value.title}' 방송을 제거할까요?\n제거한 방송은 되돌릴 수 없습니다.`)) return
  try {
    await removeBroadcast(props.routeKey, readSession()?.access_token)
    router.replace('/')
  } catch (cause) {
    notice.value = cause.message
  }
}

async function changeProduct(product, action) {
  if (action === unlinkProduct && !window.confirm(`'${product.name}' 상품을 방송에서 뺄까요?`)) return
  const routeKey = props.routeKey
  isChangingProduct.value = true
  productError.value = ''
  try {
    await action(routeKey, product.id, readSession()?.access_token)
    if (routeKey === props.routeKey) await refreshDetail()
  } catch (cause) {
    if (routeKey === props.routeKey) productError.value = cause.message
  } finally {
    isChangingProduct.value = false
  }
}

async function refreshDetail() {
  const routeKey = props.routeKey
  try {
    const broadcast = await fetchBroadcastDetail(routeKey)
    if (routeKey === props.routeKey) {
      detail.value = broadcast
      if (broadcast.broadcast_type === 'live' || broadcast.broadcast_type === 'replay') refreshBroadcasts()
    }
  } catch {
    if (routeKey === props.routeKey) notice.value = '방송 상태를 새로고침하지 못했습니다.'
  }
}
</script>

<template>
  <div class="admin-console">
    <AdminTopbar :active="detail?.broadcast_type === 'replay' ? 'replays' : 'live'" />
    <main class="admin-detail-main" :class="{ 'admin-detail-main--live': !detail || detail.broadcast_type === 'live' }">
      <button class="admin-back" type="button" @click="returnToList(detail?.broadcast_type === 'replay' ? '/replays' : '/')">
        {{ detail?.broadcast_type === 'replay' ? '← 다시보기 목록으로' : '← 방송 목록으로' }}
      </button>
      <template v-if="loading">
        <span class="loading-status" role="status">방송 정보를 불러오는 중</span>
        <div class="admin-loading-heading" aria-hidden="true">
          <span class="skeleton-line skeleton-line--title" /><span class="skeleton-line skeleton-line--sub" />
        </div>
        <div class="admin-detail-grid admin-detail-grid--live" aria-hidden="true">
          <div v-for="n in 3" :key="n" class="admin-card admin-loading-card skeleton-box"><LoadingSpinner /></div>
        </div>
      </template>
      <section v-else-if="error" class="admin-detail-state admin-detail-state--error">
        <h1>방송 정보를 표시할 수 없습니다.</h1><p>{{ error }}</p>
        <button class="admin-detail-button" type="button" @click="returnToList('/')">방송 목록으로</button>
      </section>
      <template v-else-if="detail">
        <div class="admin-detail-heading">
          <div>
            <div class="admin-detail-title-line">
              <h1>{{ detail.title }}</h1>
              <span class="admin-status" :class="`admin-status--${status === '송출 중' ? 'live' : status === '종료' ? 'ended' : 'waiting'}`">{{ status }}</span>
            </div>
            <p><template v-if="detail.category">{{ categoryName(detail.category) }} · </template>{{ dateLabel(detail.started_at) }} 시작</p>
          </div>
          <button v-if="detail.broadcast_type === 'live' && status === '송출 전'" class="admin-detail-button admin-detail-button--danger" type="button" @click="remove">방송 제거</button>
        </div>

        <p v-if="notice" class="admin-detail-notice" role="status">{{ notice }}</p>

        <div class="admin-detail-tabs" role="tablist" aria-label="방송 상세">
          <button type="button" role="tab" :aria-selected="panel === 'broadcast'" :class="{ 'is-active': panel === 'broadcast' }" @click="panel = 'broadcast'">방송 화면</button>
          <button type="button" role="tab" :aria-selected="panel === 'stats'" :class="{ 'is-active': panel === 'stats' }" @click="panel = 'stats'">방송 통계</button>
        </div>

        <section v-show="panel === 'broadcast'" class="admin-detail-grid" :class="{ 'admin-detail-grid--live': detail.broadcast_type === 'live', 'admin-detail-grid--replay': detail.broadcast_type === 'replay' }">
          <aside v-if="detail.broadcast_type === 'live' || detail.broadcast_type === 'replay'" class="admin-card admin-broadcasts-card">
            <div class="admin-card-heading">
              <div>
                <p class="admin-card-kicker">{{ detail.broadcast_type === 'replay' ? 'REPLAY LIBRARY' : 'BROADCASTS' }}</p>
                <h2>{{ detail.broadcast_type === 'replay' ? '다시보기 목록' : '방송 목록' }} <span>{{ broadcasts.length }}</span></h2>
              </div>
              <button class="admin-list-refresh" type="button" :disabled="listLoading" @click="refreshBroadcasts">새로고침</button>
            </div>
            <div v-if="listLoading" class="admin-broadcast-list">
              <span class="loading-status" role="status">목록을 불러오는 중</span>
              <div v-for="n in 5" :key="n" class="admin-broadcast-link" aria-hidden="true">
                <span class="skeleton-line">&nbsp;</span><strong class="skeleton-line">&nbsp;</strong><small class="skeleton-line">&nbsp;</small>
              </div>
            </div>
            <p v-else-if="listError" class="admin-list-state admin-list-state--error" role="status">
              {{ listError }} <button type="button" @click="refreshBroadcasts">다시 시도</button>
            </p>
            <nav v-else-if="broadcasts.length" class="admin-broadcast-list" :aria-label="detail.broadcast_type === 'replay' ? '다시보기 목록' : '방송 목록'">
              <RouterLink
                v-for="broadcast in broadcasts"
                :key="broadcast.id"
                class="admin-broadcast-link"
                :class="{ 'is-selected': broadcast.route_key === detail.route_key }"
                :aria-current="broadcast.route_key === detail.route_key ? 'page' : undefined"
                :to="`/broadcasts/${encodeURIComponent(broadcast.route_key)}`"
              >
                <span class="admin-broadcast-link__status" :class="`admin-broadcast-link__status--${broadcastStatus(broadcast) === '송출 중' ? 'live' : broadcastStatus(broadcast) === '종료' ? 'ended' : 'waiting'}`">{{ broadcastStatus(broadcast) }}</span>
                <strong>{{ broadcast.title }}</strong>
                <small v-if="broadcast.category">{{ categoryName(broadcast.category) }}</small>
              </RouterLink>
            </nav>
            <p v-else class="admin-list-state">표시할 {{ detail.broadcast_type === 'replay' ? '다시보기가' : '방송이' }} 없습니다.</p>
          </aside>

          <div class="admin-live-layout" :class="{ 'admin-live-layout--live': detail.broadcast_type === 'live', 'admin-live-layout--replay': detail.broadcast_type === 'replay' }">
            <section class="admin-card admin-preview-card">
              <div class="admin-card-heading"><div><p class="admin-card-kicker">{{ detail.broadcast_type === 'replay' ? 'REPLAY VIDEO' : 'LIVE PREVIEW' }}</p><h2>{{ detail.broadcast_type === 'replay' ? '다시보기 영상' : '영상 미리보기' }}</h2></div><span class="admin-source-tag">{{ detail.broadcast_type === 'live' && !detail.ended_at ? '라이브 송출' : detail.video_url ? (detail.broadcast_type === 'replay' ? '다시보기' : '방송 영상') : '영상 없음' }}</span></div>
              <LivePublisher
                v-if="detail.broadcast_type === 'live' && !detail.ended_at"
                :key="detail.route_key"
                :route-key="detail.route_key"
                :started-at="detail.started_at"
                :ended-at="detail.ended_at"
                :is-recording-enabled="detail.is_recording_enabled"
                @change="refreshDetail"
              />
              <video v-else-if="detail.video_url" :key="detail.route_key" class="admin-video" :class="{ 'admin-video--portrait': detail.broadcast_type === 'live' || detail.broadcast_type === 'replay' }" :src="detail.video_url" :poster="detail.thumbnail_url || undefined" controls playsinline preload="metadata" />
              <div v-else-if="detail.broadcast_type === 'live' && detail.ended_at" class="admin-video-empty admin-video-empty--portrait"><span>✓</span><strong>방송이 종료되었습니다.</strong><p>종료한 방송은 다시 송출할 수 없습니다. 새 방송을 만들어 주세요.</p></div>
              <div v-else class="admin-video-empty" :class="{ 'admin-video-empty--portrait': detail.broadcast_type === 'replay' }"><span>▶</span><strong>{{ detail.broadcast_type === 'replay' ? '다시보기 영상이 없습니다.' : '등록된 영상이 없습니다.' }}</strong><p>방송의 video_url이 등록되면 여기에서 재생할 수 있습니다.</p></div>
              <p v-if="detail.broadcast_type === 'live' && !detail.ended_at" class="admin-preview-note">송출과 시청은 같은 네트워크에서만 지원됩니다.</p>
              <p v-if="!detail.is_recording_enabled" class="admin-preview-note">녹화 안 함 · 다시보기가 저장되지 않습니다.</p>
              <div class="admin-preview-foot"><span>조회수 {{ detail.view_count.toLocaleString('ko-KR') }}회</span><span>{{ dateLabel(detail.started_at) }} 시작</span></div>
            </section>

            <section v-if="detail.broadcast_type === 'live'" class="admin-card admin-chat-card">
              <div class="admin-card-heading"><div><p class="admin-card-kicker">LIVE CHAT</p><h2>채팅</h2></div><span class="admin-source-tag" role="status">{{ chatStatus }}</span></div>
              <article v-if="detail.notice_text" class="admin-chat-notice" aria-label="현재 공지">
                <div><span>현재 공지</span><button type="button" :disabled="isNoticeSaving" @click="changeNotice(null)">내리기</button></div>
                <p>{{ detail.notice_text }}</p>
              </article>
              <div v-if="messages.length" ref="chatList" class="admin-chat-list" aria-label="최근 채팅 메시지">
                <article v-for="message in messages" :key="message.id" class="admin-chat-message">
                  <div><strong>{{ message.login_id }}</strong><time>{{ dateLabel(message.sent_at) }}</time></div>
                  <p>{{ message.body }}</p>
                </article>
              </div>
              <p v-else class="admin-empty-chat">최근 채팅이 없습니다.</p>
              <form class="admin-chat-composer" @submit.prevent="changeNotice(chatDraft.trim())">
                <label for="admin-chat-draft">방송 공지 작성</label>
                <textarea
                  id="admin-chat-draft"
                  v-model="chatDraft"
                  maxlength="60"
                  rows="3"
                  :placeholder="detail.ended_at ? '종료된 방송에는 공지를 보낼 수 없습니다' : '공지 내용을 입력해 보세요'"
                  :disabled="isNoticeSaving || Boolean(detail.ended_at)"
                />
                <div class="admin-chat-compose-actions">
                  <span>{{ chatDraft.length }}/60</span>
                  <button type="submit" :disabled="isNoticeSaving || Boolean(detail.ended_at) || !chatDraft.trim()">공지 전송</button>
                </div>
                <p v-if="chatError" class="admin-chat-error" role="alert">{{ chatError }}</p>
              </form>
            </section>
          </div>

          <aside class="admin-card admin-products-card" :class="{ 'admin-products-card--live': detail.broadcast_type === 'live', 'admin-products-card--replay': detail.broadcast_type === 'replay' }">
            <div class="admin-card-heading"><div><p class="admin-card-kicker">CATALOG</p><h2>방송 상품 <span>{{ detail.products.length }}</span></h2></div></div>
            <p class="admin-product-hint">대표 상품은 목록의 첫 번째 상품입니다.</p>
            <p v-if="productError" class="admin-chat-error" role="alert">{{ productError }}</p>
            <div v-if="detail.products.length" class="admin-product-list">
              <article v-for="(product, index) in detail.products" :key="product.id" class="admin-product-row">
                <div class="admin-product-thumb"><span v-if="index === 0" class="admin-product-badge">대표</span><ProductThumb :product="product" :size="144" :alt="`${product.name} 이미지`"><span>상품</span></ProductThumb></div>
                <div class="admin-product-copy"><strong>{{ product.name }}</strong><b>{{ formatNumber(product.sale_price) }}원</b><span>재고 {{ product.stock_qty.toLocaleString('ko-KR') }}개</span></div>
                <div v-if="canEditProducts" class="admin-product-actions">
                  <button
                    v-if="index > 0" type="button" class="admin-detail-button"
                    :disabled="isChangingProduct" :aria-label="`${product.name} 대표로 지정`"
                    @click="changeProduct(product, setRepresentativeProduct)"
                  >대표로 지정</button>
                  <button
                    type="button" class="admin-detail-button admin-detail-button--danger"
                    :disabled="isChangingProduct" :aria-label="`${product.name} 빼기`"
                    @click="changeProduct(product, unlinkProduct)"
                  >빼기</button>
                </div>
              </article>
            </div>
            <p v-else class="admin-products-empty">연결된 상품이 없습니다.</p>
            <BroadcastProductPicker
              v-if="canEditProducts"
              :key="routeKey"
              :route-key="routeKey"
              :products="detail.products"
              @added="refreshDetail"
            />
          </aside>
        </section>

        <section v-if="panel === 'stats'" class="admin-card admin-stats">
          <AdminBroadcastStats
            :detail="detail"
            :start-date="typeof route.query.start_date === 'string' ? route.query.start_date : undefined"
            :end-date="typeof route.query.end_date === 'string' ? route.query.end_date : undefined"
            @ended="refreshDetail"
          />
          <RouterLink class="admin-detail-button admin-stats-link" to="/analytics">대시보드로 이동</RouterLink>
        </section>
      </template>
    </main>
  </div>
</template>

<style scoped>
.admin-loading-heading { max-width: 420px; min-height: 148px; padding-top: 16px; }
.admin-loading-card { position: relative; min-height: 480px; }
.admin-console { min-height: 100vh; background: var(--admin-bg); color: var(--text); }
.admin-detail-main { width: min(1180px, calc(100% - 48px)); margin: 0 auto; padding: 32px 0 56px; }
.admin-detail-main--live { width: min(1360px, calc(100% - 48px)); }
.admin-back { margin-bottom: 20px; color: var(--text-muted); font-size: 13px; font-weight: 650; }
.admin-back:hover { color: var(--text); }
.admin-detail-heading { display: flex; justify-content: space-between; align-items: center; gap: 20px; margin-bottom: 24px; }
.admin-detail-title-line { display: flex; align-items: center; gap: 12px; }
.admin-detail-title-line h1 { font-size: clamp(23px, 3vw, 30px); letter-spacing: -.05em; }
.admin-detail-heading p { margin-top: 8px; color: var(--text-muted); font-size: 13px; }
.admin-status { display: inline-flex; align-items: center; min-height: 27px; padding: 0 12px; border-radius: 8px; font-size: 12px; font-weight: 750; white-space: nowrap; }
.admin-status--live { color: var(--brand-strong); background: var(--brand-tint); }
.admin-status--waiting { color: var(--info); background: var(--info-bg); }
.admin-status--ended { color: var(--neutral); background: var(--neutral-bg); }
.admin-detail-button { min-height: 38px; display: inline-flex; align-items: center; justify-content: center; padding: 0 16px; border: 1px solid var(--line-strong); border-radius: 9px; background: #fff; color: var(--text-2); font-size: 12px; font-weight: 680; }
.admin-detail-button:hover:not(:disabled) { border-color: var(--line-strong); background: var(--bg-soft); }
.admin-detail-button--danger { border-color: var(--danger); color: var(--danger); }
.admin-detail-button--danger:hover:not(:disabled) { border-color: var(--danger); background: var(--danger-bg); }
.admin-detail-button:disabled { color: var(--text-muted); background: var(--bg-soft); cursor: not-allowed; }
.admin-detail-button:focus-visible { outline: 0; border-color: var(--brand-strong); box-shadow: 0 0 0 3px color-mix(in srgb, var(--brand-strong) 24%, transparent); }
.admin-detail-tabs { display: flex; gap: 4px; margin-bottom: 16px; border-bottom: 1px solid var(--line); }
.admin-detail-tabs button { position: relative; min-height: 45px; padding: 0 16px; color: var(--text-muted); font-size: 13px; font-weight: 680; }
.admin-detail-tabs button.is-active { color: var(--brand-strong); }
.admin-detail-tabs button.is-active::after { position: absolute; right: 10px; bottom: -1px; left: 10px; height: 2px; background: var(--brand-strong); content: ''; }
.admin-detail-grid { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(300px, .8fr); align-items: start; gap: 16px; }
.admin-detail-grid--live { grid-template-columns: minmax(260px, 320px) minmax(380px, 440px) minmax(260px, 320px); justify-content: center; }
.admin-detail-grid--replay { grid-template-columns: minmax(205px, 260px) minmax(0, 1fr); }
.admin-live-layout { min-width: 0; display: grid; grid-template-columns: minmax(0, 1fr); align-items: start; gap: 16px; }
.admin-live-layout--live, .admin-live-layout--replay { display: contents; }
.admin-card { overflow: hidden; border: 1px solid var(--line); border-radius: 14px; background: #fff; }
.admin-preview-card, .admin-chat-card, .admin-products-card, .admin-broadcasts-card { min-width: 0; padding: 20px; }
.admin-products-card--live, .admin-products-card--replay { grid-column: 2 / -1; }
.admin-products-card--live { grid-column: 1 / -1; }
.admin-card-heading { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 16px; margin-bottom: 16px; }
.admin-card-kicker { margin-bottom: 4px; color: var(--text-muted); font-size: 12px; font-weight: 800; letter-spacing: .12em; }
.admin-card-heading h2 { font-size: 17px; letter-spacing: -.03em; }
.admin-card-heading h2 span { color: var(--text-muted); font-size: 13px; }
.admin-source-tag { padding: 8px 8px; border-radius: 999px; background: var(--bg-soft); color: var(--text-muted); font-size: 12px; font-weight: 700; white-space: nowrap; }
.admin-list-refresh { flex: 0 0 auto; color: var(--text-muted); font-size: 12px; font-weight: 700; text-decoration: underline; text-underline-offset: 3px; }
.admin-list-refresh:disabled { color: var(--text-muted); background: var(--bg-soft); cursor: not-allowed; }
.admin-broadcast-list { max-height: min(650px, 72dvh); overflow: auto; }
.admin-broadcast-link { display: grid; gap: 8px; padding: 12px 20px; border-top: 1px solid var(--line); border-radius: 8px; color: var(--text-2); text-decoration: none; }
.admin-broadcast-link:hover { background: var(--bg-soft); }
.admin-broadcast-link.is-selected { background: var(--brand-tint); box-shadow: inset 3px 0 var(--brand-strong); }
.admin-broadcast-link strong { overflow: hidden; font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }
.admin-broadcast-link small { overflow: hidden; color: var(--text-muted); font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }
.admin-broadcast-link__status { width: fit-content; padding: 4px 8px; border-radius: 999px; font-size: 12px; font-weight: 750; }
.admin-broadcast-link__status--live { background: var(--brand-tint); color: var(--brand-strong); }
.admin-broadcast-link__status--waiting { background: var(--info-bg); color: var(--info); }
.admin-broadcast-link__status--ended { background: var(--neutral-bg); color: var(--neutral); }
.admin-list-state { padding: 24px 4px; color: var(--text-muted); font-size: 12px; line-height: 1.6; text-align: center; }
.admin-list-state--error { border: 1px solid color-mix(in srgb, var(--danger) 25%, transparent); background: var(--danger-bg); color: var(--danger); }
.admin-list-state button { display: block; margin: 8px auto 0; color: var(--text-2); font-weight: 700; text-decoration: underline; }
.admin-video { display: block; width: 100%; max-height: 500px; aspect-ratio: 16 / 9; border-radius: 10px; background: var(--player-bg); object-fit: contain; }
.admin-video-empty { aspect-ratio: 16 / 9; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; border-radius: 10px; background: var(--player-bg); color: rgb(255 255 255 / 70%); text-align: center; }
.admin-video--portrait, .admin-video-empty--portrait { width: min(100%, 360px, calc((100dvh - 48px) * 9 / 16)); aspect-ratio: 9 / 16; margin-inline: auto; }
.admin-video--portrait { max-height: none; object-fit: cover; }
.admin-video-empty span { display: grid; width: 46px; height: 46px; place-items: center; border: 1px solid var(--line-strong); border-radius: 50%; color: rgb(255 255 255 / 70%); }
.admin-video-empty strong { font-size: 14px; }
.admin-video-empty p { max-width: 330px; color: rgb(255 255 255 / 70%); font-size: 12px; }
.admin-preview-note { margin-top: 12px; color: var(--text-muted); font-size: 12px; line-height: 1.5; }
.admin-preview-foot { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 12px; padding-top: 16px; color: var(--text-muted); font-size: 12px; }
.admin-chat-notice { display: grid; gap: 4px; margin-bottom: 12px; padding: 12px 16px; border: 1px solid color-mix(in srgb, var(--warning) 25%, transparent); border-radius: 10px; background: var(--warning-bg); color: var(--warning); }
.admin-chat-notice > div { display: flex; align-items: center; justify-content: space-between; }
.admin-chat-notice button { color: var(--warning); font-size: 12px; font-weight: 700; text-decoration: underline; text-underline-offset: 3px; }
.admin-chat-notice button:disabled { color: var(--text-muted); background: var(--bg-soft); cursor: not-allowed; }
.admin-chat-notice span { color: var(--warning); font-size: 12px; font-weight: 800; letter-spacing: .06em; }
.admin-chat-notice p { font-size: 13px; font-weight: 700; line-height: 1.5; overflow-wrap: anywhere; }
.admin-chat-list { max-height: min(520px, 65dvh); overflow: auto; }
.admin-chat-message { padding: 12px 0; border-top: 1px solid var(--line); }
.admin-chat-message > div { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.admin-chat-message strong { color: var(--text-2); font-size: 12px; }
.admin-chat-message time { color: var(--text-muted); font-size: 12px; }
.admin-chat-message p { margin-top: 8px; color: var(--text-2); font-size: 13px; }
.admin-chat-composer { margin-top: 16px; padding-top: 16px; border-top: 1px solid var(--line); }
.admin-chat-composer > label { display: block; margin-bottom: 8px; color: var(--text-2); font-size: 12px; font-weight: 750; }
.admin-chat-composer textarea { width: 100%; min-height: 72px; resize: vertical; padding: 12px 12px; border: 1px solid var(--line-strong); border-radius: 9px; outline: 0; color: var(--text-2); font: inherit; font-size: 12px; line-height: 1.5; }
.admin-chat-composer textarea:focus { border-color: var(--brand-strong); box-shadow: 0 0 0 3px color-mix(in srgb, var(--brand-strong) 24%, transparent); }
.admin-chat-compose-actions { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-top: 8px; }
.admin-chat-compose-actions span { color: var(--text-muted); font-size: 12px; }
.admin-chat-compose-actions button { min-height: 32px; padding: 0 12px; border-radius: 8px; background: var(--brand-strong); color: #fff; font-size: 12px; font-weight: 700; }
.admin-chat-compose-actions button:disabled { background: var(--bg-soft); color: var(--text-muted); cursor: not-allowed; }
.admin-chat-error { margin-top: 8px; padding: 8px 12px; border: 1px solid color-mix(in srgb, var(--danger) 25%, transparent); border-radius: 8px; background: var(--danger-bg); color: var(--danger); font-size: 12px; }
.admin-empty-chat, .admin-products-empty { padding: 32px 0; color: var(--text-muted); font-size: 12px; text-align: center; }
.admin-product-hint { margin-top: -7px; margin-bottom: 12px; color: var(--text-muted); font-size: 12px; }
.admin-product-list { border-top: 1px solid var(--line); }
.admin-product-row { display: flex; align-items: center; gap: 12px; padding: 16px 0; border-bottom: 1px solid var(--line); }
.admin-product-thumb { position: relative; width: 66px; height: 66px; flex: 0 0 auto; overflow: hidden; display: grid; place-items: center; border-radius: 10px; background: var(--bg-soft); color: var(--text-muted); font-size: 12px; }
.admin-product-thumb :deep(.pimg) { width: 100%; height: 100%; object-fit: cover; }
.admin-product-badge { position: absolute; z-index: 1; top: 5px; left: 5px; padding: 3px 4px; border-radius: 4px; background: var(--text); color: #fff; font-size: 12px; }
.admin-product-copy { min-width: 0; display: grid; gap: 4px; }
.admin-product-copy > strong { overflow: hidden; color: var(--text-2); font-size: 12px; font-weight: 700; text-overflow: ellipsis; white-space: nowrap; }
.admin-product-copy b { font-size: 13px; }
.admin-product-copy span { color: var(--text-muted); font-size: 12px; }
.admin-product-actions { display: flex; flex: none; gap: 8px; margin-left: auto; }
.admin-stats { padding: clamp(16px, 3vw, 24px); min-width: 0; }
.admin-stats-link { margin-top: 16px; }
.admin-detail-state { margin: 48px auto; padding: 20px; border: 1px solid var(--line); border-radius: 14px; background: #fff; color: var(--text-muted); text-align: center; }
.admin-detail-state h1 { color: var(--text); font-size: 20px; }
.admin-detail-state p { margin: 12px 0 20px; }
.admin-detail-state--error { border-color: color-mix(in srgb, var(--danger) 25%, transparent); background: var(--danger-bg); color: var(--danger); }
.admin-detail-notice { margin: 0 0 16px; padding: 12px 16px; border: 1px solid color-mix(in srgb, var(--warning) 25%, transparent); border-radius: 9px; background: var(--warning-bg); color: var(--warning); font-size: 12px; }
@media (max-width: 850px) { .admin-detail-grid:not(.admin-detail-grid--live) { grid-template-columns: 1fr; } }
@media (max-width: 980px) {
  .admin-detail-grid--live { grid-template-columns: minmax(280px, 360px) minmax(0, 1fr); }
  .admin-detail-grid--replay { grid-template-columns: minmax(280px, 360px) minmax(0, 1fr); }
  .admin-broadcasts-card, .admin-products-card--live, .admin-products-card--replay { grid-column: 1 / -1; }
  .admin-broadcast-list { display: flex; gap: 8px; max-height: none; overflow-x: auto; }
  .admin-broadcast-link { min-width: 190px; flex: 0 0 min(240px, 65vw); border: 1px solid var(--line); }
}
@media (max-width: 700px) {
  .admin-detail-grid--live, .admin-detail-grid--replay { grid-template-columns: minmax(0, 1fr); }
  .admin-live-layout--live, .admin-live-layout--replay { display: contents; }
}
@media (max-width: 1040px) {
  .admin-detail-grid--live { grid-template-columns: minmax(0, 1fr); }
  .admin-detail-grid--live .admin-broadcasts-card,
  .admin-detail-grid--live .admin-products-card--live { grid-column: 1 / -1; }
  .admin-detail-grid--live .admin-broadcast-list { display: flex; gap: 8px; max-height: none; overflow-x: auto; }
  .admin-detail-grid--live .admin-broadcast-link { min-width: 190px; flex: 0 0 min(240px, 65vw); border: 1px solid var(--line); }
  .admin-detail-grid--live .admin-chat-card { width: min(100%, 480px); justify-self: end; }
}
@media (max-width: 600px) {
  .admin-product-row { flex-wrap: wrap; }
  .admin-product-copy { flex: 1; }
  .admin-product-actions { flex-basis: 100%; justify-content: flex-end; flex-wrap: wrap; }
  .admin-detail-main { width: calc(100% - 28px); padding-top: 32px; }
  .admin-detail-main--live { width: calc(100% - 28px); }
  .admin-detail-grid--live .admin-chat-card { width: 100%; }
  .admin-detail-heading { align-items: flex-start; flex-direction: column; }
}
</style>
