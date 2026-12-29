<script setup>
import { computed, ref, useTemplateRef, watch } from 'vue'
import { useRouter } from 'vue-router'
import AdminTopbar from '../features/admin/components/AdminTopbar.vue'
import { fetchBroadcastDetail, fetchBroadcastList, fetchRecentChat, saveNotice } from '../features/admin/api/console.js'
import { readSession } from '../features/auth/data/session.js'
import { connectChat } from '../features/chat/api/chatSocket.js'
import LivePublisher from '../features/live/components/LivePublisher.vue'
import ProductThumb from '../features/live/components/ProductThumb.vue'
import { formatNumber } from '../shared/format.js'

const MAX_MESSAGES = 60

const props = defineProps({ routeKey: { type: String, required: true } })
const router = useRouter()
const detail = ref(null)
const messages = ref([])
const broadcasts = ref([])
const loading = ref(true)
const listLoading = ref(false)
const error = ref('')
const listError = ref('')
const panel = ref('broadcast')
const notice = ref('')
const chatDraft = ref('')
const chatStatus = ref('')
const chatError = ref('')
const isNoticeSaving = ref(false)
const chatList = useTemplateRef('chatList')
const status = computed(() => detail.value?.ended_at
  ? '종료'
  : detail.value?.started_at ? '송출 중' : '송출 전')

function dateLabel(value) {
  if (!value) return '시간 정보 없음'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '시간 정보 없음' : new Intl.DateTimeFormat('ko-KR', {
    month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false,
  }).format(date)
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
  listLoading.value = false
  panel.value = 'broadcast'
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

function showStats() {
  panel.value = 'stats'
  notice.value = '방송 통계 API가 아직 없어 통계를 표시할 수 없습니다.'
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
    <main class="admin-detail-main" :class="{ 'admin-detail-main--live': detail?.broadcast_type === 'live' }">
      <button class="admin-back" type="button" @click="router.push(detail?.broadcast_type === 'replay' ? '/replays' : '/')">
        {{ detail?.broadcast_type === 'replay' ? '← 다시보기 목록으로' : '← 방송 목록으로' }}
      </button>
      <p v-if="loading" class="admin-detail-state">방송 정보를 불러오는 중…</p>
      <section v-else-if="error" class="admin-detail-state admin-detail-state--error">
        <h1>방송 정보를 표시할 수 없습니다.</h1><p>{{ error }}</p>
        <button class="admin-detail-button" type="button" @click="router.push('/')">방송 목록으로</button>
      </section>
      <template v-else-if="detail">
        <div class="admin-detail-heading">
          <div>
            <div class="admin-detail-title-line">
              <h1>{{ detail.title }}</h1>
              <span class="admin-status" :class="`admin-status--${status === '송출 중' ? 'live' : status === '종료' ? 'ended' : 'waiting'}`">{{ status }}</span>
            </div>
            <p>{{ detail.channel?.name }}<template v-if="detail.category"> · {{ detail.category }}</template> · {{ dateLabel(detail.started_at) }} 시작</p>
          </div>
        </div>

        <p v-if="notice" class="admin-detail-notice" role="status">{{ notice }}</p>

        <div class="admin-detail-tabs" role="tablist" aria-label="방송 상세">
          <button type="button" role="tab" :aria-selected="panel === 'broadcast'" :class="{ 'is-active': panel === 'broadcast' }" @click="panel = 'broadcast'">방송 화면</button>
          <button type="button" role="tab" :aria-selected="panel === 'stats'" :class="{ 'is-active': panel === 'stats' }" @click="showStats">방송 통계</button>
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
            <p v-if="listLoading" class="admin-list-state">{{ detail.broadcast_type === 'replay' ? '다시보기 목록' : '방송 목록' }}을 불러오는 중…</p>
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
                <small>{{ broadcast.channel?.name }}<template v-if="broadcast.category"> · {{ broadcast.category }}</template></small>
              </RouterLink>
            </nav>
            <p v-else class="admin-list-state">표시할 {{ detail.broadcast_type === 'replay' ? '다시보기가' : '방송이' }} 없습니다.</p>
          </aside>

          <div class="admin-live-layout" :class="{ 'admin-live-layout--live': detail.broadcast_type === 'live', 'admin-live-layout--replay': detail.broadcast_type === 'replay' }">
            <section class="admin-card admin-preview-card">
              <div class="admin-card-heading"><div><p class="admin-card-kicker">{{ detail.broadcast_type === 'replay' ? 'REPLAY VIDEO' : 'LIVE PREVIEW' }}</p><h2>{{ detail.broadcast_type === 'replay' ? '다시보기 영상' : '영상 미리보기' }}</h2></div><span class="admin-source-tag">{{ detail.broadcast_type === 'live' && !detail.ended_at ? '라이브 송출' : detail.video_url ? (detail.broadcast_type === 'replay' ? '다시보기' : 'API 영상') : '영상 없음' }}</span></div>
              <LivePublisher
                v-if="detail.broadcast_type === 'live' && !detail.ended_at"
                :key="detail.route_key"
                :route-key="detail.route_key"
                :started-at="detail.started_at"
                :ended-at="detail.ended_at"
                @change="refreshDetail"
              />
              <video v-else-if="detail.video_url" :key="detail.route_key" class="admin-video" :class="{ 'admin-video--portrait': detail.broadcast_type === 'live' || detail.broadcast_type === 'replay' }" :src="detail.video_url" :poster="detail.thumbnail_url || undefined" controls playsinline preload="metadata" />
              <div v-else-if="detail.broadcast_type === 'live' && detail.ended_at" class="admin-video-empty admin-video-empty--portrait"><span>✓</span><strong>방송이 종료되었습니다.</strong><p>종료한 방송은 다시 송출할 수 없습니다. 새 방송을 만들어 주세요.</p></div>
              <div v-else class="admin-video-empty" :class="{ 'admin-video-empty--portrait': detail.broadcast_type === 'replay' }"><span>▶</span><strong>{{ detail.broadcast_type === 'replay' ? '다시보기 영상이 없습니다.' : '등록된 영상이 없습니다.' }}</strong><p>방송의 video_url이 등록되면 여기에서 재생할 수 있습니다.</p></div>
              <p v-if="detail.broadcast_type === 'live' && !detail.ended_at" class="admin-preview-note">송출과 시청은 같은 네트워크에서만 지원됩니다.</p>
              <div class="admin-preview-foot"><span>시청 누적 {{ detail.view_count.toLocaleString('ko-KR') }}회</span><span>{{ dateLabel(detail.started_at) }} 시작</span></div>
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
            <div v-if="detail.products.length" class="admin-product-list">
              <article v-for="(product, index) in detail.products" :key="product.id" class="admin-product-row">
                <div class="admin-product-thumb"><span v-if="index === 0" class="admin-product-badge">대표</span><ProductThumb :product="product" :size="144" :alt="`${product.name} 이미지`"><span>상품</span></ProductThumb></div>
                <div class="admin-product-copy"><strong>{{ product.name }}</strong><b>{{ formatNumber(product.sale_price) }}원</b><span>{{ detail.channel?.name }} · 재고 {{ product.stock_qty.toLocaleString('ko-KR') }}개</span></div>
              </article>
            </div>
            <p v-else class="admin-products-empty">연결된 상품이 없습니다.</p>
            <button class="admin-detail-button admin-detail-button--wide" type="button" disabled title="방송 상품 연결 API 미연동">방송 상품 연결</button>
            <RouterLink class="admin-detail-button admin-detail-button--wide" to="/products">상품 등록</RouterLink>
            <p class="admin-api-note">상품 등록 화면은 이용할 수 있습니다. 방송에 상품을 연결하는 기능은 아직 준비되지 않았습니다.</p>
          </aside>
        </section>

        <section v-if="panel === 'stats'" class="admin-card admin-stats-empty">
          <span class="admin-stats-icon">↗</span><h2>방송 통계를 표시할 수 없습니다.</h2>
          <p>현재 API는 누적 조회 수만 제공합니다. 시청자·채팅·상품 성과 통계 API가 준비되면 연결합니다.</p>
          <div class="admin-single-metric"><span>누적 조회 수</span><strong>{{ detail.view_count.toLocaleString('ko-KR') }}</strong></div>
        </section>
      </template>
    </main>
  </div>
</template>

<style scoped>
.admin-console { min-height: 100vh; background: #f4f5f7; color: #17191d; }
.admin-detail-main { width: min(1180px, calc(100% - 48px)); margin: 0 auto; padding: 28px 0 56px; }
.admin-detail-main--live { width: min(1360px, calc(100% - 48px)); }
.admin-back { margin-bottom: 20px; color: #747983; font-size: 13px; font-weight: 650; }
.admin-back:hover { color: #17191d; }
.admin-detail-heading { display: flex; justify-content: space-between; align-items: center; gap: 20px; margin-bottom: 22px; }
.admin-detail-title-line { display: flex; align-items: center; gap: 12px; }
.admin-detail-title-line h1 { font-size: clamp(23px, 3vw, 30px); letter-spacing: -.05em; }
.admin-detail-heading p { margin-top: 8px; color: #888c95; font-size: 13px; }
.admin-status { display: inline-flex; align-items: center; min-height: 27px; padding: 0 10px; border-radius: 8px; font-size: 11px; font-weight: 750; white-space: nowrap; }
.admin-status--live { color: #bd2949; background: #fff0f3; }
.admin-status--waiting { color: #3671b7; background: #eff6ff; }
.admin-status--ended { color: #6f737d; background: #f0f1f3; }
.admin-api-note { color: #9699a1; font-size: 11px; }
.admin-detail-button { min-height: 38px; display: inline-flex; align-items: center; justify-content: center; padding: 0 14px; border: 1px solid #dfe1e5; border-radius: 9px; background: #fff; color: #30333a; font-size: 12px; font-weight: 680; }
.admin-detail-button:disabled { color: #a2a5ad; background: #f4f5f6; cursor: not-allowed; }
.admin-detail-tabs { display: flex; gap: 4px; margin-bottom: 16px; border-bottom: 1px solid #dedfe3; }
.admin-detail-tabs button { position: relative; min-height: 45px; padding: 0 15px; color: #858992; font-size: 13px; font-weight: 680; }
.admin-detail-tabs button.is-active { color: #bd2949; }
.admin-detail-tabs button.is-active::after { position: absolute; right: 10px; bottom: -1px; left: 10px; height: 2px; background: #d53a58; content: ''; }
.admin-detail-grid { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(300px, .8fr); align-items: start; gap: 16px; }
.admin-detail-grid--live { grid-template-columns: minmax(260px, 320px) minmax(380px, 440px) minmax(260px, 320px); justify-content: center; }
.admin-detail-grid--replay { grid-template-columns: minmax(205px, 260px) minmax(0, 1fr); }
.admin-live-layout { min-width: 0; display: grid; grid-template-columns: minmax(0, 1fr); align-items: start; gap: 16px; }
.admin-live-layout--live, .admin-live-layout--replay { display: contents; }
.admin-card { overflow: hidden; border: 1px solid #e5e6e9; border-radius: 14px; background: #fff; box-shadow: 0 4px 20px rgb(24 30 44 / 3%); }
.admin-preview-card, .admin-chat-card, .admin-products-card, .admin-broadcasts-card { min-width: 0; padding: 20px; }
.admin-products-card--live, .admin-products-card--replay { grid-column: 2 / -1; }
.admin-products-card--live { grid-column: 1 / -1; }
.admin-card-heading { display: flex; align-items: center; justify-content: space-between; gap: 14px; margin-bottom: 16px; }
.admin-card-kicker { margin-bottom: 4px; color: #a2a5ac; font-size: 9px; font-weight: 800; letter-spacing: .12em; }
.admin-card-heading h2 { font-size: 17px; letter-spacing: -.03em; }
.admin-card-heading h2 span { color: #9699a1; font-size: 13px; }
.admin-source-tag { padding: 6px 9px; border-radius: 999px; background: #f3f4f6; color: #737781; font-size: 10px; font-weight: 700; white-space: nowrap; }
.admin-list-refresh { flex: 0 0 auto; color: #777b84; font-size: 10px; font-weight: 700; text-decoration: underline; text-underline-offset: 3px; }
.admin-list-refresh:disabled { opacity: .5; }
.admin-broadcast-list { max-height: min(650px, 72dvh); overflow: auto; }
.admin-broadcast-link { display: grid; gap: 6px; padding: 12px 10px; border-top: 1px solid #f0f0f2; border-radius: 8px; color: #30333a; text-decoration: none; }
.admin-broadcast-link:hover { background: #f8f8f9; }
.admin-broadcast-link.is-selected { background: #fff2f4; box-shadow: inset 3px 0 #d53a58; }
.admin-broadcast-link strong { overflow: hidden; font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }
.admin-broadcast-link small { overflow: hidden; color: #92959d; font-size: 10px; text-overflow: ellipsis; white-space: nowrap; }
.admin-broadcast-link__status { width: fit-content; padding: 4px 7px; border-radius: 999px; font-size: 9px; font-weight: 750; }
.admin-broadcast-link__status--live { background: #fff0f3; color: #bd2949; }
.admin-broadcast-link__status--waiting { background: #eff6ff; color: #3671b7; }
.admin-broadcast-link__status--ended { background: #f0f1f3; color: #6f737d; }
.admin-list-state { padding: 24px 4px; color: #9699a1; font-size: 11px; line-height: 1.6; text-align: center; }
.admin-list-state--error { color: #ae2d49; }
.admin-list-state button { display: block; margin: 8px auto 0; color: #30333a; font-weight: 700; text-decoration: underline; }
.admin-video { display: block; width: 100%; max-height: 500px; aspect-ratio: 16 / 9; border-radius: 10px; background: #111; object-fit: contain; }
.admin-video-empty { aspect-ratio: 16 / 9; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; border-radius: 10px; background: #191a1d; color: #fff; text-align: center; }
.admin-video--portrait, .admin-video-empty--portrait { width: min(100%, 360px, calc((100dvh - 48px) * 9 / 16)); aspect-ratio: 9 / 16; margin-inline: auto; }
.admin-video--portrait { max-height: none; object-fit: cover; }
.admin-video-empty span { display: grid; width: 46px; height: 46px; place-items: center; border: 1px solid #55575d; border-radius: 50%; color: #db3152; }
.admin-video-empty strong { font-size: 14px; }
.admin-video-empty p { max-width: 330px; color: #a7a9ae; font-size: 11px; }
.admin-preview-note { margin-top: 10px; color: #828690; font-size: 11px; line-height: 1.5; }
.admin-preview-foot { display: flex; justify-content: space-between; gap: 12px; padding-top: 14px; color: #828690; font-size: 11px; }
.admin-chat-notice { display: grid; gap: 5px; margin-bottom: 12px; padding: 12px 14px; border: 1px solid #efd37b; border-radius: 10px; background: #fff6cf; color: #594515; }
.admin-chat-notice > div { display: flex; align-items: center; justify-content: space-between; }
.admin-chat-notice button { color: #846200; font-size: 11px; font-weight: 700; text-decoration: underline; text-underline-offset: 3px; }
.admin-chat-notice button:disabled { opacity: .5; }
.admin-chat-notice span { color: #846200; font-size: 10px; font-weight: 800; letter-spacing: .06em; }
.admin-chat-notice p { font-size: 13px; font-weight: 700; line-height: 1.5; overflow-wrap: anywhere; }
.admin-chat-list { max-height: min(520px, 65dvh); overflow: auto; }
.admin-chat-message { padding: 12px 0; border-top: 1px solid #f0f0f2; }
.admin-chat-message > div { display: flex; align-items: center; gap: 9px; }
.admin-chat-message strong { color: #4a4e57; font-size: 11px; }
.admin-chat-message time { color: #a0a3aa; font-size: 10px; }
.admin-chat-message p { margin-top: 6px; color: #23252a; font-size: 13px; }
.admin-chat-composer { margin-top: 16px; padding-top: 15px; border-top: 1px solid #eeeef0; }
.admin-chat-composer > label { display: block; margin-bottom: 8px; color: #4a4e57; font-size: 12px; font-weight: 750; }
.admin-chat-composer textarea { width: 100%; min-height: 72px; resize: vertical; padding: 10px 11px; border: 1px solid #dfe1e5; border-radius: 9px; outline: 0; color: #23252a; font: inherit; font-size: 12px; line-height: 1.5; }
.admin-chat-composer textarea:focus { border-color: #d9b441; box-shadow: 0 0 0 3px rgb(239 211 123 / 24%); }
.admin-chat-compose-actions { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 8px; }
.admin-chat-compose-actions span { color: #9699a1; font-size: 10px; }
.admin-chat-compose-actions button { min-height: 32px; padding: 0 12px; border-radius: 8px; background: #d53a58; color: #fff; font-size: 11px; font-weight: 700; }
.admin-chat-compose-actions button:disabled { background: #f2f2f3; color: #92959d; cursor: not-allowed; }
.admin-chat-error { margin-top: 7px; color: #ae2d49; font-size: 11px; }
.admin-empty-chat, .admin-products-empty { padding: 30px 0; color: #9699a1; font-size: 12px; text-align: center; }
.admin-product-hint { margin-top: -7px; margin-bottom: 13px; color: #92959d; font-size: 11px; }
.admin-product-list { border-top: 1px solid #efeff1; }
.admin-product-row { display: flex; align-items: center; gap: 12px; padding: 14px 0; border-bottom: 1px solid #efeff1; }
.admin-product-thumb { position: relative; width: 66px; height: 66px; flex: 0 0 auto; overflow: hidden; display: grid; place-items: center; border-radius: 10px; background: #f3f4f6; color: #aaa; font-size: 11px; }
.admin-product-thumb :deep(.pimg) { width: 100%; height: 100%; object-fit: cover; }
.admin-product-badge { position: absolute; z-index: 1; top: 5px; left: 5px; padding: 3px 5px; border-radius: 4px; background: #202126; color: #fff; font-size: 9px; }
.admin-product-copy { min-width: 0; display: grid; gap: 4px; }
.admin-product-copy > strong { overflow: hidden; color: #30333a; font-size: 12px; font-weight: 700; text-overflow: ellipsis; white-space: nowrap; }
.admin-product-copy b { font-size: 13px; }
.admin-product-copy span { color: #92959d; font-size: 10px; }
.admin-detail-button--wide { width: 100%; margin-top: 10px; }
a.admin-detail-button--wide { text-decoration: none; }
.admin-api-note { margin-top: 10px; text-align: center; }
.admin-stats-empty { max-width: 680px; margin: 28px auto; padding: 42px 32px; text-align: center; }
.admin-stats-icon { display: grid; width: 48px; height: 48px; margin: 0 auto 14px; place-items: center; border-radius: 14px; background: #fff0f3; color: #c52e4d; font-size: 23px; }
.admin-stats-empty h2 { font-size: 19px; }
.admin-stats-empty > p { max-width: 470px; margin: 9px auto 22px; color: #888c95; font-size: 12px; }
.admin-single-metric { width: min(360px, 100%); display: flex; justify-content: space-between; margin: auto; padding: 15px 17px; border: 1px solid #e9eaed; border-radius: 10px; color: #777b84; font-size: 12px; }
.admin-single-metric strong { color: #17191d; font-variant-numeric: tabular-nums; }
.admin-detail-state { margin: 48px auto; padding: 40px; border: 1px solid #e5e6e9; border-radius: 14px; background: #fff; color: #777b84; text-align: center; }
.admin-detail-state h1 { color: #17191d; font-size: 20px; }
.admin-detail-state p { margin: 10px 0 20px; }
.admin-detail-state--error { color: #ae2d49; }
.admin-detail-notice { margin: 0 0 14px; padding: 11px 14px; border: 1px solid #f0d8a7; border-radius: 9px; background: #fffaf0; color: #775c27; font-size: 12px; }
@media (max-width: 850px) { .admin-detail-grid:not(.admin-detail-grid--live) { grid-template-columns: 1fr; } }
@media (max-width: 980px) {
  .admin-detail-grid--live { grid-template-columns: minmax(280px, 360px) minmax(0, 1fr); }
  .admin-detail-grid--replay { grid-template-columns: minmax(280px, 360px) minmax(0, 1fr); }
  .admin-broadcasts-card, .admin-products-card--live, .admin-products-card--replay { grid-column: 1 / -1; }
  .admin-broadcast-list { display: flex; gap: 7px; max-height: none; overflow-x: auto; }
  .admin-broadcast-link { min-width: 190px; flex: 0 0 min(240px, 65vw); border: 1px solid #f0f0f2; }
}
@media (max-width: 700px) {
  .admin-detail-grid--live, .admin-detail-grid--replay { grid-template-columns: minmax(0, 1fr); }
  .admin-live-layout--live, .admin-live-layout--replay { display: contents; }
  .admin-preview-card, .admin-chat-card, .admin-products-card, .admin-broadcasts-card { padding: 15px; }
}
@media (max-width: 1040px) {
  .admin-detail-grid--live { grid-template-columns: minmax(0, 1fr); }
  .admin-detail-grid--live .admin-broadcasts-card,
  .admin-detail-grid--live .admin-products-card--live { grid-column: 1 / -1; }
  .admin-detail-grid--live .admin-broadcast-list { display: flex; gap: 7px; max-height: none; overflow-x: auto; }
  .admin-detail-grid--live .admin-broadcast-link { min-width: 190px; flex: 0 0 min(240px, 65vw); border: 1px solid #f0f0f2; }
  .admin-detail-grid--live .admin-chat-card { width: min(100%, 480px); justify-self: end; }
}
@media (max-width: 600px) {
  .admin-detail-main { width: calc(100% - 28px); padding-top: 20px; }
  .admin-detail-main--live { width: calc(100% - 28px); }
  .admin-detail-grid--live .admin-chat-card { width: 100%; }
  .admin-detail-heading { align-items: flex-start; flex-direction: column; }
}
</style>
